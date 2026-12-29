#!/usr/bin/env python3
"""Proof: recover only an existing visual model from a supplied custom-character bundle."""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import zipfile
from inspect_skin import asset_refs, bundle_summary, normalized, MAX_ZIP, MAX_UNPACKED, MAX_ENTRIES
from prepare_conversion import prepare

HERE=pathlib.Path(__file__).resolve().parent
SHADER="MegabonkIOS/SkinPreviewV2"
ALLOWED_COMPONENTS={"Transform","Animator","SkinnedMeshRenderer","MeshRenderer","MeshFilter"}
ALLOWED_ASSETS={".prefab",".mat",".anim",".controller",".asset",".shader",".png",".jpg",".jpeg",".tga",".dds",".exr"}
GUID=re.compile(rb'guid:\s*([a-fA-F0-9]{32})')
BUILTIN={"00000000000000000000000000000000","0000000000000000e000000000000000","0000000000000000f000000000000000"}

def source(archive, target=2, variant="Black"):
    archive=pathlib.Path(archive)
    if archive.stat().st_size>MAX_ZIP: raise ValueError("Archive too large")
    with zipfile.ZipFile(archive) as z:
        entries=z.infolist()
        if len(entries)>MAX_ENTRIES or sum(i.file_size for i in entries)>MAX_UNPACKED:
            raise ValueError("Archive exceeds limits")
        seen=set()
        for i in entries:
            k=normalized(i.filename).casefold()
            if k in seen: raise ValueError("Duplicate archive path")
            seen.add(k)
        manifests=[i for i in entries if i.filename.endswith(".custom.json") and i.file_size<=128*1024]
        if len(manifests)!=1: raise ValueError("Expected one full character manifest")
        m=manifests[0].filename; j=json.loads(z.read(m))
        if "character" not in j or "soloSkin" in j: raise ValueError("Expected custom-character metadata")
        c=j["character"]
        skins=j.get("skins") or []
        match=[x for x in skins if x.get("skinName")==variant]
        if len(match)!=1: raise ValueError("Choose an existing exact skin variant")
        x=match[0]
        bundle_path=m.removesuffix(".custom.json")
        raw=z.read(bundle_path)
        manifest={"version":str(j.get("version","1.4.0")),"soloSkin":{
            "skinName":str(c["characterName"])+" "+variant,
            "author":str(c.get("author","")),
            "description":"Visual-only adaptation of the supplied character model.",
            "eCharacter":target,
            "prefabPath":c["prefabPath"],
            "iconPath":x.get("iconPath") or c["iconPath"],
            "materialPaths":x["materialPaths"]}}
        asset_refs(manifest["soloSkin"])
        name=pathlib.PurePosixPath(bundle_path).name.lower()+"-model"
        if not re.fullmatch(r"[a-z0-9_.-]+",name): raise ValueError("Unsafe bundle name")
        return name,manifest,raw

def model_stats(raw, prefab):
    import UnityPy
    env=UnityPy.load(raw)
    objs=list(env.objects)
    bundles=[a for a in objs if a.type.name=="AssetBundle"]
    if len(bundles)!=1: raise ValueError("Expected one AssetBundle")
    assets={n.lower():v.asset for n,v in bundles[0].read().m_Container}
    pointer=assets.get(prefab.lower())
    if pointer is None or pointer.deref().type.name!="GameObject":
        raise ValueError("Prefab not present")
    seen=set();components=collections.Counter();mesh_specs=[];bone_counts=[];clip_counts=[]
    def visit(g):
        if g.path_id in seen: return
        seen.add(g.path_id)
        for pair in g.read().m_Component:
            obj=pair.component.deref()
            if obj is None: raise ValueError("Missing model component")
            kind=obj.type.name
            if kind not in ALLOWED_COMPONENTS: raise ValueError("Unsupported model component: "+kind)
            components[kind]+=1
            x=obj.read()
            if kind=="Transform":
                for child in x.m_Children: visit(child.deref().read().m_GameObject.deref())
            elif kind=="SkinnedMeshRenderer":
                mesh=x.m_Mesh.deref().read()
                mesh_specs.append([mesh.m_VertexData.m_VertexCount,len(mesh.m_BindPose or []),len(mesh.m_SubMeshes or [])])
                bone_counts.append(len(x.m_Bones))
            elif kind=="Animator":
                controller=x.m_Controller.deref().read()
                clip_counts.append(len(controller.m_AnimationClips))
    visit(pointer.deref())
    if not mesh_specs or not clip_counts: raise ValueError("Model lacks skin rig or animator")
    return {"components":dict(components),"mesh_specs":sorted(mesh_specs),"bone_counts":sorted(bone_counts),"clip_counts":sorted(clip_counts)}

def prune_visual_project(project, skin):
    """Keep the transitive GUID closure of model, icon and material roots."""
    project=pathlib.Path(project).resolve()
    assets=project/"Assets"
    files=[p for p in assets.rglob("*") if p.is_file() and p.suffix!=".meta"]
    by_name={p.relative_to(project).as_posix().casefold():p for p in files}
    guid_map={}
    for p in files:
        meta=pathlib.Path(str(p)+".meta")
        if not meta.is_file(): continue
        m=re.search(rb'^guid:\s*([a-fA-F0-9]{32})\s*$',meta.read_bytes(),re.M)
        if m: guid_map[m.group(1).decode().lower()]=p
    stack=[]
    for root,_ in asset_refs(skin):
        p=by_name.get(root.casefold())
        if p is None: raise ValueError("Missing recovered asset: "+root)
        stack.append(p)
    keep=set()
    while stack:
        p=stack.pop()
        if p in keep: continue
        if p.suffix.lower() not in ALLOWED_ASSETS: raise ValueError("Unexpected visual dependency: "+p.name)
        keep.add(p)
        # AssetRipper text serialization and importer metadata expose GUIDs.
        data=p.read_bytes()
        refs=set(x.decode().lower() for x in GUID.findall(data)) if data.startswith(b"%YAML") or p.suffix in {".prefab",".mat",".anim",".controller",".shader"} else set()
        meta=pathlib.Path(str(p)+".meta")
        if meta.exists(): refs.update(x.decode().lower() for x in GUID.findall(meta.read_bytes()))
        for g in refs-BUILTIN:
            if g not in guid_map: raise ValueError("Unresolved GUID in model: "+g+" ("+p.name+")")
            stack.append(guid_map[g])
    for p in files:
        if p not in keep:
            p.unlink()
            meta=pathlib.Path(str(p)+".meta")
            if meta.is_file():meta.unlink()
    kept=[p.relative_to(project).as_posix() for p in sorted(keep)]
    print("MODEL_VISUAL_DEPENDENCIES_ONLY:",len(kept),"kept,",len(files)-len(kept),"excluded",flush=True)
    return kept

def verify_and_package(bundle, manifest, expected, output):
    raw=pathlib.Path(bundle).read_bytes()
    skin=manifest["soloSkin"]
    detail=bundle_summary(raw,skin)
    if detail["target_platform"]!=9 or not detail["all_references_resolved"] or SHADER not in detail.get("shaders",[]):
        raise ValueError("Rebuilt model failed iOS target, shader or reference verification")
    prohibited={"AudioClip","VideoClip","AudioSource","MonoBehaviour","MonoScript","ParticleSystem","TrailRenderer"}
    forbidden=prohibited.intersection(detail["objects"])
    if forbidden: raise ValueError("Unwanted non-model assets in output: "+str(sorted(forbidden)))
    actual=model_stats(raw,skin["prefabPath"])
    for k in ("mesh_specs","bone_counts","clip_counts"):
        if actual[k]!=expected[k]: raise ValueError("Model changed during conversion: "+k)
    expected_names={p.lower() for p,_ in asset_refs(skin)}
    import UnityPy
    b=next(o for o in UnityPy.load(raw).objects if o.type.name=="AssetBundle").read()
    if {n.lower() for n,_ in b.m_Container}!=expected_names:
        raise ValueError("Output contains unexpected asset addresses")
    name=pathlib.Path(bundle).name
    with zipfile.ZipFile(output,"x",zipfile.ZIP_DEFLATED) as z:
        z.writestr(name,raw)
        z.writestr(name+".custom.json",json.dumps(manifest,indent=2)+"\n")
    return {"bundle":detail,"model":actual}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=pathlib.Path)
    p.add_argument("--target",type=int,default=2)
    p.add_argument("--variant",default="Black")
    p.add_argument("--assetripper",type=pathlib.Path)
    p.add_argument("--unity",type=pathlib.Path)
    p.add_argument("--work",type=pathlib.Path)
    p.add_argument("--inspect-only",action="store_true")
    p.add_argument("--prepare-only",action="store_true")
    a=p.parse_args()
    if not 0<=a.target<=20: p.error("Target must be an existing character ID")
    name,manifest,raw=source(a.archive,a.target,a.variant)
    skin=manifest["soloSkin"]
    # Inspect the provided input only; the standalone model is verified before export.
    info=bundle_summary(raw,skin)
    if not info["all_references_resolved"]: raise ValueError("Original model references missing")
    expected=model_stats(raw,skin["prefabPath"])
    print(json.dumps({"target":a.target,"skin":skin["skinName"],"model":expected},indent=2),flush=True)
    if a.inspect_only:return
    if not a.work or not a.assetripper or (not a.prepare_only and not a.unity):
        p.error("Supply --work, --assetripper and --unity (unless --prepare-only)")
    work=a.work.resolve();work.mkdir(mode=0o700)
    inp=work/"input";inp.mkdir();(inp/name).write_bytes(raw)
    wrapper=work/"visual-manifest.zip"
    with zipfile.ZipFile(wrapper,"x",zipfile.ZIP_DEFLATED) as z:
        z.writestr(name+".custom.json",json.dumps(manifest))
        z.writestr(name,raw)
    recovered=work/"recovered"
    subprocess.run([sys.executable,str(HERE/"export_skin_local.py"),"--game",str(inp),"--assetripper",str(a.assetripper.resolve()),"--output",str(recovered)],check=True)
    project=recovered/"ExportedProject"
    keep=prune_visual_project(project,skin)
    plan=prepare(wrapper,project,work/"bundles")
    # No source archive or other model assets are included in the result.
    if a.prepare_only:
        print(json.dumps({"kept":keep,"plan":plan},indent=2));return
    subprocess.run([str(a.unity.resolve()),"-batchmode","-nographics","-quit","-projectPath",str(project),"-buildTarget","iOS","-executeMethod","BuildSkinBundle.Run","-logFile",str(work/"unity.log")],check=True)
    result=work/"model-skin-iOS.zip"
    report=verify_and_package(work/"bundles"/plan["bundleName"],manifest,expected,result)
    (work/"model-report.json").write_text(json.dumps(report,indent=2)+"\n")
    print("MODEL_ONLY_SKIN_PASSED:",result)
if __name__=="__main__":main()
