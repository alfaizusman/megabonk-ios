"""Find visual skins anywhere in an authorized mod ZIP; isolate full-character visuals.
No executable code, audio, weapons or custom character stats are carried into extracted skins.
"""
import collections,json,pathlib,re,stat,zipfile
from inspect_skin import inspect, asset_refs, bundle_summary, normalized, MAX_ZIP, MAX_UNPACKED, MAX_ENTRIES, MAX_JSON
MAX_VARIANTS=8
MAX_MODEL_BYTES=64*1024*1024
COMPONENTS={"Transform","Animator","SkinnedMeshRenderer","MeshRenderer","MeshFilter"}
VISUAL=COMPONENTS|{"GameObject","Mesh","Material","Shader","Texture2D","Texture2DArray","Cubemap","Sprite","AnimationClip","AnimatorController","AnimatorOverrideController","Avatar"}
BLOCKED={"AudioClip","VideoClip","AudioSource","MonoBehaviour","MonoScript","ParticleSystem","ParticleSystemRenderer","TrailRenderer","CapsuleCollider","BoxCollider","SphereCollider","MeshCollider"}
REMOVABLE_COLLIDERS={"CapsuleCollider","BoxCollider","SphereCollider","MeshCollider","CharacterController"}

def removable_physics(obj):
    # Visual replacements use the existing player movement/collision, not
    # the source mod's hitboxes or custom secondary-motion runtime.
    if obj.type.name in REMOVABLE_COLLIDERS:return True
    if obj.type.name=="MonoBehaviour":
        try:
            script=obj.read().m_Script.deref().read()
            return (script.m_ClassName,script.m_Namespace,script.m_AssemblyName)==("JiggleRigBuilder","JigglePhysics","Assembly-CSharp")
        except Exception:return False
    return False

def pointers(v):
    if isinstance(v,dict):
        if "m_FileID" in v and "m_PathID" in v:
            yield v["m_FileID"],v["m_PathID"]
        else:
            for x in v.values():yield from pointers(x)
    elif isinstance(v,(tuple,list)):
        for x in v:yield from pointers(x)

def model_info(env, prefab, strip=None):
    objects={x.path_id:x for x in env.objects};b=next(x for x in objects.values() if x.type.name=="AssetBundle")
    bt=b.read_typetree();entries={k.casefold():v for k,v in bt["m_Container"]}
    p=entries[prefab.casefold()]["asset"]
    if p["m_FileID"] or objects[p["m_PathID"]].type.name!="GameObject":raise ValueError("Unsupported model prefab pointer")
    seen=set();renderers=[];material_renderers=[];animators=[];transforms=0
    def visit(pid):
        nonlocal transforms
        if pid in seen:return
        seen.add(pid)
        o=objects[pid]
        if o.type.name!="GameObject":raise ValueError("Malformed rig hierarchy")
        g=o.read(); remove=set()
        for pair in g.m_Component:
            o=pair.component.deref()
            if o is not None and strip is not None and removable_physics(o):
                remove.add(o.path_id);continue
            if o is None or o.type.name not in COMPONENTS:raise ValueError("Visual prefab contains unsupported component: "+str(o.type.name if o else "missing"))
            k=o.type.name;t=o.read()
            if k=="Transform":
                transforms+=1
                for child in t.m_Children:visit(child.deref().read().m_GameObject.path_id)
            elif k=="MeshRenderer":
                material_renderers.append(o.path_id)
            elif k=="SkinnedMeshRenderer":
                material_renderers.append(o.path_id)
                mesh=t.m_Mesh.deref().read()
                if not t.m_Bones or any(x.deref() is None for x in t.m_Bones):raise ValueError("Missing model rig bones")
                renderers.append((o.path_id,[mesh.m_VertexData.m_VertexCount,len(mesh.m_BindPose or []),len(mesh.m_SubMeshes or [])],len(t.m_Bones)))
            elif k=="Animator":
                if t.m_Controller.deref() is None:raise ValueError("Missing animator controller")
                animators.append(o.path_id)
        if remove:
            owner=objects[pid];tree=owner.read_typetree()
            tree["m_Component"]=[item for item in tree["m_Component"]
                 if item["component"]["m_PathID"] not in remove or item["component"]["m_FileID"]!=0]
            strip[pid]=tree
            owner.save_typetree(tree)
    visit(p["m_PathID"])
    # Runtime requires an Animator on the root; reject instead of producing unusable ZIPs.
    root_component_types=[x.component.deref().type.name for x in objects[p["m_PathID"]].read().m_Component]
    if not renderers or "Animator" not in root_component_types:raise ValueError("Missing root animator or rig")
    return {"renderers":renderers,"material_renderers":material_renderers,"animators":animators,"transforms":transforms}

def safe_json(j):
    return json.dumps(j,ensure_ascii=True,indent=2)+"\n"

def map_material_slots(current,target_ids,variant_ids):
    """Choose a uniquely best authored slot map. Duplicate slots must agree."""
    candidates=[]
    for ids in variant_ids:
        if len(ids)!=len(target_ids):continue
        mapping={}
        conflict=False
        for original,replacement in zip(ids,target_ids):
            if original in current:
                if original in mapping and mapping[original]!=replacement:conflict=True;break
                mapping[original]=replacement
        if mapping and not conflict:candidates.append((len(mapping),tuple(sorted(mapping.items()))))
    if not candidates:raise ValueError("Cannot safely map the selected variant material slots")
    score=max(n for n,_ in candidates)
    best={mapping for n,mapping in candidates if n==score}
    if len(best)!=1:raise ValueError("Ambiguous selected variant material slots")
    return dict(next(iter(best)))

def visual_bundle(raw,skin,variants=None):
    import UnityPy
    from UnityPy.streams import EndianBinaryReader
    env=UnityPy.load(raw)
    if len(env.files)!=1:raise ValueError("Expected one UnityFS bundle")
    bf=next(iter(env.files.values()))
    objects={x.path_id:x for x in env.objects}
    bundles=[o for o in objects.values() if o.type.name=="AssetBundle"]
    if len(bundles)!=1:raise ValueError("Expected one AssetBundle")
    b=bundles[0];platform=int(b.assets_file.target_platform)
    if platform not in (5,19,9):raise ValueError("Unsupported bundle platform")
    if any(o.assets_file is not b.assets_file for o in objects.values()):raise ValueError("Model references multiple serialized files")
    bt=b.read_typetree()
    grouped=collections.defaultdict(list)
    for k,v in bt["m_Container"]:grouped[k.casefold()].append(v)
    # Unrelated duplicate weapon/passive/icon addresses do not matter; any
    # ambiguous required model/material/icon root still fails closed.
    container={k:v[0] for k,v in grouped.items() if len(v)==1}
    roots=asset_refs(skin);selected=[]
    for name,typ in roots:
        v=container.get(name.casefold())
        if v is None:
            if len(grouped.get(name.casefold(),[]))>1:raise ValueError("Ambiguous required visual reference: "+name)
            raise ValueError("Model reference missing: "+name)
        ptr=v["asset"]
        if ptr["m_FileID"] or objects.get(ptr["m_PathID"]) is None or objects[ptr["m_PathID"]].type.name!=typ:raise ValueError("Unexpected model reference type")
        selected.append((name.casefold(),dict(v)))
    overrides={}
    before=model_info(env,skin["prefabPath"],strip=overrides)
    # For full character variants, update declared material slots when the root
    # prefab uses a different variant. Infer only an unambiguous ordered mapping.
    current=set()
    rtrees={}
    for pid in before["material_renderers"]:
        t=objects[pid].read_typetree();rtrees[pid]=t
        current.update(p["m_PathID"] for p in t["m_Materials"] if p["m_FileID"]==0)
    target_ids=[container[p.casefold()]["asset"]["m_PathID"] for p in skin["materialPaths"]]
    expected_active=set(target_ids)
    if not set(target_ids).issubset(current):
        variant_ids=[]
        for v in variants or []:
            paths=v.get("materialPaths") or []
            if len(paths)!=len(target_ids) or any(not isinstance(p,str) or p.casefold() not in container for p in paths):continue
            variant_ids.append([container[p.casefold()]["asset"]["m_PathID"] for p in paths])
        mapping=map_material_slots(current,target_ids,variant_ids)
        expected_active=set(mapping.values())
        # Preserve any additional authored material without an unambiguous
        # variant slot; do not guess replacements by name or change mesh data.
        for pid,t in rtrees.items():
            changed=False
            for ptr in t["m_Materials"]:
                if ptr["m_FileID"]==0 and ptr["m_PathID"] in mapping:
                    replacement=mapping[ptr["m_PathID"]]
                    if replacement!=ptr["m_PathID"]:
                        ptr["m_PathID"]=replacement;changed=True
            if changed:
                overrides[pid]=t
                objects[pid].save_typetree(t)
        print("VISUAL_VARIANT_MATERIAL_SLOTS:",len(mapping),"mapped;",len(current-set(mapping)),"additional authored materials retained;",len(set(target_ids)-expected_active),"declared but unused materials retained",flush=True)
    def closure(seed):
        seen=set();stack=list(seed)
        while stack:
            pid=stack.pop()
            if pid==0 or pid in seen:continue
            if pid not in objects:raise ValueError("Unresolved serialized object")
            o=objects[pid]
            if o.type.name not in VISUAL:raise ValueError("Model depends on unsupported object: "+o.type.name)
            seen.add(pid)
            for f,p in pointers(overrides[pid] if pid in overrides else o.read_typetree()):
                if not p:continue
                if not f:stack.append(p)
                else:
                    if f<1 or f>len(b.assets_file.externals):raise ValueError("Missing external asset")
                    ext=b.assets_file.externals[f-1]
                    # Unity builtin assets are permitted; arbitrary external package dependencies are not.
                    path=str(getattr(ext,"path","")).lower()
                    if not (path.endswith("unity_builtin_extra") or path.endswith("unity default resources")):
                        raise ValueError("Model has an external package dependency")
        return seen
    kept=set();pre=[];new=[]
    for name,info in selected:
        root=info["asset"]["m_PathID"];dep=closure([root]);kept|=dep
        # Preserve original ordering for retained dependencies; append any new
        # variant material objects not in that root's original preload list.
        old=bt["m_PreloadTable"][info["preloadIndex"]:info["preloadIndex"]+info["preloadSize"]]
        refs=[p for p in old if p["m_FileID"]==0 and p["m_PathID"] in dep]
        seen={p["m_PathID"] for p in refs}
        refs += [{"m_FileID":0,"m_PathID":p} for p in sorted(dep-seen)]
        info["preloadIndex"]=len(pre);info["preloadSize"]=len(refs);pre+=refs;new.append((name,info))
    bt["m_Container"]=new;bt["m_PreloadTable"]=pre
    bt["m_MainAsset"]={"preloadIndex":0,"preloadSize":0,"asset":{"m_FileID":0,"m_PathID":0}}
    # Compact only retained mesh/texture streams. Drop the original audio/resource
    # files and all unreferenced stream bytes (rather than merely hiding them).
    streams={}
    for pid in kept:
        obj=objects[pid];t=obj.read_typetree()
        sd=t.get("m_StreamData")
        if not sd or not sd.get("size"):continue
        count=sd["size"];offset=sd["offset"];key=sd["path"].split("/")[-1]
        if key not in bf.files or not key.endswith(".resS"):raise ValueError("Unknown visual stream")
        src=bf.files[key].bytes
        if not 0<=offset<=len(src)-count:raise ValueError("Invalid stream offset")
        out=streams.setdefault(key,bytearray())
        while len(out)%16:out.append(0)
        sd["offset"]=len(out);out.extend(src[offset:offset+count]);obj.save_typetree(t)
        if sum(map(len,streams.values()))>MAX_UNPACKED:raise ValueError("Visual stream exceeds size budget")
    for key in list(bf.files):
        if key==b.assets_file.name:continue
        if key in streams:
            flags=bf.files[key].flags;bf.files[key]=EndianBinaryReader(bytes(streams[key]));bf.files[key].flags=flags
        else:del bf.files[key]
    for pid in list(b.assets_file.objects):
        if pid not in kept and pid!=b.path_id:del b.assets_file.objects[pid]
    b.save_typetree(bt)
    out=bf.save(packer="lz4")
    if len(out)>MAX_MODEL_BYTES:raise ValueError("Isolated model exceeds iOS importer size budget")
    reread=UnityPy.load(out);after=model_info(reread,skin["prefabPath"])
    if before!=after:raise ValueError("Model hierarchy/rig changed during extraction")
    final_objects={x.path_id:x for x in reread.objects}
    final_mats={ptr["m_PathID"] for pid in after["material_renderers"]
                for ptr in final_objects[pid].read_typetree()["m_Materials"] if ptr["m_FileID"]==0}
    if not expected_active.issubset(final_mats):raise ValueError("Selected variant material was not applied")
    detail=bundle_summary(out,skin)
    if not detail["all_references_resolved"] or detail["target_platform"]!=platform or BLOCKED.intersection(detail["objects"]):raise ValueError("Isolated model verification failed")
    ob={x.path_id:x for x in reread.objects}
    for o in ob.values():
        for f,p in pointers(o.read_typetree()):
            if f==0 and p and p not in ob:raise ValueError("Isolated model has unresolved reference")
    return out

def skin_metadata(j,variant,target):
    c=j["character"];n=str(c.get("characterName") or "Custom character")[:80];v=str(variant.get("skinName") or "Default")[:80]
    return {"version":str(j.get("version","1.4.0"))[:16],"soloSkin":{"skinName":n+" "+v,"author":str(c.get("author",""))[:80],
        "description":"Visual-only adaptation of the supplied character model.","eCharacter":target,
        "prefabPath":variant.get("prefabPath") or c["prefabPath"],"iconPath":variant.get("iconPath") or c["iconPath"],"materialPaths":variant["materialPaths"]}}

def stage(archive,work,manifest_filter="",target=2):
    archive=pathlib.Path(archive);work=pathlib.Path(work)
    if archive.stat().st_size>MAX_ZIP:raise ValueError("ZIP too large")
    ready=[];skipped=[];total=0
    with zipfile.ZipFile(archive) as z:
        entries=z.infolist()
        if len(entries)>MAX_ENTRIES or sum(x.file_size for x in entries)>MAX_UNPACKED:raise ValueError("Archive exceeds inspection limits")
        files={};seen=set()
        for x in entries:
            name=normalized(x.filename);key=name.casefold()
            if key in seen or x.flag_bits&1 or stat.S_ISLNK(x.external_attr>>16):raise ValueError("Duplicate, encrypted or linked archive entry")
            seen.add(key)
            if not x.is_dir():files[key]=x
        manifests=[x for k,x in files.items() if k.endswith(".custom.json") and (not manifest_filter or x.filename==manifest_filter)]
        if not manifests:raise ValueError("No matching .custom.json manifest found")
        for entry in sorted(manifests,key=lambda e:e.filename):
            try:
                if entry.file_size>MAX_JSON:raise ValueError("Manifest too large")
                j=json.loads(z.read(entry))
                bundle=files.get(entry.filename.casefold().removesuffix(".custom.json"))
                if bundle is None:raise ValueError("Missing paired UnityFS bundle")
                raw=z.read(bundle)
                if not raw.startswith(b"UnityFS\0"):raise ValueError("Not UnityFS")
                if "soloSkin" in j:
                    items=[(j,"soloSkin",None)]
                elif isinstance(j.get("character"),dict) and isinstance(j.get("skins"),list):
                    if len(j["skins"])>MAX_VARIANTS:raise ValueError("Too many model skin variants")
                    items=[(skin_metadata(j,x,target),"model-only",j["skins"]) for x in j["skins"]]
                    if not items:raise ValueError("No declared visual variants")
                else:raise ValueError("No supported skin/model manifest")
            except Exception as e:
                skipped.append({"manifest":entry.filename,"reason":str(e)[:240]});continue
            for item,kind,variants in items:
                dest=None
                try:
                    skin=item["soloSkin"];asset_refs(skin)
                    if type(skin.get("eCharacter")) is not int or not isinstance(skin.get("skinName"),str):raise ValueError("Invalid skin metadata")
                    detail=bundle_summary(raw,skin)
                    if not detail["all_references_resolved"] or detail["target_platform"] not in (5,19,9):raise ValueError("Unresolved skin assets or unsupported target")
                    payload=raw
                    if kind=="model-only" or {"AudioClip","VideoClip"}.intersection(detail["objects"]):
                        payload=visual_bundle(raw,skin,variants)
                        if kind=="soloSkin":kind="isolated-skin"
                    if len(payload)>MAX_ZIP or total+len(payload)>MAX_UNPACKED:raise ValueError("Model extraction exceeds total size limit")
                    if len(ready)>=MAX_VARIANTS:raise ValueError("Too many compatible variants; select one exact manifest")
                    index=len(ready)+1
                    stem=pathlib.PurePosixPath(bundle.filename).name
                    suffix="" if kind=="soloSkin" else "-"+str(skin.get("skinName","skin"))
                    name=(re.sub(r"[^A-Za-z0-9._-]+","-",stem+suffix).strip(".-")[:75] or "skin").lower()
                    dest=work/f"{index:02d}-source.zip"
                    with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as out:
                        out.writestr(name,payload);out.writestr(name+".custom.json",safe_json(item))
                    r=inspect(dest)["records"][0]
                    forbidden=BLOCKED if kind!="soloSkin" else {"AudioClip","VideoClip"}
                    if not r["all_references_resolved"] or forbidden.intersection(r["objects"]):raise ValueError("Normalized package contains unsupported objects")
                    total+=len(payload)
                    ready.append({"archive":dest,"record":r,"source_manifest":entry.filename,"kind":kind,"skin":skin["skinName"]})
                except Exception as e:
                    if dest is not None and dest.exists():dest.unlink()
                    skipped.append({"manifest":entry.filename,"skin":str(item.get("soloSkin",{}).get("skinName",""))[:80],"reason":str(e)[:240]})
    if not ready:raise ValueError("No compatible visual skins: "+json.dumps(skipped,ensure_ascii=True)[:1800])
    return ready,skipped
