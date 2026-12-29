#!/usr/bin/env python3
"""Read CustomCharacterCreator packages without installing or executing mods."""
import argparse
import collections
import hashlib
import json
import pathlib
import stat
import sys
import zipfile

MAX_ZIP = 128 * 1024 * 1024
MAX_UNPACKED = 256 * 1024 * 1024
MAX_JSON = 128 * 1024
MAX_ENTRIES = 256
PLATFORMS = {9: "iOS", 13: "Android", 19: "Windows x64", 5: "Windows x86"}

def normalized(name):
    if "\\" in name or "\x00" in name or ":" in name or name.startswith("/"):
        raise ValueError("Unsafe archive path")
    parts = name.rstrip("/").split("/")
    if not all(p and p not in (".", "..") for p in parts):
        raise ValueError("Unsafe archive path")
    return "/".join(parts)

def asset_refs(skin):
    refs = [(skin.get("prefabPath"), "GameObject"), (skin.get("iconPath"), "Texture2D")]
    materials = skin.get("materialPaths")
    if not isinstance(materials, list) or not materials or len(materials) > 64:
        raise ValueError("Missing or invalid materialPaths")
    refs.extend((p, "Material") for p in materials)
    if not all(isinstance(p, str) and p.strip() for p, _ in refs):
        raise ValueError("Invalid asset reference")
    return refs

def bundle_summary(raw, skin):
    import UnityPy
    if not raw.startswith(b"UnityFS\0"):
        raise ValueError("Not a UnityFS bundle")
    env = UnityPy.load(raw)
    objects = list(env.objects)
    counts = collections.Counter(o.type.name for o in objects)
    bundles = [o for o in objects if o.type.name == "AssetBundle"]
    if len(bundles) != 1:
        raise ValueError("Expected one AssetBundle object")
    bundle = bundles[0].read()
    platform = int(bundles[0].assets_file.target_platform)
    assets = {k.lower(): v.asset for k, v in bundle.m_Container}
    refs = []
    for name, want in asset_refs(skin):
        pointer = assets.get(name.lower())
        actual = None
        if pointer is not None:
            target = pointer.deref()
            actual = target.type.name
        refs.append({"path":name, "expected":want, "actual":actual, "valid":actual == want})
    meshes, textures, renderers = [], [], []
    shaders = []
    for obj in objects:
        if obj.type.name == 'Shader':
            data = obj.read()
            name = getattr(getattr(data,'m_ParsedForm',None),'m_Name',None) or getattr(data,'m_Name',None)
            if name: shaders.append(name)
    for obj in objects:
        typ = obj.type.name
        if typ not in {"Mesh", "Texture2D", "SkinnedMeshRenderer"}:
            continue
        x = obj.read()
        if typ == "Mesh":
            meshes.append({"vertices":x.m_VertexData.m_VertexCount, "bind_poses":len(x.m_BindPose or []), "submeshes":len(x.m_SubMeshes or [])})
        elif typ == "Texture2D":
            textures.append({"width":x.m_Width,"height":x.m_Height,"format":int(x.m_TextureFormat)})
        else:
            renderers.append({"bones":len(x.m_Bones),"materials":len(x.m_Materials)})
    return {"unity_version":str(bundles[0].assets_file.unity_version),
            "target_platform":platform,"target":PLATFORMS.get(platform,"unknown"),
            "objects":dict(sorted(counts.items())), "shaders":sorted(set(shaders)), "references":refs,
            "meshes":meshes,"textures":textures,"skinned_renderers":renderers,
            "requires_platform_rebuild":platform != 9,
            "all_references_resolved":all(r["valid"] for r in refs)}

def inspect(path):
    path = pathlib.Path(path)
    if path.stat().st_size > MAX_ZIP:
        raise ValueError("ZIP too large")
    records = []
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        if len(entries) > MAX_ENTRIES or sum(i.file_size for i in entries) > MAX_UNPACKED:
            raise ValueError("Archive exceeds inspection limits")
        files = {}
        seen = set()
        for i in entries:
            name = normalized(i.filename)
            key = name.casefold()
            if key in seen:
                raise ValueError("Duplicate archive path")
            seen.add(key)
            if i.flag_bits & 1 or stat.S_ISLNK(i.external_attr >> 16):
                raise ValueError("Encrypted or symbolic-link entry")
            if not i.is_dir():
                files[key] = i
        for key, entry in sorted(files.items()):
            if not key.endswith(".custom.json"):
                continue
            if entry.file_size > MAX_JSON:
                raise ValueError("Manifest too large")
            j = json.loads(z.read(entry))
            if not isinstance(j, dict):
                raise ValueError("Expected manifest object")
            version = str(j.get("version",""))
            if "soloSkin" not in j:
                records.append({"manifest":entry.filename,"version":version,"kind":"full-character" if "character" in j else "unsupported","status":"not-in-skin-proof"})
                continue
            skin = j["soloSkin"]
            if not isinstance(skin, dict) or type(skin.get("eCharacter")) is not int or not isinstance(skin.get("skinName"), str):
                raise ValueError("Invalid soloSkin metadata")
            bundle_key = key[:-len(".custom.json")]
            i = files.get(bundle_key)
            if not i:
                records.append({"manifest":entry.filename,"kind":"soloSkin","status":"missing-paired-bundle"})
                continue
            raw = z.read(i)
            details = bundle_summary(raw,skin)
            status = "references-unresolved" if not details["all_references_resolved"] else ("rebuild-needed" if details["requires_platform_rebuild"] else "ios-bundle-unverified-runtime")
            records.append({"manifest":entry.filename,"version":version,"kind":"soloSkin","character":skin["eCharacter"],"bundle":i.filename,"bundle_sha256":hashlib.sha256(raw).hexdigest(),"status":status,**details})
        if not records:
            raise ValueError("No .custom.json manifests")
    return {"package":path.name,"records":records}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip",nargs="+")
    args=parser.parse_args()
    results=[]
    for p in args.zip:
        try: results.append(inspect(p))
        except Exception as e: results.append({"package":pathlib.Path(p).name,"error":type(e).__name__+": "+str(e)})
    print(json.dumps(results,indent=2))
    return int(any("error" in r for r in results))

if __name__ == "__main__":
    sys.exit(main())
