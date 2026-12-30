#!/usr/bin/env python3
"""Install standalone launcher update after the existing skin runtime overlay."""
from pathlib import Path
import argparse
import hashlib

BASE = Path(__file__).resolve().parent
# Both the tested proof-branch launcher and the public stable copy use this blob.
NATIVE_SHA = "671774a65c020a9690d4f9afd5c91b744cb4d0fb"

def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def patch_save(source):
    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError("Unexpected SaveManager source at " + old[:100])
        source = source.replace(old, new, 1)
    if "IosProgressBackup." in source:
        raise ValueError("SaveManager already patched")
    replace("\tpublic void LoadNoSave()\n\t{",
        "\tpublic void LoadNoSave()\n\t{\n#if UNITY_IOS && !UNITY_EDITOR\n\t\tIosProgressBackup.ClearActiveProfile();\n#endif")
    replace("\t\tInit();\n\t\tfailReason = string.Empty;",
        "\t\tInit();\n#if UNITY_IOS && !UNITY_EDITOR\n\t\tif (!loaded) IosProgressBackup.ClearActiveProfile();\n#endif\n\t\tfailReason = string.Empty;")
    replace("\t\t// Recover a missing primary before considering an empty profile.",
        """#if UNITY_IOS && !UNITY_EDITOR
\t\t// Launcher restore is staged after the menu appears and applied on the next cold
\t\t// launch, after profile resolution but before any save is read.
\t\tif (!loaded)
\t\t{
\t\t\ttry { IosProgressBackup.PreparePendingRestore(GetControllersDir()); }
\t\t\tcatch (Exception e)
\t\t\t{
\t\t\t\tfailPath = GetCloudFolder();
\t\t\t\tfailReason = "Could not safely restore progress: " + e.Message;
\t\t\t\treturn false;
\t\t\t}
\t\t}
#endif
\t\t// Recover a missing primary before considering an empty profile.""")
    replace("\t\tloaded = true;\n\t\tusingNoSave = false;",
        """\t\tloaded = true;
\t\tusingNoSave = false;
#if UNITY_IOS && !UNITY_EDITOR
\t\tIosProgressBackup.MarkLoadedProfile(GetControllersDir(), recoveredBackupPaths.Contains(statsPath), recoveredBackupPaths.Contains(progressionPath));
#endif""")
    replace("\t\t\trecoveredBackupPaths.Remove(filePath);\n\t\t\treturn true;",
        """\t\t\trecoveredBackupPaths.Remove(filePath);
#if UNITY_IOS && !UNITY_EDITOR
\t\t\tif (loaded && !usingNoSave) IosProgressBackup.MarkLoadedProfile(GetControllersDir(), recoveredBackupPaths.Contains(GetStatsPath()), recoveredBackupPaths.Contains(GetProgressionPath()));
#endif
\t\t\treturn true;""")
    return source

def apply(scripts, assets):
    save = scripts / "SaveManager.cs"
    helper = scripts / "IosProgressBackup.cs"
    native = assets / "Plugins/iOS/IosSkinPicker.mm"
    if helper.exists():
        raise ValueError("Progress backup bridge already exists")
    old_save = save.read_bytes()
    old_native = native.read_bytes()
    if blob_sha(old_native) != NATIVE_SHA:
        raise ValueError("Unexpected native launcher source; apply the tested skin runtime overlay first")
    new_save = patch_save(old_save.decode("utf-8"))
    new_native = (BASE / "IosSkinPicker.mm").read_bytes()
    new_helper = (BASE / "IosProgressBackup.cs").read_bytes()
    try:
        save.write_text(new_save, encoding="utf-8")
        helper.write_bytes(new_helper)
        native.write_bytes(new_native)
    except Exception:
        save.write_bytes(old_save)
        native.write_bytes(old_native)
        if helper.exists():
            helper.unlink()
        raise
    print("IOS_LAUNCHER_FEATURES_PREP_OK")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scripts", type=Path)
    parser.add_argument("--assets", required=True, type=Path)
    args = parser.parse_args()
    apply(args.scripts, args.assets)

if __name__ == "__main__":
    main()
