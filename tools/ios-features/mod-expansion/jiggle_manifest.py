"""Extract explicit secondary-motion bone paths from the supported visual rig component.
No script, collider or settings asset is retained. The iOS implementation uses
bounded spring motion; it is not a faithful reimplementation of every source option.
"""
import math
from pathlib import Path

def extract(env, prefab):
    objects={o.path_id:o for o in env.objects}
    bundle=next(o for o in objects.values() if o.type.name=='AssetBundle')
    rows=[v for k,v in bundle.read_typetree()['m_Container'] if k.casefold()==prefab.casefold()]
    if len(rows)!=1:return []
    ptr=rows[0]['asset']
    if ptr['m_FileID'] or ptr['m_PathID'] not in objects:return []
    root=objects[ptr['m_PathID']]
    if root.type.name!='GameObject':return []
    root_t=next((p.component.deref() for p in root.read().m_Component if p.component.deref().type.name=='Transform'),None)
    if root_t is None:return []
    paths={}; components=[]; parents={}
    def walk(t,path,parent=None):
        if t.path_id in paths:return
        paths[t.path_id]=path
        parents[t.path_id]=parent
        v=t.read()
        for pair in v.m_GameObject.read().m_Component:
            o=pair.component.deref()
            if o and o.type.name=='MonoBehaviour':components.append(o)
        for p in v.m_Children:
            if p.file_id!=0:continue
            c=p.deref();name=c.read().m_GameObject.read().m_Name
            if not name or '/' in name or '\\' in name or '..' in name:continue
            walk(c,(path+'/' if path else '')+name,t.path_id)
    walk(root_t,'')
    result={}
    for o in components:
        try:
            sc=o.read().m_Script.deref().read()
            if (sc.m_ClassName,sc.m_Namespace,sc.m_AssemblyName)!=('JiggleRigBuilder','JigglePhysics','Assembly-CSharp'):continue
            tree=o.read_typetree()
            if not tree.get('m_Enabled',1):continue
            p=tree['rootTransform']
            if p['m_FileID']!=0 or p['m_PathID'] not in paths:continue
            parent=p['m_PathID']
            ignored={x['m_PathID'] for x in tree.get('ignoredTransforms',[]) if not x['m_FileID']}
            def falls_under(pid):
                cur=pid
                while cur is not None and cur!=parent:
                    if cur in ignored:return False
                    cur=parents.get(cur)
                return cur==parent and pid!=parent and parent not in ignored
            # Apply to the nonterminal descendants, whose rotation displaces
            # the actual chain. The original rig root remains fixed.
            nonterminal=set(parents.values())
            for pid,path in paths.items():
                if pid in nonterminal and path and len(path)<=240 and falls_under(pid):
                    result[path]={'path':path,'stiffness':14.0,'damping':6.0,'maxAngle':18.0}
        except (KeyError,AttributeError,ValueError,TypeError):
            continue
    return list(result.values())[:24]

def patch_converter(path):
    p=Path(path);text=p.read_text()
    a='    overrides={}\n    before=model_info(env,skin["prefabPath"],strip=overrides)'
    if text.count(a)!=1:raise ValueError('Unexpected pinned converter')
    text=text.replace(a,'''    from jiggle_manifest import extract
    bones=extract(env,skin["prefabPath"])
    if bones:skin["jiggleBones"]=bones
    overrides={}
    before=model_info(env,skin["prefabPath"],strip=overrides)''')
    old='if kind=="model-only" or {"AudioClip","VideoClip"}.intersection(detail["objects"]):'
    if text.count(old)!=1:raise ValueError('Unexpected pinned isolation condition')
    p.write_text(text.replace(old,'if kind=="model-only" or ({"AudioClip","VideoClip","MonoBehaviour"}|REMOVABLE_COLLIDERS).intersection(detail["objects"]):'))
if __name__=='__main__':
    import sys;patch_converter(sys.argv[1])
