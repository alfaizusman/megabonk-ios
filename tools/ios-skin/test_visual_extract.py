import json,pathlib,tempfile,unittest,zipfile
from types import SimpleNamespace
from unittest.mock import patch
from visual_extract import stage,skin_metadata,map_material_slots,removable_physics
from convert_batch import character_id

S={"skinName":"Example","eCharacter":1,"prefabPath":"Assets/A.prefab","iconPath":"Assets/A.png","materialPaths":["Assets/A.mat"]}
C={"characterName":"Model","prefabPath":S["prefabPath"],"iconPath":S["iconPath"],"author":"Creator"}
V={"skinName":"Default","materialPaths":S["materialPaths"],"iconPath":S["iconPath"]}
RAW=b"UnityFS\0fixture"
FULL={"version":"1.4.0","character":C,"skins":[V],"weapon":{"ignore":"weapon"},"passive":{"ignore":"passive"}}
def summary(raw,skin):
    return {"manifest":"example.custom.json","kind":"soloSkin","bundle":"example","character":skin["eCharacter"],"all_references_resolved":True,"target_platform":19,"target":"Windows x64","objects":{"Mesh":1,**({"AudioClip":1} if raw.endswith(b"audio") else {})}}
def fake_inspect(path):
    with zipfile.ZipFile(path) as z:
        m=next(x for x in z.namelist() if x.endswith(".custom.json")); b=m.removesuffix(".custom.json")
        result=summary(z.read(b),json.loads(z.read(m))["soloSkin"]);result.update(manifest=m,bundle=b)
        return {"records":[result]}
class VisualTests(unittest.TestCase):
    def make_zip(self,path,entries):
        with zipfile.ZipFile(path,"w") as z:
            for n,v in entries:z.writestr(n,v)
    def test_metadata_is_visual_only(self):
        m=skin_metadata(FULL,V,2)
        self.assertEqual(set(m),{"version","soloSkin"})
        self.assertEqual(m["soloSkin"]["eCharacter"],2)
        self.assertEqual(m["soloSkin"]["skinName"],"Model Default")
        self.assertNotIn("weapon",m);self.assertNotIn("passive",m)
    def test_nested_mixed_input_preserves_normal_and_extracts_model(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);a=p/"mods.zip"
            self.make_zip(a,[("deep/folder/original",RAW),("deep/folder/original.custom.json",json.dumps({"soloSkin":S})),
                    ("another/model",RAW+b"audio"),("another/model.custom.json",json.dumps(FULL)),
                    ("extras/plugin.dll",b"not run")])
            with patch("visual_extract.bundle_summary",side_effect=summary),patch("visual_extract.inspect",side_effect=fake_inspect),patch("visual_extract.visual_bundle",return_value=RAW) as prune:
                ready,skip=stage(a,p,target=2)
            self.assertFalse(skip);self.assertEqual(len(ready),2)
            self.assertEqual({x["kind"] for x in ready},{"model-only","soloSkin"})
            self.assertEqual({x["record"]["character"] for x in ready},{1,2})
            self.assertEqual(prune.call_count,1)
    def test_media_skin_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);a=p/"mods.zip"
            self.make_zip(a,[("x",RAW+b"audio"),("x.custom.json",json.dumps({"soloSkin":S}))])
            with patch("visual_extract.bundle_summary",side_effect=summary),patch("visual_extract.inspect",side_effect=fake_inspect),patch("visual_extract.visual_bundle",return_value=RAW):
                ready,skip=stage(a,p)
            self.assertEqual(ready[0]["kind"],"isolated-skin")
            self.assertEqual(ready[0]["record"]["character"],1)
    def test_missing_or_unsafe_input(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);a=p/"unsafe.zip"
            self.make_zip(a,[("../escape",b"bad")])
            with self.assertRaises(ValueError):stage(a,p)
            b=p/"missing.zip";self.make_zip(b,[("x.custom.json",json.dumps(FULL))])
            with self.assertRaisesRegex(ValueError,"No compatible visual skins"):stage(b,p)
    def test_invalid_model_skipped_not_fabricated(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);a=p/"mods.zip"
            self.make_zip(a,[("model",RAW),("model.custom.json",json.dumps(FULL))])
            with patch("visual_extract.bundle_summary",side_effect=summary),patch("visual_extract.visual_bundle",side_effect=ValueError("unsupported rig")):
                with self.assertRaisesRegex(ValueError,"unsupported rig"):stage(a,p)
    def test_target_ids(self):
        self.assertEqual(character_id("SirOofie"),2);self.assertEqual(character_id("Fox"),0)
        self.assertEqual(character_id("20"),20)
        with self.assertRaises(Exception):character_id("999")
    def test_material_variant_duplicate_slots_and_unused_declarations(self):
        self.assertEqual(map_material_slots({10,20,99},[100,100,200,300],[[10,10,20,30],[100,100,200,300]]),{10:100,20:200})
    def test_material_variant_conflicts_are_rejected(self):
        with self.assertRaises(ValueError):map_material_slots({10},[100,200],[[10,10]])
        with self.assertRaisesRegex(ValueError,"Ambiguous"):map_material_slots({10,20},[100,200],[[10,30],[20,30]])
    def test_known_physics_only_is_removable(self):
        self.assertTrue(removable_physics(SimpleNamespace(type=SimpleNamespace(name="CapsuleCollider"))))
        self.assertFalse(removable_physics(SimpleNamespace(type=SimpleNamespace(name="AudioSource"))))
        def mono(name,space):
            script=SimpleNamespace(m_ClassName=name,m_Namespace=space,m_AssemblyName="Assembly-CSharp")
            return SimpleNamespace(type=SimpleNamespace(name="MonoBehaviour"),read=lambda:SimpleNamespace(m_Script=SimpleNamespace(deref=lambda:SimpleNamespace(read=lambda:script))))
        self.assertTrue(removable_physics(mono("JiggleRigBuilder","JigglePhysics")))
        self.assertFalse(removable_physics(mono("OtherScript","Game")))
if __name__=="__main__":unittest.main()
