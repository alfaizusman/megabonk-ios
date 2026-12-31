#!/usr/bin/env python3
from pathlib import Path
import plistlib, tempfile, unittest
from xcode_duo import prepare, scene_manifest, verify


class XcodeDuoTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        for folder in ("Classes/UI", "Unity-iPhone.xcodeproj", "Frameworks/UnityFramework.framework"):
            (self.root / folder).mkdir(parents=True)
        (self.root / "Classes/UnityAppController.h").write_text("#define IMPL_APP_CONTROLLER_SUBCLASS(ClassName)")
        self.project = self.root / "Unity-iPhone.xcodeproj/project.pbxproj"
        self.project.write_text('/* MegabonkScene.mm in Sources */\nA = (\n\t"-ld64",\n\t"-ObjC",\n);\nB = "-ObjC -Wl,-ld_classic";\n')
        self.plist({"CFBundleName": "Megabonk"})
        (self.root / "Frameworks/UnityFramework.framework/UnityFramework").write_bytes(b"x MegabonkSceneDelegate x")

    def plist(self, value):
        (self.root / "Info.plist").write_bytes(plistlib.dumps(value))

    def read(self):
        return plistlib.loads((self.root / "Info.plist").read_bytes())

    def test_export(self):
        prepare(self.root)
        self.assertEqual(self.read(), {"CFBundleName": "Megabonk", "UIRequiresFullScreen": True,
                                       "UIApplicationSceneManifest": scene_manifest()})
        text = self.project.read_text()
        self.assertNotIn("ld64", text)
        self.assertNotIn("ld_classic", text)
        self.assertEqual(text.count("-ObjC"), 2)

    def test_export_rejects_missing_scene_source(self):
        self.project.write_text("empty")
        self.assertRaises(ValueError, prepare, self.root)
        self.assertEqual(self.read(), {"CFBundleName": "Megabonk"})

    def test_verify(self):
        good = {"DTSDKName": "iphoneos27.1", "UIRequiresFullScreen": True, "UIApplicationSceneManifest": scene_manifest()}
        for sdk in ("iphoneos27.1", "iphoneos27.2", "iphoneos28.0"):
            self.plist({**good, "DTSDKName": sdk}); verify(self.root)
        for bad in ({"DTSDKName": "iphoneos27.0"}, {"DTSDKName": "iphoneos26.5"}, {"DTSDKName": ""},
                    {"UIApplicationSceneManifest": {}}, {"UIRequiresFullScreen": False}):
            self.plist({**good, **bad}); self.assertRaises(ValueError, verify, self.root)


if __name__ == "__main__":
    unittest.main()
