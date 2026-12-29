import json
import pathlib
import tempfile
import unittest
import zipfile
from unittest.mock import patch
from inspect_skin import inspect, normalized, asset_refs
from convert_skin import package
from prepare_conversion import prepare

S={"skinName":"Test","eCharacter":1,"prefabPath":"Assets/Mod/Model.prefab","iconPath":"Assets/Mod/Icon.png","materialPaths":["Assets/Mod/Mat.mat"]}
D={"target_platform":19,"target":"Windows x64","requires_platform_rebuild":True,"all_references_resolved":True,"objects":{"Mesh":1,"SkinnedMeshRenderer":1,"AnimationClip":1}}
class Proof(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.root=pathlib.Path(self.d.name)
        self.z=self.root/"mod.zip"
    def make(self,files):
        with zipfile.ZipFile(self.z,"w") as z:
            for k,v in files.items():z.writestr(k,v)
    def valid(self):
        self.make({"BepInEx/plugins/skin.custom.json":json.dumps({"version":"1.4.0","soloSkin":S}),"BepInEx/plugins/skin":b"UnityFS\0fake"})
    def test_unsafe(self):
        for p in ("../x","a/../b","/a","C:/a","a\\b","a//b"):
            with self.assertRaises(ValueError):normalized(p)
    def test_archive_unsafe(self):
        self.make({"../bad":b"No"})
        with self.assertRaises(ValueError):inspect(self.z)
    def test_case_collision(self):
        self.make({"x":b"1","X":b"2"})
        with self.assertRaises(ValueError):inspect(self.z)
    def test_character_deferred(self):
        self.make({"mod.custom.json":json.dumps({"character":{},"weapon":{}})})
        self.assertEqual(inspect(self.z)["records"][0]["status"],"not-in-skin-proof")
    def test_missing_bundle(self):
        self.make({"mod.custom.json":json.dumps({"soloSkin":S})})
        self.assertEqual(inspect(self.z)["records"][0]["status"],"missing-paired-bundle")
    def test_nested_skin(self):
        self.valid()
        with patch("inspect_skin.bundle_summary",return_value=D):
            self.assertEqual(inspect(self.z)["records"][0]["status"],"rebuild-needed")
    def test_invalid_refs(self):
        with self.assertRaises(ValueError):asset_refs({**S,"materialPaths":[]})
    def test_prepare_case_mapping(self):
        self.valid()
        project=self.root/"recovered"
        (project/"ProjectSettings").mkdir(parents=True)
        (project/"ProjectSettings/ProjectVersion.txt").touch()
        for name in ["Assets/mod/Model.prefab","Assets/mod/Icon.png","Assets/mod/Mat.mat"]:
            f=project/name;f.parent.mkdir(parents=True,exist_ok=True);f.touch()
        with patch("inspect_skin.bundle_summary",return_value=D):
            plan=prepare(self.z,project,self.root/"bundles")
            self.assertEqual(plan["prefab"],"Assets/mod/Model.prefab")
            self.assertEqual(plan["addresses"][0],"assets/mod/model.prefab")
            self.assertTrue((project/"Assets/Editor/BuildSkinBundle.cs").is_file())
            self.assertTrue((project/"Assets/GeneratedSkinShaders/SkinPreview.shader").is_file())
            with self.assertRaises(ValueError):prepare(self.z,project,self.root/"bundles")
    def test_package_rejects_wrong_target(self):
        self.valid()
        f=self.root/"bundle";f.write_bytes(b"test")
        with patch("inspect_skin.bundle_summary",return_value=D): r=inspect(self.z)["records"][0]
        with patch("convert_skin.bundle_summary",return_value=D):
            with self.assertRaises(ValueError):package(self.z,r,f,self.root/"out.zip")
    def test_package_accepts_ios_preserves_manifest(self):
        self.valid()
        f=self.root/"bundle";f.write_bytes(b"test")
        with patch("inspect_skin.bundle_summary",return_value=D):r=inspect(self.z)["records"][0]
        out=self.root/"out.zip"
        with patch("convert_skin.bundle_summary",return_value={**D,"target_platform":9}):
            package(self.z,r,f,out)
        with zipfile.ZipFile(out) as z,zipfile.ZipFile(self.z) as original:
            self.assertEqual(z.read(r["manifest"]),original.read(r["manifest"]))
            self.assertEqual(z.read(r["bundle"]),b"test")
    def test_package_rejects_standard_shader_when_preview_required(self):
        self.valid()
        f=self.root/"bundle";f.write_bytes(b"test")
        with patch("inspect_skin.bundle_summary",return_value=D):r=inspect(self.z)["records"][0]
        with patch("convert_skin.bundle_summary",return_value={**D,"target_platform":9,"shaders":["Standard"]}):
            with self.assertRaises(ValueError):package(self.z,r,f,self.root/"out.zip",require_preview_shader=True)
    def test_package_rejects_missing_animation(self):
        self.valid()
        f=self.root/"bundle";f.write_bytes(b"test")
        with patch("inspect_skin.bundle_summary",return_value=D):r=inspect(self.z)["records"][0]
        with patch("convert_skin.bundle_summary",return_value={**D,"target_platform":9,"objects":{"Mesh":1,"SkinnedMeshRenderer":1}}):
            with self.assertRaises(ValueError):package(self.z,r,f,self.root/"out.zip")
if __name__=="__main__":unittest.main()
