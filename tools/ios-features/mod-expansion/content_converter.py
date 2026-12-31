#!/usr/bin/env python3
"""Experimental content adapter for the pinned iOS visual converter.
Only explicitly supported data and native host effects are emitted. Never execute
PC plugins, source Lua, or arbitrary code during conversion.
"""
import argparse, hashlib, io, json, math, os, pathlib, re, shutil, stat, subprocess, sys, tempfile, zipfile
from inspect_skin import inspect, normalized, MAX_ZIP, MAX_UNPACKED, MAX_ENTRIES, MAX_JSON, bundle_summary
from visual_extract import stage, BLOCKED, MAX_MODEL_BYTES
from convert_batch import output_name, character_id, SHADER

HERE = pathlib.Path(__file__).resolve().parent
STATS = ("MaxHealth HealthRegen Shield Thorns Armor Evasion Evolve DamageReductionMultiplier DamageCooldownMultiplier SizeMultiplier DurationMultiplier ProjectileSpeedMultiplier DamageMultiplier Unused0 EffectDurationMultiplier AttackSpeed Projectiles Lifesteal CritChance CritDamage FireDamage IceDamage LightningDamage EliteDamageMultiplier KnockbackMultiplier MoveSpeedMultiplier JumpHeight FallDamageReduction Slam PickupRange Luck GoldIncreaseMultiplier XpIncreaseMultiplier ChestIncreaseMultiplier ChestPriceMultiplier ShopPriceReduction Holiness Wickedness Difficulty EliteSpawnIncrease PowerupBoostMultiplier PowerupChance BurnChance FreezeChance WeaponBurstCooldown ProjectileBounces ExtraJumps Overheal HealingMultiplier SilverIncreaseMultiplier EnemyAmountMultiplier EnemySizeMultiplier EnemySpeedMultiplier EnemyHpMultiplier EnemyDamageMultiplier EnemyScalingMultiplier PoisonDamageMultiplier").split()
MODES = {0:"Addition", 1:"Multiplication", 2:"Flat"}
# Explicitly approximate known authored projectile classes using the already
# compiled host effects. A custom visual, prefab script or effect is not ported.
EFFECTS = {"ProjectileBasic":"basic","ProjectileArrow":"arrow",
           "ProjectileExploding":"fireball","ProjectileBluetooth":"bluetooth"}
# Exact pinned game implementations of the simple per-level portions.
PASSIVES = {1:("Luck",.015),4:("AttackSpeed",.01),6:("DamageMultiplier",.015),0:("CritDamage",.01)}
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
CODE_EXT = {".dll",".exe",".dylib",".so",".cs",".js",".bat",".sh",".ps1"}
SIMPLE_HOOKS={"move_speed_multiplier","damage_multiplier","attack_speed_multiplier","xp_multiplier","gold_multiplier","pickup_range_multiplier"}

def load_json(raw):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out: raise ValueError("Duplicate JSON member")
            out[k]=v
        return out
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError("Nonfinite JSON number")))

def clean_id(v):
    if not isinstance(v,str) or not SAFE_ID.fullmatch(v):raise ValueError("Invalid gameplay package ID")
    return v

def safe_content_path(v):
    if not isinstance(v,str) or len(v)>240 or len(v.split("/"))>8:raise ValueError("Invalid gameplay package path")
    for p in v.split("/"):clean_id(p)
    if pathlib.PurePosixPath(v).suffix.lower() in CODE_EXT:raise ValueError("Executable payload not supported")
    return v

def valid_number(v, lo, hi):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError("Out-of-range numeric content")
    return v

def text(v,limit):
    if not isinstance(v,str) or not v.strip() or '\0' in v:raise ValueError("Missing content description/name")
    return v[:limit]

def bounded_zip(z):
    entries=z.infolist()
    if len(entries)>MAX_ENTRIES or sum(x.file_size for x in entries)>MAX_UNPACKED:raise ValueError("ZIP exceeds inspection limits")
    files={};seen=set()
    for e in entries:
        p=normalized(e.filename)
        if p.casefold() in seen or e.flag_bits&1 or stat.S_ISLNK(e.external_attr>>16):raise ValueError("Duplicate/encrypted/linked ZIP entry")
        seen.add(p.casefold())
        if not e.is_dir(): files[p]=e
    return files

def lua_hook(h):
    if not isinstance(h,str):return False
    return h in SIMPLE_HOOKS or (h.startswith(("stat_add:","stat_mul:")) and h[9:] in STATS and h[9:]!="Unused0")

def already_native(archive):
    """Validate the exact archive layout; runtime still validates semantics."""
    with zipfile.ZipFile(archive) as z:
        f=bounded_zip(z)
        manifests=[n for n in f if n=="manifest.json" or n.endswith("/manifest.json")]
        if not manifests:return None
        if any(n.endswith(".custom.json") for n in f):return None
        if len(manifests)!=1:raise ValueError("Multiple gameplay manifests; convert one package at a time")
        mp=manifests[0]
        if f[mp].file_size>65536:raise ValueError("Gameplay manifest too large")
        m=load_json(z.read(mp)); mid=clean_id(m.get("id"));api=m.get("api")
        prefix=mp.removesuffix("manifest.json")
        script=prefix+"main.lua"
        if script not in f or f[script].file_size>65536:raise ValueError("Missing or oversized main.lua")
        data=z.read(script)
        if not data or '\0' in data.decode("utf-8"):raise ValueError("Invalid UTF-8 Lua script")
        if api in (1,2):
            if archive.stat().st_size>1024*1024 or set(f)!={mp,script} or (prefix and prefix!=mid+"/"):raise ValueError("Invalid Lua-only package layout")
            hooks=m.get("hooks") or []
            if api==1 and not (lua_hook(m.get("hook")) or m.get("hook")=="map_scanner" or str(m.get("hook","")).startswith("starting_tome:")):raise ValueError("Unsupported Lua hook")
            if api==2 and (not isinstance(hooks,list) or not 1<=len(hooks)<=112 or not all(lua_hook(h) for h in hooks) or len(set(hooks))!=len(hooks)):raise ValueError("Unsupported API 2 hook list")
            return {"kind":"ready-lua","id":mid,"note":"Original scripts preserved; runtime validates supported hooks and Lua execution."}
        if api!=3 or m.get("kind")!="content" or "map" in m or prefix:raise ValueError("Only root API 3 character, weapon and item packages without maps are supported")
        if archive.stat().st_size>MAX_MODEL_BYTES:raise ValueError("Package exceeds iOS importer 64 MiB")
        if not isinstance(m.get("files"),list) or not 2<=len(m["files"])<=64:raise ValueError("Invalid API 3 file list")
        declared=set();total=0
        for spec in m["files"]:
            p=safe_content_path(spec["path"])
            if p=="manifest.json" or p in declared or p not in f:raise ValueError("Invalid API 3 file declaration")
            b=z.read(p);total+=len(b)
            if not 0<len(b)<=MAX_MODEL_BYTES or len(b)!=spec["size"] or hashlib.sha256(b).hexdigest()!=str(spec["sha256"]).lower():raise ValueError("Content hash or length mismatch")
            if total>2*MAX_MODEL_BYTES:raise ValueError("Content too large")
            declared.add(p)
        if set(f)!=(declared|{"manifest.json"}) or "main.lua" not in declared:raise ValueError("Unexpected files")
        if m.get("character"):
            c=m["character"]
            if not m.get("weapon") or c["bundle"] not in declared or c["portrait"] not in declared:raise ValueError("Incomplete character content")
            import UnityPy
            b=UnityPy.load(z.read(c["bundle"]));objs=[o for o in b.objects if o.type.name=="AssetBundle"]
            if len(objs)!=1 or int(objs[0].assets_file.target_platform)!=9:raise ValueError("API 3 character model is not already iOS; use an iOS-built model bundle or a supported CCC source")
            visual=m["weapon"].get("projectileVisual")
            blocked=BLOCKED-{"TrailRenderer"} if visual else BLOCKED
            if blocked.intersection(o.type.name for o in b.objects):raise ValueError("API 3 model has unsupported nonvisual objects")
            if visual:
                from projectile_extract import validate_visual
                validate_visual(b,visual)
        elif bool(m.get("weapon"))==bool(m.get("item")):raise ValueError("Select weapon or item content")
        if m.get("weapon") and m["weapon"].get("effect") not in ("arrow","fireball","chainsaw","lightning","basic","bluetooth"):raise ValueError("Unsupported weapon host effect")
        return {"kind":"ready-content","id":mid,"note":"Original API 3 data and Lua preserved; runtime validates content on import."}

def container_asset(env,path,kind):
    found=[v for k,v in env.container.items() if k.casefold()==path.casefold() and v.type.name==kind]
    if len(found)!=1:raise ValueError("Missing or ambiguous "+kind+" asset: "+path)
    return found[0]

def component_script(obj):
    if obj.type.name!="MonoBehaviour":return None
    s=obj.read().m_Script.deref().read()
    # Exact class/assembly contract, never run it.
    return (s.m_ClassName,s.m_AssemblyName)

class UnsupportedProjectileClass(ValueError):
    """A structurally valid local projectile has no compatible native script."""

def projectile_effect(env,weapon):
    root=container_asset(env,weapon["weaponAttackPath"],"GameObject").read()
    objs={o.path_id:o for o in env.objects}
    attacks=[c.component.deref() for c in root.m_Component
             if component_script(c.component.deref())==("WeaponAttack","Assembly-CSharp")]
    if len(attacks)!=1:raise ValueError("Unrecognized CCC attack prefab")
    ref=attacks[0].read_typetree()["prefabProjectile"]
    if ref["m_FileID"] or ref["m_PathID"] not in objs or objs[ref["m_PathID"]].type.name!="GameObject":raise ValueError("Missing projectile prefab")
    projectile=objs[ref["m_PathID"]].read()
    scripts=[component_script(c.component.deref()) for c in projectile.m_Component]
    names=[s[0] for s in scripts if s and s[1]=="Assembly-CSharp" and s[0] in EFFECTS]
    if not names:raise UnsupportedProjectileClass("No supported projectile class; skin-only fallback")
    if len(names)!=1:raise ValueError("Ambiguous native projectile class")
    script=next(c.component.deref() for c in projectile.m_Component if component_script(c.component.deref())==(names[0],"Assembly-CSharp"))
    fields=script.read_typetree()
    return names[0],EFFECTS[names[0]],fields

def clip_mapping(env,skin,include_ids=False):
    """Read authored AnimatorController state -> clip table, not filename guesses."""
    root=container_asset(env,skin["prefabPath"],"GameObject").read()
    ctrls=[]
    for pair in root.m_Component:
        o=pair.component.deref()
        if o.type.name=="Animator":
            ctrl=o.read().m_Controller.deref()
            if ctrl and ctrl.type.name=="AnimatorController":ctrls.append(ctrl)
    if len(ctrls)!=1:raise ValueError("Full character requires a single root AnimatorController")
    t=ctrls[0].read_typetree();tos=dict(t["m_TOS"]);objects={o.path_id:o for o in env.objects}
    aliases={"idle":"idle","walking":"walk","walk":"walk","run":"run","running":"run",
             "jumping":"jump","jump":"jump","falling":"fall","fall":"fall","grind":"surf","sliding":"surf"}
    result={};ids={}
    for m in t["m_Controller"]["m_StateMachineArray"]:
        for state in m["data"]["m_StateConstantArray"]:
            s=state["data"]; role=aliases.get(str(tos.get(s["m_NameID"],"")).lower())
            if role is None:continue
            nodes=[n["data"]["m_ClipID"] for b in s["m_BlendTreeConstantArray"] for n in b["data"]["m_NodeArray"]]
            if len(set(nodes))!=1:raise ValueError("Complex animation blend state is not supported")
            ptr=t["m_AnimationClips"][nodes[0]]
            o=objects.get(ptr["m_PathID"])
            if ptr["m_FileID"] or not o or o.type.name!="AnimationClip":raise ValueError("Invalid animator clip")
            name=text(o.read().m_Name,120)
            if role in result and (result[role]!=name or ids[role]!=o.path_id):raise ValueError("Ambiguous animator state "+role)
            result[role]=name;ids[role]=o.path_id
    if "walk" not in result and "run" in result:result["walk"]=result["run"];ids["walk"]=ids["run"]
    if "walk" not in result:raise ValueError("No authored walking/running state")
    return (result,ids) if include_ids else result

def distinct_clip_names(env,skin):
    """Choose unique names only for selected clip IDs that share a name."""
    names,ids=clip_mapping(env,skin,include_ids=True)
    all_names={}
    for o in env.objects:
        if o.type.name=="AnimationClip":
            all_names.setdefault(o.read().m_Name,set()).add(o.path_id)
    taken=set(all_names);changes={}
    for role,pid in ids.items():
        old=names[role]
        if pid in changes or len(all_names.get(old,set()))<=1:continue
        new="iOS_Content_"+role
        n=0
        while new in taken:
            n+=1;new="iOS_Content_"+role+"_"+str(n)
        changes[pid]=(old,new);taken.add(new)
    return changes

def apply_clip_names(raw,changes):
    if not changes:return raw
    import UnityPy
    env=UnityPy.load(raw)
    if len(env.files)!=1:raise ValueError("Expected one local clip bundle")
    objs={o.path_id:o for o in env.objects}
    for pid,(old,new) in changes.items():
        o=objs.get(pid)
        if o is None or o.type.name!="AnimationClip":raise ValueError("Selected clip missing during recovery")
        tree=o.read_typetree()
        if tree.get("m_Name")!=old:raise ValueError("Selected clip name changed during recovery")
        tree["m_Name"]=new;o.save_typetree(tree)
    rebuilt=next(iter(env.files.values())).save(packer="lz4")
    verify={o.path_id:o for o in UnityPy.load(rebuilt).objects}
    if any(verify[pid].read().m_Name!=new for pid,(old,new) in changes.items()):raise ValueError("Clip naming verification failed")
    return rebuilt

def authored_model_scale(env,skin):
    # PlayerRenderer assigns external.modelScale directly to the instantiated
    # root, replacing its authored localScale. Preserve the exact uniform
    # prefab scale, rather than assuming 1 (e.g. God of Death is authored 2.3).
    root=container_asset(env,skin["prefabPath"],"GameObject").read()
    transforms=[p.component.deref().read() for p in root.m_Component if p.component.deref().type.name=="Transform"]
    if len(transforms)!=1:raise ValueError("Missing or ambiguous prefab root transform")
    v=transforms[0].m_LocalScale
    values=[valid_number(float(x),.01,10) for x in (v.x,v.y,v.z)]
    if max(values)-min(values)>1e-5*max(values):
        raise ValueError("Nonuniform prefab root scale cannot be represented by current character runtime")
    return values[0]

def base_stats(c):
    result=[];seen=set()
    for x in c.get("statModifiers",[]):
        i=x["stat"];mode=x["modifyType"]
        if type(i)is not int or not 0<=i<len(STATS) or STATS[i]=="Unused0" or type(mode)is not int or mode not in MODES or (i,mode) in seen:raise ValueError("Unsupported/doubled base stat")
        seen.add((i,mode));lo={0:-1,1:0,2:-10000}[mode];hi=10000 if mode==2 else 1000
        result.append({"stat":STATS[i],"mode":MODES[mode],"amount":valid_number(x["modification"],lo,hi)})
    if len(result)>64:raise ValueError("Too many base stats")
    return result

def png_asset(env,path):
    img=container_asset(env,path,"Texture2D").read().image
    if max(img.size)>2048 or min(img.size)<1:raise ValueError("Portrait/icon size unsupported")
    b=io.BytesIO();img.save(b,format="PNG");v=b.getvalue()
    if len(v)>4*1024*1024:raise ValueError("Portrait/icon exceeds 4 MiB")
    return v

def explosion_radius_override(fields):
    # Zero means the existing iOS runtime uses the native host default.
    # For an authored but oversized positive radius, keep that same safe
    # native default rather than inventing a replacement radius or rejecting
    # otherwise compatible character visuals. Invalid values still fail.
    if "explosionRadius" not in fields:return None,None
    radius=fields["explosionRadius"]
    if type(radius) not in (int,float) or not math.isfinite(radius) or radius<0:
        raise ValueError("Invalid explosion radius")
    if radius==0:return None,None
    if not .01<=radius<=30:
        return None,"Authored explosion radius outside iOS limits; native host radius retained."
    return radius,None

def select_projectile(env,weapon,allow_partial=False):
    # Only a validated local prefab with no supported class gets a fallback.
    # Broken or ambiguous references remain rejected. Never execute source DLLs.
    try:
        source,effect,fields=projectile_effect(env,weapon)
        return source,effect,fields,False
    except UnsupportedProjectileClass:
        if not allow_partial:raise
        return "unsupported","basic",{},True

def adapt(original,original_env,normalized_env,skin,allow_partial=False):
    c=original["character"];w=original["weapon"]
    identity=str(c["eCharacter"])+":"+skin["skinName"]+":"+skin["prefabPath"]
    ident="ccc-"+hashlib.sha256(identity.encode()).hexdigest()[:20]
    source,effect,projectile_fields,partial=select_projectile(original_env,w,allow_partial)
    clips=clip_mapping(normalized_env,skin)
    base=base_stats(c)
    height=valid_number(c["colliderHeight"],.1,20);width=valid_number(c["colliderWidth"],.05,10)
    if height<2*width:raise ValueError("Invalid collider dimensions")
    values={}
    for obj in w["stats"]:
        i=obj["Stat"]
        if type(i)is not int or i in values:raise ValueError("Invalid weapon stat list")
        values[i]=valid_number(obj["Value"],-10000,10000)
    damage=valid_number(values[12],0,10000)
    speed=valid_number(values[15],.01,20)
    bounce=valid_number(values.get(45,0),0,16)
    if int(bounce)!=bounce:raise ValueError("Nonintegral bounce count")
    char={"id":"character","name":text(skin["skinName"],80),"description":text(c["characterDescription"],500),
          "bundle":"model.bundle","model":normalized(skin["prefabPath"]).lower(),"portrait":"portrait.png",
          "scale":authored_model_scale(normalized_env,skin),"baseStats":base,"collider":{"height":height,"width":width},**clips}
    if skin.get("jiggleBones"):char["jiggleBones"]=skin["jiggleBones"]
    label=" (native fallback)" if partial else ""
    weapon={"id":"weapon","name":text(w["weaponName"],80-len(label))+label,"description":("iOS native basic attack; original PC projectile logic omitted. " if partial else "")+text(w["weaponDescription"],300 if partial else 360)+" [Experimental native "+effect+" adaptation]",
            "effect":({"basic":"arrow","bluetooth":"arrow"}.get(effect,effect)),"iosNativeEffect":effect,"icon":"weapon.png","damage":damage,"cooldown":max(.05,1/speed),"range":10,
            "chainRange":0,"chainProc":0,"bounces":int(bounce)}
    allowed={9,10,11,12,15,16,18,19,24,45}
    limits={9:(.01,20),10:(.01,100),11:(.01,100),12:(0,10000),15:(.01,100),16:(1,16),
            18:(0,10),19:(0,20),24:(0,100),45:(0,16)}
    weapon["iosBaseStats"]=[{"stat":STATS[i],"amount":valid_number(values[i],*limits[i])}
                          for i in sorted(values) if i in allowed]
    upgrades=[]
    for x in w.get("UpgradeOptions",[]):
        i=x["stat"];mode=x["modifyType"]
        if i in allowed and type(i)is int and type(mode)is int and mode in MODES:
            upgrades.append({"stat":STATS[i],"mode":MODES[mode],"amount":valid_number(x["modification"],-10,100)})
    if len(upgrades)>32:raise ValueError("Too many custom weapon upgrades")
    if upgrades:weapon["iosUpgrades"]=upgrades
    if "projectileRadius" in projectile_fields:
        weapon["projectileRadius"]=valid_number(projectile_fields["projectileRadius"],.01,20)
    radius,radius_note=explosion_radius_override(projectile_fields)
    if radius is not None:weapon["explosionRadius"]=radius
    manifest={"id":ident,"api":3,"kind":"content","character":char,"weapon":weapon}
    notes=["Preserved authored root scale, rig, movement clips, character stats and collider.",
           "Original projectile class "+source+" mapped to native "+effect+" template; updated runtime checks exact class and falls back safely if unavailable. Older iOS builds use the compatible fallback. Custom scripts and audio are not reproduced.",
           "Supported authored base weapon stats, upgrade modifiers and projectile radius carried over. Native host targeting range, burst and damage handling remain authoritative.",
           "Native weapon uses generated neutral Lua attack callback; no Windows scripts executed or translated."]
    if partial:
        notes[1]="Native weapon fallback: no supported original projectile class; retained compatible weapon stats and attempted stripped visuals. Original attack behavior is not reproduced."
    if radius_note:notes.append(radius_note)
    passive=original.get("passive")
    if isinstance(passive,dict):
        code=passive.get("passive")
        if type(code)is int and code in PASSIVES:
            k,v=PASSIVES[code]
            manifest["passive"]={"name":text(passive["passiveName"],80),
                                "description":f"Experimental: +{v*100:g}% {k} per level.",
                                "perLevel":[{"stat":k,"amount":v}]}
            notes.append("Preserved pinned vanilla per-level passive: "+k+" "+str(v)+"/level."+(" Mark/explosion behavior omitted." if code==0 else ""))
        else:notes.append("Unsupported or custom passive omitted.")
    payload={"main.lua":b"return {attack=function(level,target) return 1 end}\n",
             "portrait.png":png_asset(normalized_env,skin["iconPath"]),
             "weapon.png":png_asset(original_env,w["iconPath"])}
    return manifest,payload,notes

def fix_content_animation(raw, character):
    """Only for full-content models: remove competing root controller.
    The iOS OpenBonkExternalAnimator already samples explicit AnimationClips.
    Miku was device-tested with precisely this one reference cleared.
    Keep Animator enabled, avatar, rig, clips, materials and all other
    serialized object bytes untouched. Do not apply to visual-only skins.
    """
    import UnityPy
    env=UnityPy.load(raw)
    if len(env.files)!=1:raise ValueError("Expected a single iOS UnityFS content bundle")
    asset_bundles=[o for o in env.objects if o.type.name=="AssetBundle"]
    if len(asset_bundles)!=1 or int(asset_bundles[0].assets_file.target_platform)!=9:
        raise ValueError("Expected one iOS content AssetBundle")
    expected={character[k] for k in ("walk","idle","run","jump","fall","surf") if character.get(k)}
    if not character.get("walk"):raise ValueError("Content animation requires a walk clip")
    clips={v.read().m_Name for v in env.container.values() if v.type.name=="AnimationClip"}
    if not expected<=clips:raise ValueError("Content animation clips are not addressable")
    root=container_asset(env,character["model"],"GameObject").read()
    animators=[p.component.deref() for p in root.m_Component if p.component.deref().type.name=="Animator"]
    if len(animators)>1:raise ValueError("Ambiguous content root Animator")
    if not animators:return raw,False # ExternalAnimator supplies an Animator at runtime.
    obj=animators[0];tree=obj.read_typetree()
    if tree["m_Controller"]["m_PathID"]==0 and tree["m_Controller"]["m_FileID"]==0:return raw,False
    before={o.path_id:hashlib.sha256(o.get_raw_data()).hexdigest() for o in env.objects}
    if len(before)!=len(env.objects):raise ValueError("Ambiguous serialized object IDs")
    original_enabled=tree["m_Enabled"]
    tree["m_Controller"]={"m_FileID":0,"m_PathID":0}
    obj.save_typetree(tree)
    rebuilt=next(iter(env.files.values())).save(packer="lz4")
    check=UnityPy.load(rebuilt)
    after={o.path_id:hashlib.sha256(o.get_raw_data()).hexdigest() for o in check.objects}
    if before.keys()!=after.keys() or {k for k in before if before[k]!=after[k]}!={obj.path_id}:
        raise ValueError("Content animation patch changed unexpected objects")
    a=next(o for o in check.objects if o.path_id==obj.path_id).read_typetree()
    if a["m_Controller"]!={"m_FileID":0,"m_PathID":0} or a["m_Enabled"]!=original_enabled:
        raise ValueError("Animation controller fix did not persist")
    if int(next(o for o in check.objects if o.type.name=="AssetBundle").assets_file.target_platform)!=9:
        raise ValueError("Animation patch changed bundle platform")
    final_clips={v.read().m_Name for v in check.container.values() if v.type.name=="AnimationClip"}
    if final_clips!=clips:raise ValueError("Animation patch changed clip addresses")
    print("IOS_CONTENT_ANIMATION_FIX_OK: only root Animator controller reference cleared",flush=True)
    return rebuilt,True

def package_out(path,manifest,payload):
    if any(not 0<len(b)<=MAX_MODEL_BYTES for b in payload.values()) or sum(map(len,payload.values()))>2*MAX_MODEL_BYTES:raise ValueError("Content payload exceeds runtime bounds")
    manifest=dict(manifest,files=[{"path":safe_content_path(n),"size":len(b),"sha256":hashlib.sha256(b).hexdigest()} for n,b in payload.items()])
    data=json.dumps(manifest,indent=2,ensure_ascii=True).encode()
    if len(data)>65536:raise ValueError("Manifest exceeds runtime limit")
    try:
        with zipfile.ZipFile(path,"x",zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json",data)
            for n,b in payload.items():z.writestr(n,b)
        if path.stat().st_size>MAX_MODEL_BYTES:raise ValueError("Content ZIP exceeds 64 MiB")
    except Exception:
        path.unlink(missing_ok=True);raise

def normalize_humanoid_root_xz(text, limit=.5):
    """Make excessive humanoid-root horizontal translation in-place.

    Direct-sampled external characters use native player motion for translation.
    Only AssetRipper's explicit root Animator RootT.x/z float curves qualify.
    Leave ordinary bounded offsets, all other curve data, height, rotation and
    time untouched. Avoid modifying any clip with an ambiguous editor curve copy.
    """
    section=re.search(r"(?ms)^  m_FloatCurves:\n(.*?)^  m_PPtrCurves:",text)
    if not section:return text,False
    if not re.search(r"(?m)^  m_EditorCurves: \[\]$",text) or not re.search(r"(?m)^  m_EulerEditorCurves: \[\]$",text):
        return text,False
    blocks=re.split(r"(?m)(?=^  - serializedVersion:)",section.group(1))
    if not blocks or blocks[0]!="":return text,False
    selected={};values={}
    for i,block in enumerate(blocks):
        name=re.findall(r"(?m)^    attribute: (RootT\.[xyz])$",block)
        if len(name)!=1 or not re.search(r'(?m)^    path:[ \t]*(?:""|\'\')?[ \t]*$',block) or not re.search(r"(?m)^    classID: 95$",block) or not re.search(r"(?m)^    script: \{fileID: 0\}$",block):
            continue
        axis=name[0][-1]
        if axis in selected:return text,False
        try:
            vals=[float(v) for v in re.findall(r"(?m)^        value: ([^\n]+)$",block)]
            ts=[float(v) for v in re.findall(r"(?m)^        time: ([^\n]+)$",block)]
        except ValueError:return text,False
        if not vals or len(vals)!=len(ts) or not all(math.isfinite(x) for x in vals+ts):
            return text,False
        selected[axis]=i;values[axis]=vals
    if set(selected)!={"x","y","z"}:return text,False
    if all(max(abs(v) for v in values[a])<=limit and max(values[a])-min(values[a])<=limit for a in ("x","z")):
        return text,False
    changed=list(blocks)
    for a in ("x","z"):
        i=selected[a]
        changed[i]=re.sub(r"(?m)^(        (?:value|inSlope|outSlope): )[^\n]+$",r"\g<1>0",blocks[i])
    updated=text[:section.start(1)]+"".join(changed)+text[section.end(1):]
    return updated,updated!=text

def add_clips_to_plan(project,plan,skin):
    names=skin.get("iosContentClips")
    if not names:return plan
    if not isinstance(names,list) or len(set(names))!=len(names) or not 1<=len(names)<=8:raise ValueError("Invalid explicit animation list")
    matched={n:[] for n in names}
    for f in (project/"Assets").rglob("*.anim"):
        if f.stat().st_size>64*1024*1024:continue
        # AssetRipper emits the Unity AnimationClip asset as text YAML. Only
        # the top-level m_Name, not an arbitrary dependency or guessed filename.
        with f.open(encoding="utf-8") as fh:
            header=fh.read(16384)
        m=re.search(r"^  m_Name: (.*?)\s*$",header,re.M)
        if not m:continue
        value=m.group(1).strip()
        if value.startswith('"'):
            try:value=json.loads(value)
            except ValueError:continue
        elif value.startswith("'") and value.endswith("'"):value=value[1:-1].replace("''","'")
        if value in matched:matched[value].append(f.relative_to(project).as_posix())
    for i,n in enumerate(names):
        if len(matched[n])!=1:raise ValueError("Missing/ambiguous recovered AnimationClip: "+n)
        clip_path=project/matched[n][0]
        original=clip_path.read_text(encoding="utf-8")
        in_place,changed=normalize_humanoid_root_xz(original)
        if changed:
            clip_path.write_text(in_place,encoding="utf-8")
            print("IOS_CONTENT_ROOT_XZ_IN_PLACE: "+n,flush=True)
        plan["paths"].append(matched[n][0]);plan["addresses"].append(f"assets/ios-content-animation/{i:02d}.anim")
    projectile=skin.get("iosProjectilePath")
    if projectile:
        matches=[f.relative_to(project).as_posix() for f in (project/"Assets").rglob("*.prefab") if f.relative_to(project).as_posix().casefold()==projectile.casefold()]
        if len(matches)!=1:raise ValueError("Recovered projectile prefab missing or ambiguous")
        plan["projectile"]=matches[0];plan["paths"].append(matches[0]);plan["addresses"].append(projectile.lower())
        shader=project/"Assets/GeneratedSkinShaders/ProjectileTrail.shader";shader.parent.mkdir(exist_ok=True)
        shutil.copyfile(HERE/"ProjectileTrail.shader",shader)
    return plan

def deduplicate_build_plan(plan):
    """Unity needs unique explicit asset/address entries, not unique material slots."""
    paths,addresses=plan["paths"],plan["addresses"]
    if len(paths)!=len(addresses):raise ValueError("Mismatched bundle paths/addresses")
    unique_paths=[];unique_addresses=[];by_path={};by_address={}
    for path,address in zip(paths,addresses):
        if not isinstance(path,str) or not path or not isinstance(address,str) or not address:
            raise ValueError("Invalid explicit bundle asset/address")
        p,a=path.casefold(),address.casefold()
        if p in by_path or a in by_address:
            if by_path.get(p)==(path,address) and by_address.get(a)==(path,address):
                continue # Identical asset reference, preserve the first entry.
            raise ValueError("Conflicting explicit bundle asset/address")
        by_path[p]=by_address[a]=(path,address)
        unique_paths.append(path);unique_addresses.append(address)
    if len(unique_paths)!=len(paths):
        print("IOS_BUNDLE_PLAN_DEDUP: removed "+str(len(paths)-len(unique_paths))+" identical asset/address entries",flush=True)
    plan["paths"]=unique_paths;plan["addresses"]=unique_addresses
    # Shader preparation and source material slots are separate. Do not alter
    # the original skin manifest, renderer material arrays or texture references.
    return plan

def patch_single_material_map(path):
    """A prefab with one material and one declared target has no slot ambiguity."""
    p=pathlib.Path(path);s=p.read_text()
    anchor='    if not candidates:raise ValueError("Cannot safely map the selected variant material slots")'
    if s.count(anchor)!=1:raise ValueError("Unexpected pinned material mapper")
    replacement='''    if not candidates:
        # The original prefab has exactly one unique material and the author
        # declared exactly one replacement. There is only one possible map.
        if len(current)==1 and len(target_ids)==1:
            original,replacement=next(iter(current)),target_ids[0]
            if original and replacement:return {original:replacement}
        raise ValueError("Cannot safely map the selected variant material slots")'''
    p.write_text(s.replace(anchor,replacement))

def paired_sprite_texture(env,path):
    """Resolve only a provable same-address Sprite / source Texture2D pair."""
    entries=[v for k,v in env.container.items() if k.casefold()==path.casefold()]
    if len(entries)!=2:return None
    textures=[v for v in entries if v.type.name=="Texture2D"]
    sprites=[v for v in entries if v.type.name=="Sprite"]
    if len(textures)!=1 or len(sprites)!=1:return None
    t,s=textures[0],sprites[0]
    try:
        source=s.read().m_RD.texture
        if source.m_FileID==t.m_FileID==s.m_FileID==0 and t.path_id==source.path_id and t.deref().assets_file is s.deref().assets_file is source.deref().assets_file:
            return t.path_id
    except (AttributeError,ValueError,TypeError,KeyError):pass
    return None

def patch_sprite_icon_roots(path):
    """Patch the pinned visual extractor and inspector consistently."""
    path=pathlib.Path(path)
    p=path/"inspect_skin.py";s=p.read_text()
    anchor='        pointer = assets.get(name.lower())'
    replacement=anchor+"""
        if want == "Texture2D":
            from content_converter import paired_sprite_texture
            pid=paired_sprite_texture(env,name)
            if pid is not None:
                pointer=next(v.asset for k,v in bundle.m_Container
                             if k.casefold()==name.casefold() and v.asset.path_id==pid)
"""
    if s.count(anchor)!=1 or "paired_sprite_texture" in s:raise ValueError("Unexpected pinned inspect_skin.py")
    p.write_text(s.replace(anchor,replacement))
    p=path/"visual_extract.py";s=p.read_text()
    anchor='        v=container.get(name.casefold())'
    replacement=anchor+"""
        if v is None and typ=="Texture2D":
            from content_converter import paired_sprite_texture
            pid=paired_sprite_texture(env,name)
            if pid is not None:
                v=next(x for x in grouped[name.casefold()] if x["asset"]["m_FileID"]==0 and x["asset"]["m_PathID"]==pid)
"""
    if s.count(anchor)!=1 or "paired_sprite_texture" in s:raise ValueError("Unexpected pinned visual_extract.py")
    p.write_text(s.replace(anchor,replacement))

def install_adapter(path):
    p=pathlib.Path(path);s=p.read_text()
    anchor='    editor=project/"Assets/Editor"'
    if s.count(anchor)!=1 or "add_clips_to_plan" in s:raise ValueError("Unexpected pinned prepare_conversion.py")
    p.write_text(s.replace(anchor,'    import os\n    if os.environ.get("IOS_CONTENT_CONVERT") == "1":\n        from content_converter import add_clips_to_plan\n        add_clips_to_plan(project, plan, skin)\n    from content_converter import deduplicate_build_plan\n    deduplicate_build_plan(plan)\n'+anchor))
    from projectile_extract import patch_visual_extract,patch_builder
    patch_visual_extract(p.with_name("visual_extract.py"))
    patch_single_material_map(p.with_name("visual_extract.py"))
    patch_sprite_icon_roots(p.parent)
    patch_builder(p.with_name("BuildSkinBundle.cs"))
    # Avoid a circular import between convert_batch -> prepare_conversion ->
    # content_converter: import is made only inside prepare().
    
def default_white_material(tree):
    """Recognize the untextured default material; authored colors stay intact."""
    if tree.get("m_Name")!="Default-Material":return False
    saved=tree.get("m_SavedProperties")
    if not isinstance(saved,dict):return False
    maps=saved.get("m_TexEnvs")
    if not isinstance(maps,list) or not maps:return False
    for _,entry in maps:
        ptr=entry.get("m_Texture")
        if not isinstance(ptr,dict) or ptr.get("m_FileID")!=0 or ptr.get("m_PathID")!=0:return False
    colors=dict(saved.get("m_Colors") or [])
    white=colors.get("_Color")
    emission=colors.get("_EmissionColor")
    if not isinstance(white,dict) or any(white.get(k)!=1 for k in ("r","g","b","a")):return False
    if not isinstance(emission,dict) or any(emission.get(k)!=0 for k in ("r","g","b")):return False
    return True

def placeholder_cube_visual(env,path):
    """Reject solely built-in cube/default white rendering, not authored meshes."""
    root=container_asset(env,path,"GameObject")
    seen=set();filters=[];renderers=[]
    def visit(ref):
        if ref.path_id in seen or len(seen)>=128:return False
        seen.add(ref.path_id);g=ref.read()
        for pair in g.m_Component:
            o=pair.component.deref()
            if o is None:return False
            if o.type.name=="Transform":
                for child in o.read().m_Children:
                    if not visit(child.deref().read().m_GameObject):return False
            elif o.type.name=="MeshFilter":
                p=o.read().m_Mesh
                if p.m_FileID<1 or p.m_FileID>len(o.assets_file.externals) or p.path_id!=10202:return False
                if not str(o.assets_file.externals[p.m_FileID-1].path).casefold().endswith("/unity default resources"):return False
                filters.append(ref.path_id)
            elif o.type.name=="MeshRenderer":
                mats=o.read().m_Materials
                if not mats:return False
                for p in mats:
                    if p.m_FileID or not p.path_id:return False
                    m=p.deref()
                    if m.type.name!="Material" or not default_white_material(m.read_typetree()):return False
                renderers.append(ref.path_id)
            else:return False
        return True
    return visit(root) and bool(filters) and sorted(filters)==sorted(renderers)

def prep_variant(archive,variant,allow_partial=False):
    import UnityPy
    r=variant["record"]
    with zipfile.ZipFile(variant["archive"]) as z:
        sm=load_json(z.read(r["manifest"]));raw=z.read(r["bundle"])
    if variant["kind"]!="model-only":return None,sm,raw
    with zipfile.ZipFile(archive) as z:
        files=bounded_zip(z);p=variant["source_manifest"]
        original=load_json(z.read(files[p]))
        pair=p[:-len(".custom.json")].casefold()
        roots=[f for n,f in files.items() if n.casefold()==pair]
        if len(roots)!=1:raise ValueError("Missing or ambiguous source bundle")
        raw0=z.read(roots[0])
    changes=distinct_clip_names(UnityPy.load(raw),sm["soloSkin"]) if allow_partial else {}
    raw=apply_clip_names(raw,changes)
    manifest,payload,notes=adapt(original,UnityPy.load(raw0),UnityPy.load(raw),sm["soloSkin"],allow_partial)
    if changes:notes.append("Preserved distinct authored animation states by naming "+str(len(changes))+" same-named clips using their exact Unity object IDs.")
    c=manifest["character"]
    sm["soloSkin"]["iosContentClips"]=list(dict.fromkeys(c[x] for x in ("walk","idle","run","jump","fall","surf") if x in c))
    try:
        from visual_extract import visual_bundle
        from projectile_extract import add_root,validate_visual
        expanded,projectile_path=add_root(raw0,original["weapon"])
        skin=dict(sm["soloSkin"],iosProjectilePath=projectile_path)
        combined=visual_bundle(expanded,skin,original["skins"])
        combined=apply_clip_names(combined,changes)
        visual_env=UnityPy.load(combined)
        validate_visual(visual_env,projectile_path)
        if placeholder_cube_visual(visual_env,projectile_path):
            raise ValueError("Original projectile is only a default white cube placeholder")
        sm["soloSkin"]=skin;raw=combined
        manifest["weapon"]["projectileVisual"]=projectile_path
        notes.append("Recovered original projectile mesh/Animator/trail visuals, stripped all gameplay and audio components.")
    except Exception as e:
        notes.append("Original projectile visuals not recoverable: "+str(e)[:160]+". Native host visuals retained.")
    return (manifest,payload,notes),sm,raw

def write_normalized(path,r,sm,raw):
    with zipfile.ZipFile(path,"x",zipfile.ZIP_DEFLATED) as z:
        z.writestr(r["manifest"],json.dumps(sm,indent=2,ensure_ascii=True));z.writestr(r["bundle"],raw)

def convert(archive,work,requested,target,assetripper=None,unity=None,plan_only=False,allow_partial=False):
    if archive.stat().st_size>MAX_ZIP:raise ValueError("ZIP exceeds download/inspection limit")
    ready=already_native(archive)
    if ready:
        if not plan_only:
            work.mkdir();out=work/"output";out.mkdir();dest=out/(ready["id"]+"-iOS.zip")
            if ready["kind"]=="ready-content":
                with zipfile.ZipFile(archive) as z:
                    manifest=load_json(z.read("manifest.json"))
                    payload={f["path"]:z.read(f["path"]) for f in manifest["files"]}
                c=manifest.get("character")
                if c:
                    name=c["bundle"]
                    patched,changed=fix_content_animation(payload[name],c)
                    if changed:
                        payload[name]=patched
                        package_out(dest,manifest,payload)
                        ready["note"]="Original data and Lua preserved; competing Animator controller reference cleared."
                    else:shutil.copyfile(archive,dest)
                else:shutil.copyfile(archive,dest)
            else:shutil.copyfile(archive,dest)
            (out/"conversion-report.json").write_text(json.dumps({"converted":[dict(ready,artifact=dest.name)],"skipped":[]},indent=2))
        return {"needs_unity":False,"compatible":[ready],"skipped":[]}
    work.mkdir(exist_ok=True);norm=work/"normalized";norm.mkdir()
    variants,skipped=stage(archive,norm,requested,target)
    reports=[];out=work/"output";out.mkdir()
    for i,v in enumerate(variants,1):
        r=v["record"];info=None;sm=None;raw=None
        try:info,sm,raw=prep_variant(archive,v,allow_partial)
        except Exception as e:
            # Preserve existing known-good skin conversion for unsupported content.
            fallback=str(e)[:200]
        else:fallback=None
        kind="experimental-content" if info else v["kind"]
        row={"manifest":v["source_manifest"],"name":v["skin"],"kind":kind,"importTab":"Gameplay" if info else "Skins"}
        if info:row["notes"]=info[2];row["character"]=info[0]["character"]["name"];row["weapon"]=info[0]["weapon"]["name"];row["jiggleBoneCount"]=len(info[0]["character"].get("jiggleBones",[]))
        elif fallback:row["notes"]=["Full content not convertible: "+fallback,"Visual-only fallback."]
        if info:
            row["projectileVisual"]=bool(info[0]["weapon"].get("projectileVisual"))
            row["nativeWeaponFallback"]=any(n.startswith("Native weapon fallback:") for n in info[2])
        if plan_only:reports.append(row);continue
        def rebuild(source,local):
            env=dict(os.environ);env.pop("IOS_CONTENT_CONVERT",None)
            if info:env["IOS_CONTENT_CONVERT"]="1"
            subprocess.run([sys.executable,str(HERE/"convert_skin.py"),str(source),"--assetripper",str(assetripper.resolve()),"--unity",str(unity.resolve()),"--work",str(local),"--manifest",r["manifest"]],check=True,env=env)
            converted=local/"converted-skin.zip";summary=inspect(converted)["records"][0]
            if summary["target_platform"]!=9 or not summary["all_references_resolved"] or SHADER not in summary["shaders"]:raise ValueError("Rebuilt model failed iOS shader/reference validation")
            if info:
                import UnityPy
                with zipfile.ZipFile(converted) as z:bundle=z.read(summary["bundle"])
                env=UnityPy.load(bundle)
                available={a.read().m_Name for a in env.container.values() if a.type.name=="AnimationClip"}
                clips=set(sm["soloSkin"]["iosContentClips"])
                projectile=info[0]["weapon"].get("projectileVisual")
                blocked=BLOCKED-{"TrailRenderer"} if projectile else BLOCKED
                if not clips<=available or blocked.intersection(summary["objects"]):raise ValueError("Rebuilt content lacks explicitly addressable animation clips or includes nonvisual objects")
                if projectile:
                    from projectile_extract import validate_visual
                    validate_visual(env,projectile)
                manifest,payload,notes=info
                bundle,changed=fix_content_animation(bundle,manifest["character"])
                if changed:notes.append("Device-tested animation fix: cleared competing root Animator controller; movement clips retained.")
                dest=out/(output_name(r,i).removesuffix("-iOS.zip")+"-Content-iOS.zip")
                package_out(dest,manifest,dict(payload,**{"model.bundle":bundle}))
            else:
                if converted.stat().st_size>MAX_MODEL_BYTES:raise ValueError("Skin exceeds 64 MiB")
                dest=out/output_name(r,i);shutil.copyfile(converted,dest)
            return dest
        try:
            source=v["archive"]
            if info:
                source=norm/f"{i:02d}-content.zip";write_normalized(source,r,sm,raw)
            local=work/f"variant-{i:02d}"
            try:
                dest=rebuild(source,local)
            except Exception as visual_error:
                # A projectile asset failing Unity import must not kill an
                # otherwise compatible new character. Retry the original model
                # once without that optional visual root; do not retry loops.
                if not info or not info[0]["weapon"].get("projectileVisual"):raise
                info[0]["weapon"].pop("projectileVisual")
                sm["soloSkin"].pop("iosProjectilePath",None)
                info[2].append("Projectile visual iOS rebuild failed; reverted to native visuals: "+str(visual_error)[:160])
                row["projectileVisual"]=False
                with zipfile.ZipFile(v["archive"]) as original:plain=original.read(r["bundle"])
                if allow_partial:
                    import UnityPy
                    plain=apply_clip_names(plain,distinct_clip_names(UnityPy.load(plain),sm["soloSkin"]))
                fallback=norm/f"{i:02d}-content-native-fallback.zip";write_normalized(fallback,r,sm,plain)
                dest=rebuild(fallback,work/f"variant-{i:02d}-fallback")
            row["artifact"]=dest.name;reports.append(row)
        except Exception as e:
            skipped.append(dict(row,reason="Conversion failed: "+str(e)[:200]))
    if not plan_only:
        (out/"conversion-report.json").write_text(json.dumps({"converted":reports,"skipped":skipped},indent=2,ensure_ascii=True))
        if not reports:raise ValueError("No variants converted; inspect conversion report and Unity logs")
    return {"needs_unity":True,"compatible":reports,"skipped":skipped}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("archive",type=pathlib.Path,nargs="?")
    p.add_argument("--install-adapter",type=pathlib.Path);p.add_argument("--skin-only",action="store_true");p.add_argument("--allow-partial",action="store_true")
    p.add_argument("--manifest",default="");p.add_argument("--model-target",default="SirOofie",type=character_id)
    p.add_argument("--plan-only",action="store_true");p.add_argument("--github-output",type=pathlib.Path)
    p.add_argument("--assetripper",type=pathlib.Path);p.add_argument("--unity",type=pathlib.Path);p.add_argument("--work",type=pathlib.Path)
    a=p.parse_args()
    if a.install_adapter:install_adapter(a.install_adapter);return
    if not a.archive:p.error("archive required")
    archive=a.archive.resolve(strict=True)
    # Exactly the existing visual-only path when checked.
    if a.skin_only:
        argv=[sys.executable,str(HERE/"convert_batch.py"),str(archive),"--manifest",a.manifest,"--model-target",str(a.model_target)]
        if a.plan_only:argv+=["--plan-only"]
        else:
            if not all((a.assetripper,a.unity,a.work)):p.error("Unity, AssetRipper and work required for skin-only")
            argv+=["--assetripper",str(a.assetripper),"--unity",str(a.unity),"--work",str(a.work)]
        env=dict(os.environ);env.pop("IOS_CONTENT_CONVERT",None)
        subprocess.run(argv,check=True,env=env);plan={"needs_unity":True}
    elif a.plan_only:
        with tempfile.TemporaryDirectory(prefix="content-plan-") as tmp:plan=convert(archive,pathlib.Path(tmp)/"work",a.manifest,a.model_target,plan_only=True,allow_partial=a.allow_partial)
        print(json.dumps(plan,indent=2,ensure_ascii=True))
    else:
        if not a.work:p.error("--work required")
        if not already_native(archive) and not all((a.assetripper,a.unity)):p.error("Unity/AssetRipper required for model conversion")
        plan=convert(archive,a.work.resolve(),a.manifest,a.model_target,a.assetripper,a.unity,allow_partial=a.allow_partial)
        print(json.dumps(plan,indent=2,ensure_ascii=True))
    if a.github_output:
        with a.github_output.open("a") as f:f.write("needs_unity="+str(plan["needs_unity"]).lower()+"\n")
if __name__=="__main__":main()
