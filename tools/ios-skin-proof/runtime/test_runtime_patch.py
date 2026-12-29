import pathlib
import subprocess
import sys
import tempfile
import unittest
from apply_runtime_patch import patch, patch_menu

BASE=pathlib.Path(__file__).resolve().parent
FIXTURE=pathlib.Path(sys.argv.pop(1)) if __name__=="__main__" and len(sys.argv)>1 else None
class PatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The original file is supplied by the existing source tree, not embedded
        # in this proof. Test through the pinned source as used by the builder.
        cls.original=FIXTURE.read_text() if FIXTURE and FIXTURE.is_file() else None
        if cls.original is None: raise unittest.SkipTest("Pass path to original PlayerRenderer.cs")
    def test_targets_only_visual_path(self):
        out=patch(self.original)
        self.assertIn("IosSkinMods.GetPrefab(characterData.eCharacter)",out)
        self.assertIn("Instantiate(visualPrefab, transform)",out)
        self.assertIn("this.characterData = characterData;",out)
        self.assertEqual(out.count("SaveManager.Instance.config.preferences.GetCharacterSkin"),self.original.count("SaveManager.Instance.config.preferences.GetCharacterSkin"))
        self.assertIn("usingIosSkin || characterData is OpenBonkExternalCharacterData",out)
    def test_mismatch_fails(self):
        with self.assertRaises(ValueError):patch(self.original.replace("private GameObject rendererObject;","private GameObject unexpected;"))
    def test_double_patch_fails(self):
        with self.assertRaises(ValueError):patch(patch(self.original))
    def test_picker_menu_lifecycle(self):
        source="class MainMenu {\n\tprivate void Start()\n\t{\n\t}\n\tprivate void OnDestroy()\n\t{\n\t}\n}"
        out=patch_menu(source)
        self.assertIn("OnEnable() { IosSkinMods.ShowPickerButton(true); }",out)
        self.assertIn("OnDisable() { IosSkinMods.ShowPickerButton(false); }",out)
        with self.assertRaises(ValueError):patch_menu(out)
    def test_cli_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            renderer=root/"PlayerRenderer.cs"
            renderer.write_text(self.original)
            cmd=[sys.executable,str(BASE/"apply_runtime_patch.py"),str(root)]
            subprocess.run(cmd,check=True)
            self.assertEqual(renderer.read_text(),patch(self.original))
            self.assertTrue((root/"IosSkinMods.cs").is_file())
            r=subprocess.run(cmd,capture_output=True)
            self.assertNotEqual(r.returncode,0)
            self.assertEqual(renderer.read_text(),patch(self.original))

if __name__=="__main__":
    unittest.main()
