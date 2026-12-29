import json,pathlib,tempfile,unittest,zipfile
from convert_model_only import source, prune_visual_project

class ModelTests(unittest.TestCase):
    def test_manifest_visual_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"full.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("mod",b"test")
                z.writestr("mod.custom.json",json.dumps({"version":"1.4.0","character":{"characterName":"Model","prefabPath":"Assets/Model.prefab","iconPath":"Assets/Icon.png","author":"Author","eCharacter":12345},"weapon":{"weaponName":"weapon"},"passive":{},"skins":[{"skinName":"Black","iconPath":"Assets/Icon.png","materialPaths":["Assets/Mat.mat"]}]}))
            name,m,raw=source(p,2,"Black")
            self.assertEqual(name,"mod-model");self.assertEqual(raw,b"test")
            self.assertEqual(m["soloSkin"]["eCharacter"],2)
            self.assertNotIn("weapon",m);self.assertNotIn("passive",m)
    def test_prune_unrelated_media(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);a=p/"Assets";a.mkdir()
            for name,guid,body in [("Model.prefab","a"*32,"%YAML\nguid: "+"d"*32),("Icon.png","b"*32,"png"),("Mat.mat","c"*32,"%YAML"),("Mesh.asset","d"*32,"%YAML"),("Sound.wav","e"*32,"sound"),("Weapon.prefab","f"*32,"%YAML")]:
                (a/name).write_text(body);(a/(name+".meta")).write_text("guid: "+guid+"\n")
            skin={"prefabPath":"Assets/Model.prefab","iconPath":"Assets/Icon.png","materialPaths":["Assets/Mat.mat"]}
            keep=prune_visual_project(p,skin)
            self.assertIn("Assets/Mesh.asset",keep)
            self.assertFalse((a/"Sound.wav").exists());self.assertFalse((a/"Weapon.prefab").exists())
    def test_reject_media_dependency(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);a=p/"Assets";a.mkdir()
            for name,guid,body in [("Model.prefab","a"*32,"%YAML\nguid: "+"d"*32),("Icon.png","b"*32,"png"),("Mat.mat","c"*32,"%YAML"),("Sound.wav","d"*32,"sound")]:
                (a/name).write_text(body);(a/(name+".meta")).write_text("guid: "+guid+"\n")
            skin={"prefabPath":"Assets/Model.prefab","iconPath":"Assets/Icon.png","materialPaths":["Assets/Mat.mat"]}
            with self.assertRaisesRegex(ValueError,"Unexpected visual dependency"):
                prune_visual_project(p,skin)
if __name__=="__main__":unittest.main()
