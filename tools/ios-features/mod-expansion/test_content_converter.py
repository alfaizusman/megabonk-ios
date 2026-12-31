import hashlib,json,pathlib,tempfile,unittest,zipfile
from unittest.mock import patch, Mock
from types import SimpleNamespace
from content_converter import (add_clips_to_plan, already_native, base_stats, convert, install_adapter,
    load_json, package_out, safe_content_path, lua_hook, fix_content_animation, authored_model_scale, deduplicate_build_plan, patch_single_material_map, normalize_humanoid_root_xz, paired_sprite_texture, explosion_radius_override, select_projectile, UnsupportedProjectileClass, distinct_clip_names, default_white_material)

class ContentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_stats(self):
        self.assertEqual(base_stats({"statModifiers":[{"stat":25,"modifyType":0,"modification":.2}]}),
                         [{"stat":"MoveSpeedMultiplier","mode":"Addition","amount":.2}])
        for i,m,v in [(13,2,1),(999,1,2),(25,1,-1),(25,0,-2),(25,2,True)]:
            with self.assertRaises(ValueError):base_stats({"statModifiers":[{"stat":i,"modifyType":m,"modification":v}]})
    def test_authored_uniform_root_scale(self):
        transform=Mock();transform.type.name="Transform"
        transform.read.return_value=SimpleNamespace(m_LocalScale=SimpleNamespace(x=2.3,y=2.3,z=2.3))
        root=Mock();root.read.return_value=SimpleNamespace(m_Component=[SimpleNamespace(component=SimpleNamespace(deref=lambda:transform))])
        with patch("content_converter.container_asset",return_value=root):
            self.assertEqual(authored_model_scale(None,{"prefabPath":"model.prefab"}),2.3)
            transform.read.return_value.m_LocalScale.y=1.0
            with self.assertRaises(ValueError):authored_model_scale(None,{"prefabPath":"model.prefab"})
    def test_exact_clip_names(self):
        a=self.root/"Assets/AnimationClip";a.mkdir(parents=True)
        (a/"not-the-name.anim").write_text("%YAML 1.1\nAnimationClip:\n  m_Name: NEW IDLE FR\n")
        (a/"run.anim").write_text("%YAML 1.1\nAnimationClip:\n  m_Name: run\n")
        plan={"paths":["Assets/prefab.prefab"],"addresses":["assets/prefab.prefab"]}
        self.assertEqual(add_clips_to_plan(self.root,plan,{}),plan)
        add_clips_to_plan(self.root,plan,{"iosContentClips":["NEW IDLE FR","run"]})
        self.assertEqual(plan["paths"][-2:],["Assets/AnimationClip/not-the-name.anim","Assets/AnimationClip/run.anim"])
        self.assertEqual(plan["addresses"][-2:],["assets/ios-content-animation/00.anim","assets/ios-content-animation/01.anim"])
        (a/"another.anim").write_text("AnimationClip:\n  m_Name: run\n")
        with self.assertRaises(ValueError):add_clips_to_plan(self.root,plan,{"iosContentClips":["run"]})
    def test_ready_lua_without_unity(self):
        source=self.root/"speed.zip"
        with zipfile.ZipFile(source,"w") as z:
            z.writestr("manifest.json",json.dumps({"id":"speed","api":1,"hook":"move_speed_multiplier","enabled":False}))
            z.writestr("main.lua","return 1.15")
        self.assertEqual(already_native(source)["kind"],"ready-lua")
        work=self.root/"output"
        p=convert(source,work,"",2)
        self.assertFalse(p["needs_unity"])
        self.assertEqual((work/"output/speed-iOS.zip").read_bytes(),source.read_bytes())
    def test_native_content_hash_and_passthrough(self):
        m={"id":"test-bolt","api":3,"kind":"content","weapon":{"effect":"lightning"}}
        payload={"main.lua":b"return {attack=function() return 1 end}","icon.png":b"original test bytes"}
        p=self.root/"bolt.zip";package_out(p,m,payload)
        with zipfile.ZipFile(p) as z:
            got=json.loads(z.read("manifest.json"))
            self.assertEqual({x["path"]:x["sha256"] for x in got["files"]},
                             {x:hashlib.sha256(v).hexdigest() for x,v in payload.items()})
        self.assertEqual(already_native(p)["kind"],"ready-content")
        bad=self.root/"bad.zip"
        with zipfile.ZipFile(p) as original,zipfile.ZipFile(bad,"w") as z:
            for n in original.namelist():z.writestr(n,b"wrong" if n=="main.lua" else original.read(n))
        with self.assertRaises(ValueError):already_native(bad)
    def test_reject_code_and_duplicate_json(self):
        for p in ["../foo","/bad","x.dll","x.EXE","x\\y","a//b","a/.."]:
            with self.assertRaises(ValueError):safe_content_path(p)
        with self.assertRaises(ValueError):load_json(b'{"api":3,"api":1}')
        self.assertTrue(lua_hook("stat_add:Luck"))
        self.assertFalse(lua_hook("stat_add:Unused0"))
        self.assertFalse(lua_hook("run_anything"))
    def test_animation_patch_only_changes_root_controller(self):
        class Obj:
            def __init__(self, oid, kind, raw, tree=None):
                self.path_id=oid; self.type=SimpleNamespace(name=kind);self.raw=raw;self.tree=tree
                self.assets_file=SimpleNamespace(target_platform=9)
            def get_raw_data(self):return self.raw
            def read_typetree(self):return dict(self.tree)
            def save_typetree(self,tree):
                self.tree=tree;self.raw=b"controller cleared"
            def read(self):return SimpleNamespace(m_Name="walk")
        before_controller={"m_FileID":0,"m_PathID":12};after_controller={"m_FileID":0,"m_PathID":0}
        animator=Obj(1,"Animator",b"old animator",{"m_Controller":before_controller,"m_Enabled":1})
        output_animator=Obj(1,"Animator",b"controller cleared",{"m_Controller":after_controller,"m_Enabled":1})
        mesh=Obj(2,"Mesh",b"unchanged mesh")
        bundle=Obj(3,"AssetBundle",b"unchanged bundle")
        clip=Obj(4,"AnimationClip",b"unchanged clip")
        root=Mock();root.read.return_value=SimpleNamespace(m_Component=[SimpleNamespace(component=SimpleNamespace(deref=lambda:animator))])
        original=SimpleNamespace(files={"bundle":SimpleNamespace(save=lambda **k:b"fixed bundle")},
                                 objects=[animator,mesh,bundle,clip],container={"clip":clip})
        rebuilt=SimpleNamespace(files=original.files,objects=[output_animator,mesh,bundle,clip],container={"clip":clip})
        character={"model":"model.prefab","walk":"walk"}
        with patch("UnityPy.load",side_effect=[original,rebuilt]),patch("content_converter.container_asset",return_value=root):
            self.assertEqual(fix_content_animation(b"original",character),(b"fixed bundle",True))
            self.assertEqual(animator.tree["m_Controller"],after_controller)
        with patch("UnityPy.load",return_value=original),patch("content_converter.container_asset",return_value=root):
            self.assertEqual(fix_content_animation(b"fixed bundle",character),(b"fixed bundle",False))
    def test_animation_fix_not_used_for_weapon_passthrough(self):
        path=self.root/"weapon.zip"
        package_out(path,{"id":"weapon","api":3,"kind":"content","weapon":{"effect":"arrow"}},{"main.lua":b"return {}","icon.png":b"test"})
        with patch("content_converter.fix_content_animation",side_effect=AssertionError("weapon-only cannot invoke animator patch")):
            self.assertFalse(convert(path,self.root/"out","",2)["needs_unity"])
        self.assertEqual((self.root/"out/output/weapon-iOS.zip").read_bytes(),path.read_bytes())
    def test_expanded_projectile_plan_preserves_exact_address(self):
        a=self.root/"Assets/ioscontent";a.mkdir(parents=True)
        (a/"ChrispyScythe.prefab").write_text("prefab")
        anim=self.root/"Assets/AnimationClip";anim.mkdir()
        (anim/"Fall.anim").write_text("AnimationClip:\n  m_Name: Fall\n")
        plan={"paths":[],"addresses":[]}
        add_clips_to_plan(self.root,plan,{"iosContentClips":["Fall"],"iosProjectilePath":"assets/ioscontent/chrispyscythe.prefab"})
        self.assertEqual(plan["projectile"],"Assets/ioscontent/ChrispyScythe.prefab")
        self.assertIn("assets/ioscontent/chrispyscythe.prefab",plan["addresses"])
        self.assertTrue((self.root/"Assets/GeneratedSkinShaders/ProjectileTrail.shader").is_file())
    def test_duplicate_bundle_material_plan_preserves_slots(self):
        plan={"paths":["Assets/model.prefab","Assets/sword.mat","Assets/sword.mat","Assets/coat.mat"],
              "addresses":["assets/model.prefab","assets/sword.mat","assets/sword.mat","assets/coat.mat"],
              "materials":["Assets/sword.mat","Assets/sword.mat","Assets/coat.mat"]}
        mats=plan["materials"][:]
        self.assertIs(deduplicate_build_plan(plan),plan)
        self.assertEqual(plan["paths"],["Assets/model.prefab","Assets/sword.mat","Assets/coat.mat"])
        self.assertEqual(plan["addresses"],["assets/model.prefab","assets/sword.mat","assets/coat.mat"])
        self.assertEqual(plan["materials"],mats)
        self.assertIs(deduplicate_build_plan(plan),plan)
    def test_conflicting_explicit_assets_rejected(self):
        for paths,addresses in [(["A","B"],["x","x"]),(["A","A"],["x","y"]),
                               (["A","a"],["x","x"]),(["A"],[])]:
            with self.assertRaises(ValueError):deduplicate_build_plan({"paths":paths,"addresses":addresses})
    def test_single_material_slot_explicit_mapping(self):
        from visual_extract import map_material_slots
        self.assertEqual(map_material_slots({8},[9],[[9]]),{8:9})
        self.assertEqual(map_material_slots({8},[9],[]),{8:9})
        for current,targets in [({8,10},[9]),({8},[9,10]),({0},[9]),({8},[0])]:
            with self.assertRaises(ValueError):map_material_slots(current,targets,[])
    def test_humanoid_root_horizontal_in_place_only(self):
        def block(axis,values,path="",classid=95):
            body="".join(f"        time: {i}\n        value: {v}\n        inSlope: 3\n        outSlope: -4\n" for i,v in enumerate(values))
            return "  - serializedVersion: 2\n"+body+f"    attribute: {axis}\n    path: {path}\n    classID: {classid}\n    script: {{fileID: 0}}\n"
        x=block("RootT.x",[.1,.02]);y=block("RootT.y",[.5,.3]);z=block("RootT.z",[2.03,3.57])
        other=block("RootQ.x",[.42,.55])+block("RootT.z",[8,9],"Body",4)
        header="AnimationClip:\n  m_FloatCurves:\n";tail="  m_PPtrCurves: []\n  m_EditorCurves: []\n  m_EulerEditorCurves: []\n"
        source=header+x+y+z+other+tail
        result,changed=normalize_humanoid_root_xz(source)
        self.assertTrue(changed)
        self.assertIn(y,result);self.assertIn(other,result)
        self.assertNotIn("value: 3.57",result)
        self.assertEqual(result.count("value: 0\n"),4)
        self.assertEqual(normalize_humanoid_root_xz(result),(result,False))
        small=header+x+y+block("RootT.z",[.1,.2])+tail
        self.assertEqual(normalize_humanoid_root_xz(small),(small,False))
        ambiguous=source.replace("m_EditorCurves: []","m_EditorCurves: [something]")
        self.assertEqual(normalize_humanoid_root_xz(ambiguous),(ambiguous,False))
    def test_sprite_icon_pair_requires_same_local_texture(self):
        file=object();other=object()
        def ptr(kind,pid,asset_file=file,external=0):
            v=Mock();v.type.name=kind;v.path_id=pid;v.m_FileID=external
            v.deref.return_value.assets_file=asset_file
            return v
        t=ptr("Texture2D",101);s=ptr("Sprite",102)
        source=ptr("Texture2D",101)
        s.read.return_value.m_RD.texture=source
        env=SimpleNamespace(container=Mock())
        def select(entries):
            env.container.items.return_value=[("Assets/Portrait.png",x) for x in entries]
            return paired_sprite_texture(env,"assets/portrait.png")
        self.assertEqual(select([t,s]),101)
        self.assertEqual(select([s,t]),101)
        for entries in ([t],[s],[t,s,ptr("Texture2D",103)],[t,ptr("Material",102)]):
            self.assertIsNone(select(entries))
        source.path_id=999;self.assertIsNone(select([t,s]))
        source.path_id=101;source.m_FileID=1;self.assertIsNone(select([t,s]))
        source.m_FileID=0;source.deref.return_value.assets_file=other;self.assertIsNone(select([t,s]))

    def test_explosion_radius_uses_native_default_if_outside_runtime_limits(self):
        for radius in (0.4,1,30):
            self.assertEqual(explosion_radius_override({"explosionRadius":radius}),(radius,None))
        for radius in (5000,.001):
            value,note=explosion_radius_override({"explosionRadius":radius})
            self.assertIsNone(value);self.assertIn("native host radius retained",note)
        self.assertEqual(explosion_radius_override({"explosionRadius":0}),(None,None))
        self.assertEqual(explosion_radius_override({}),(None,None))
        for radius in (float("nan"),float("inf"),-1,True,"5"):
            with self.assertRaises(ValueError):explosion_radius_override({"explosionRadius":radius})

    def test_partial_weapon_fallback_is_opt_in_and_fail_closed(self):
        with patch("content_converter.projectile_effect",return_value=("ProjectileArrow","arrow",{"projectileRadius":.5})):
            self.assertEqual(select_projectile(None,{},True),("ProjectileArrow","arrow",{"projectileRadius":.5},False))
        with patch("content_converter.projectile_effect",side_effect=UnsupportedProjectileClass("unsupported")):
            with self.assertRaises(UnsupportedProjectileClass):select_projectile(None,{})
            self.assertEqual(select_projectile(None,{},True),("unsupported","basic",{},True))
        with patch("content_converter.projectile_effect",side_effect=ValueError("Missing projectile prefab")):
            with self.assertRaisesRegex(ValueError,"Missing projectile"):select_projectile(None,{},True)

    def test_distinct_clip_names_use_actual_object_ids(self):
        def clip(pid,name):
            return SimpleNamespace(path_id=pid,type=SimpleNamespace(name="AnimationClip"),read=lambda:SimpleNamespace(m_Name=name))
        env=SimpleNamespace(objects=[clip(1,"Take 001"),clip(2,"Take 001"),clip(3,"Unique"),clip(4,"iOS_Content_idle")])
        with patch("content_converter.clip_mapping",return_value=({"idle":"Take 001","walk":"Take 001","run":"Take 001","fall":"Unique"},{"idle":1,"walk":2,"run":2,"fall":3})):
            self.assertEqual(distinct_clip_names(env,{}),{1:("Take 001","iOS_Content_idle_1"),2:("Take 001","iOS_Content_walk")})

    def test_default_white_material_does_not_match_authored_appearance(self):
        import copy
        white={"m_Name":"Default-Material","m_SavedProperties":{"m_TexEnvs":[("_MainTex",{"m_Texture":{"m_FileID":0,"m_PathID":0}})],"m_Colors":[("_Color",{"r":1,"g":1,"b":1,"a":1}),("_EmissionColor",{"r":0,"g":0,"b":0,"a":1})]}}
        self.assertTrue(default_white_material(white))
        for change in ("name","texture","color","emission"):
            t=copy.deepcopy(white)
            if change=="name":t["m_Name"]="Leather"
            elif change=="texture":t["m_SavedProperties"]["m_TexEnvs"][0][1]["m_Texture"]["m_PathID"]=7
            elif change=="color":t["m_SavedProperties"]["m_Colors"][0][1]["r"]=.5
            else:t["m_SavedProperties"]["m_Colors"][1][1]["r"]=1
            self.assertFalse(default_white_material(t))

    def test_patch_only_once(self):
        p=self.root/"prepare.py";p.write_text('    editor=project/"Assets/Editor"\n')
        with patch("projectile_extract.patch_visual_extract"),patch("projectile_extract.patch_builder"),patch("content_converter.patch_single_material_map"),patch("content_converter.patch_sprite_icon_roots"):
            install_adapter(p);self.assertIn("add_clips_to_plan(project, plan, skin)",p.read_text());self.assertIn("deduplicate_build_plan(plan)",p.read_text())
        with self.assertRaises(ValueError):install_adapter(p)

if __name__=="__main__":unittest.main()
