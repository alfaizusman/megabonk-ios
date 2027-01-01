#!/usr/bin/env python3
"""Prepare an exported Xcode project for iPhone Duo, or check the built app.

    xcode_duo.py export PATH/TO/build/iOS
    xcode_duo.py verify PATH/TO/Built.app
"""
from pathlib import Path
import plistlib
import re
import sys

SCENE = "MegabonkSceneDelegate"
ROLE = "UIWindowSceneSessionRoleApplication"


def scene_manifest():
    return {"UIApplicationSupportsMultipleScenes": False,
            "UISceneConfigurations": {ROLE: [{"UISceneConfigurationName": "Default Configuration",
                                              "UISceneDelegateClassName": SCENE}]}}


def prepare(folder):
    folder = Path(folder)
    header = (folder / "Classes/UnityAppController.h").read_text()
    if "IMPL_APP_CONTROLLER_SUBCLASS" not in header:
        raise ValueError("This Unity export cannot use a custom app controller")
    if (folder / "Classes/UI/UnityScene.mm").exists():
        raise ValueError("This Unity version already supports scenes; remove MegabonkScene.mm")
    project = folder / "Unity-iPhone.xcodeproj/project.pbxproj"
    text = project.read_text()
    if "MegabonkScene.mm in Sources" not in text:
        raise ValueError("MegabonkScene.mm is missing from the Xcode project")
    # Older Unity exports may force Apple's retired linker.
    cleaned = re.sub(r'\s*"?(?:-Wl,)?-ld(?:64|_classic)"?,(?=\s)', "", text)
    cleaned = re.sub(r"(?<=[\s\"])(?:-Wl,)?-ld(?:64|_classic)(?=[\s\";])", "", cleaned)
    if cleaned != text:
        project.write_text(cleaned)
    path = folder / "Info.plist"
    info = plistlib.loads(path.read_bytes())
    info["UIApplicationSceneManifest"] = scene_manifest()
    # Keeps the open phone in landscape. Folding still resizes the game.
    info["UIRequiresFullScreen"] = True
    path.write_bytes(plistlib.dumps(info))
    print("IOS_DUO_EXPORT_OK")


def verify(app):
    app = Path(app)
    info = plistlib.loads((app / "Info.plist").read_bytes())
    match = re.fullmatch(r"iphoneos(\d+)\.(\d+)(?:\.\d+)?", info.get("DTSDKName", ""))
    if not match or tuple(map(int, match.groups())) < (27, 1):
        raise ValueError("Needs the iOS 27.1 SDK or later, found " + repr(info.get("DTSDKName")))
    if info.get("UIApplicationSceneManifest") != scene_manifest():
        raise ValueError("Scene settings are missing from the built app")
    if info.get("UIRequiresFullScreen") is not True:
        raise ValueError("Landscape setting is missing from the built app")
    if SCENE.encode() not in (app / "Frameworks/UnityFramework.framework/UnityFramework").read_bytes():
        raise ValueError("Scene startup code is missing from the built app")
    print("IOS_DUO_APP_OK: " + info["DTSDKName"])


if __name__ == "__main__":
    actions = {"export": prepare, "verify": verify}
    if len(sys.argv) != 3 or sys.argv[1] not in actions:
        raise SystemExit(__doc__)
    actions[sys.argv[1]](sys.argv[2])
