"""Recover visual-only projectile prefabs without importing PC gameplay scripts."""
from pathlib import Path
import hashlib
import re

PROJECTILE_DIR = "assets/ioscontent"
COMPONENTS = {"Transform","MeshFilter","MeshRenderer","SkinnedMeshRenderer","Animator","TrailRenderer"}
RENDERERS = {"MeshRenderer","SkinnedMeshRenderer","TrailRenderer"}

def locate(env,weapon):
    from content_converter import container_asset,component_script
    root=container_asset(env,weapon["weaponAttackPath"],"GameObject").read()
    attacks=[c.component.deref() for c in root.m_Component if component_script(c.component.deref())==("WeaponAttack","Assembly-CSharp")]
    if len(attacks)!=1:raise ValueError("No recognized projectile attack")
    ref=attacks[0].read_typetree()["prefabProjectile"]
    obj=next((o for o in env.objects if o.path_id==ref["m_PathID"]),None)
    if ref["m_FileID"] or obj is None or obj.type.name!="GameObject":raise ValueError("Missing local projectile prefab")
    return obj

def add_root(raw,weapon):
    import UnityPy
    env=UnityPy.load(raw)
    if len(env.files)!=1:raise ValueError("Expected single source bundle")
    root=locate(env,weapon)
    objs=[o for o in env.objects if o.type.name=="AssetBundle"]
    if len(objs)!=1 or root.assets_file is not objs[0].assets_file:raise ValueError("Expected local projectile root")
    bundle=objs[0];t=bundle.read_typetree()
    name=root.read().m_Name
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_ .-]{1,80}",name) or name.strip(" .")!=name:
        raise ValueError("Projectile name cannot be recovered safely")
    address=f"{PROJECTILE_DIR}/{name}.prefab".lower()
    if any(k.casefold()==address for k,v in t["m_Container"]):raise ValueError("Synthetic projectile path already exists")
    ptr={"m_FileID":0,"m_PathID":root.path_id}
    entry={"preloadIndex":len(t["m_PreloadTable"]),"preloadSize":1,"asset":ptr}
    t["m_PreloadTable"].append(ptr);t["m_Container"].append((address,entry));bundle.save_typetree(t)
    return next(iter(env.files.values())).save(packer="lz4"),address

def strip_projectile(env,path,overrides):
    from content_converter import container_asset
    root_ref=container_asset(env,path,"GameObject")
    root=next(o for o in env.objects if o.path_id==root_ref.path_id)
    seen=set();renderer_count=0
    def visit(obj):
        nonlocal renderer_count
        if obj.path_id in seen or len(seen)>=128:raise ValueError("Unsupported projectile hierarchy")
        seen.add(obj.path_id);go=obj.read();remove=set();transform_count=0
        for pair in go.m_Component:
            c=pair.component.deref()
            if c is None:raise ValueError("Missing projectile component")
            kind=c.type.name
            if kind not in COMPONENTS:
                # Source projectile scripts, hitboxes, colliders, particles/FX
                # and audio are not imported. Keep only the bounded visuals.
                remove.add(c.path_id);continue
            if kind=="Transform":
                transform_count+=1
                for child in c.read().m_Children:visit(child.deref().read().m_GameObject.deref())
            elif kind in RENDERERS:renderer_count+=1
        if transform_count!=1:raise ValueError("Missing projectile transform")
        if remove:
            tree=obj.read_typetree()
            tree["m_Component"]=[x for x in tree["m_Component"] if x["component"]["m_FileID"]!=0 or x["component"]["m_PathID"] not in remove]
            overrides[obj.path_id]=tree;obj.save_typetree(tree)
    visit(root)
    if not 1<=renderer_count<=16:raise ValueError("Projectile has no supported renderer or too many renderers")
    return renderer_count

def validate_visual(env,path):
    from content_converter import container_asset
    root=container_asset(env,path,"GameObject")
    seen=set();renderers=0
    def visit(obj):
        nonlocal renderers
        if obj.path_id in seen or len(seen)>=128:raise ValueError("Invalid visual hierarchy")
        seen.add(obj.path_id);g=obj.read()
        for pair in g.m_Component:
            c=pair.component.deref()
            if c is None or c.type.name not in COMPONENTS:raise ValueError("Unexpected component inside visual projectile")
            if c.type.name in RENDERERS:renderers+=1
            if c.type.name=="Transform":
                for child in c.read().m_Children:visit(child.deref().read().m_GameObject.deref())
    visit(root)
    if not 1<=renderers<=16:raise ValueError("Projectile visual missing")
    return renderers

def patch_visual_extract(path):
    p=Path(path);s=p.read_text()
    def one(a,b):
        nonlocal s
        if s.count(a)!=1:raise ValueError("Pinned visual extractor anchor mismatch: "+a)
        s=s.replace(a,b,1)
    one('roots=asset_refs(skin);selected=[]','roots=asset_refs(skin);selected=[]\n    projectile=skin.get("iosProjectilePath")\n    if projectile:roots.append((projectile,"GameObject"))')
    one('before=model_info(env,skin["prefabPath"],strip=overrides)','before=model_info(env,skin["prefabPath"],strip=overrides)\n    if projectile:\n        from projectile_extract import strip_projectile\n        strip_projectile(env,projectile,overrides)')
    one('if o.type.name not in VISUAL:raise ValueError("Model depends on unsupported object: "+o.type.name)','if o.type.name not in (VISUAL|{"TrailRenderer"} if projectile else VISUAL):raise ValueError("Model depends on unsupported object: "+o.type.name)')
    one('if not detail["all_references_resolved"] or detail["target_platform"]!=platform or BLOCKED.intersection(detail["objects"]):','if not detail["all_references_resolved"] or detail["target_platform"]!=platform or (BLOCKED-{"TrailRenderer"} if projectile else BLOCKED).intersection(detail["objects"]):')
    one('    ob={x.path_id:x for x in reread.objects}','    if projectile:\n        from projectile_extract import validate_visual\n        validate_visual(reread,projectile)\n    ob={x.path_id:x for x in reread.objects}')
    p.write_text(s)

def patch_builder(path):
    p=Path(path);s=p.read_text()
    def one(a,b):
        nonlocal s
        if s.count(a)!=1:raise ValueError("Pinned builder anchor mismatch: "+a)
        s=s.replace(a,b,1)
    one("        public string prefab;","        public string prefab;\n        public string projectile;")
    one("        var renderers = prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true);",'''        GameObject projectile = string.IsNullOrEmpty(cfg.projectile) ? null : AssetDatabase.LoadAssetAtPath<GameObject>(cfg.projectile);
        if (!string.IsNullOrEmpty(cfg.projectile) && !projectile) throw new InvalidDataException("Projectile visual failed to import");
        if (projectile)
            foreach (var c in projectile.GetComponentsInChildren<Component>(true))
                if (c == null || !(c is Transform || c is MeshFilter || c is MeshRenderer ||
                    c is SkinnedMeshRenderer || c is Animator || c is TrailRenderer))
                    throw new InvalidDataException("Unsupported projectile visual component");
        var renderers = prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true);''')
    one("            foreach (var mat in mats)",'''            var trailMats = new HashSet<Material>();
            if (projectile)
                foreach (var r in projectile.GetComponentsInChildren<Renderer>(true))
                    foreach (var mat in r.sharedMaterials)
                    {
                        if (!mat) throw new InvalidDataException("Projectile visual material unavailable");
                        mats.Add(mat);
                        if (r is TrailRenderer) trailMats.Add(mat);
                    }
            Shader trailShader = trailMats.Count == 0 ? null : AssetDatabase.LoadAssetAtPath<Shader>("Assets/GeneratedSkinShaders/ProjectileTrail.shader");
            if (trailMats.Count != 0 && !trailShader) throw new InvalidDataException("Trail shader unavailable");
            foreach (var mat in mats)''')
    one("                mat.shader = shader;", "                mat.shader = trailMats.Contains(mat) ? trailShader : shader;")
    one('Debug.Log("IOS_SKIN_MATERIAL: "+mat.name+" shader="+mat.shader.name+" texture="+(tex ? tex.name : "<solid tint>"));','Debug.Log("IOS_SKIN_MATERIAL: "+mat.name+" shader="+mat.shader.name+" texture="+(tex ? tex.name : "<solid tint>"));')
    p.write_text(s)
