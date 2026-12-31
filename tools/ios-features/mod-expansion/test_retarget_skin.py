import json
import pathlib
import tempfile
import unittest
import zipfile
from retarget_skin import retarget_zip, retarget_outputs


class RetargetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def skin(self, name="skin.zip", character=12):
        path = self.root/name
        manifest = {"version": "1.4.0", "soloSkin": {"eCharacter": character,
            "skinName": "Synthetic", "prefabPath": "assets/model.prefab",
            "jiggleBones": [{"path": "root/bone", "stiffness": 0.25}]}}
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("Skins/test.custom.json", json.dumps(manifest))
            z.writestr("Skins/test", b"synthetic iOS model bytes")
        return path, manifest

    def test_only_character_field_changes(self):
        path, manifest = self.skin()
        self.assertEqual(retarget_zip(path, 2), 12)
        manifest["soloSkin"]["eCharacter"] = 2
        with zipfile.ZipFile(path) as z:
            self.assertEqual(z.testzip(), None)
            self.assertEqual(json.loads(z.read("Skins/test.custom.json")), manifest)
            self.assertEqual(z.read("Skins/test"), b"synthetic iOS model bytes")

    def test_same_target_is_byte_identical(self):
        path, _ = self.skin(character=2)
        old = path.read_bytes()
        self.assertEqual(retarget_zip(path, 2), 2)
        self.assertEqual(path.read_bytes(), old)

    def test_invalid_target_and_bad_layout_leave_zip_unchanged(self):
        path, _ = self.skin()
        old = path.read_bytes()
        for target in (-1, 21, True):
            with self.assertRaises(ValueError):
                retarget_zip(path, target)
        self.assertEqual(path.read_bytes(), old)
        with zipfile.ZipFile(path, "a") as z:
            z.writestr("../escape", b"x")
        old = path.read_bytes()
        with self.assertRaises(ValueError):
            retarget_zip(path, 2)
        self.assertEqual(path.read_bytes(), old)

    def test_report_skin_and_gameplay(self):
        skin, _ = self.skin()
        gameplay = self.root/"game-Content-iOS.zip"
        gameplay.write_bytes(b"unchanged gameplay package")
        report = self.root/"conversion-report.json"
        report.write_text(json.dumps({"converted": [
            {"artifact": skin.name, "kind": "isolated-skin", "records": [{"kind": "soloSkin", "character": 12}]},
            {"artifact": gameplay.name, "kind": "experimental-content"}], "skipped": []}))
        self.assertEqual(retarget_outputs(self.root, 2), [
            {"artifact": skin.name, "original": "Noelle", "target": "SirOofie", "changed": True}])
        data = json.loads(report.read_text())
        self.assertEqual(data["converted"][0]["records"][0]["character"], 2)
        self.assertEqual(data["converted"][0]["skinTarget"], "SirOofie")
        self.assertEqual(data["converted"][1], {"artifact": gameplay.name, "kind": "experimental-content"})
        self.assertEqual(gameplay.read_bytes(), b"unchanged gameplay package")

    def test_fallback_report_no_nested_record(self):
        skin, _ = self.skin(character=2)
        report = self.root/"conversion-report.json"
        report.write_text(json.dumps({"converted": [{"artifact": skin.name, "kind": "model-only"}], "skipped": []}))
        result = retarget_outputs(self.root, 0)
        self.assertEqual(result[0]["target"], "Fox")
        self.assertEqual(json.loads(report.read_text())["converted"][0]["skinTarget"], "Fox")


if __name__ == "__main__":
    unittest.main()
