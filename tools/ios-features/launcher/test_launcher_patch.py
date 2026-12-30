#!/usr/bin/env python3
"""Source-level preflight; run with original SaveManager.cs and tested native launcher."""
from pathlib import Path
import sys
import unittest
from apply_launcher_patch import patch_save, blob_sha, NATIVE_SHA

BASE = Path(__file__).parent
SAVE = Path(sys.argv.pop(1)).read_text()
NATIVE = Path(sys.argv.pop(1)).read_bytes()
H = (BASE / "IosProgressBackup.cs").read_text()
N = (BASE / "IosSkinPicker.mm").read_text()

class Checks(unittest.TestCase):
    def test_pinned_native(self):
        self.assertEqual(blob_sha(NATIVE), NATIVE_SHA)
    def test_restore_order_and_scope(self):
        s = patch_save(SAVE)
        self.assertLess(s.index("steamIdSave = steamId;"), s.index("PreparePendingRestore(GetControllersDir())"))
        self.assertLess(s.index("PreparePendingRestore(GetControllersDir())"), s.index("string configReadPath = GetReadPath"))
        self.assertEqual(s.count("IosProgressBackup.MarkLoadedProfile("), 2)
        self.assertEqual(s.count("IosProgressBackup.ClearActiveProfile()"), 2)
        self.assertIn("#if UNITY_IOS && !UNITY_EDITOR", s)
    def test_reject_repeat_and_missing_anchors(self):
        with self.assertRaises(ValueError):
            patch_save(patch_save(SAVE))
        for old in ("\t\tInit();\n\t\tfailReason = string.Empty;", "\t\t// Recover a missing primary before considering an empty profile.", "\t\t\trecoveredBackupPaths.Remove(filePath);\n\t\t\treturn true;"):
            with self.assertRaises(ValueError):
                patch_save(SAVE.replace(old, "/* changed */"))
    def test_native_runtime_contract(self):
        for required in ("MegabonkShowSkinPicker", "MegabonkSkinSelectionGeneration", "Use original skin", "Import ZIP from Files", "safeAreaLayoutGuide", "self.played = YES", "self.overlay removeFromSuperview"):
            self.assertIn(required, N)
        for field in ("MegabonkIOS", "pending-progress-restore.json", "active-profile.json", "restore-status.txt", "megabonk-ios-progress-v1", "progression.json", "stats.json", "transaction"):
            self.assertIn(field, N)
            self.assertIn(field, H)
        for excluded in ("controller_config.json", "config.json", "leaderboard-settings.json", "openbonk-mod-progress.json"):
            self.assertNotIn(excluded, H)
    def test_log_export_without_objc_exceptions(self):
        for unsupported in ("@try", "@catch", "@throw", "seekToEndOfFile", "seekToFileOffset:", "readDataOfLength:", "closeFile"):
            self.assertNotIn(unsupported, N)
        for supported in ("seekToEndReturningOffset:", "seekToOffset:", "readDataUpToLength:", "closeAndReturnError:", "512U * 1024U"):
            self.assertIn(supported, N)
        self.assertIn("-fno-objc-exceptions", (BASE.parent / "check_native.sh").read_text())
    def test_pre_write_snapshot_and_decode(self):
        self.assertLess(H.index("originals = ReadSnapshot(snapshot, profile)"), H.index("AtomicWrite(Path.Combine(folder, name + \".bak\")"))
        self.assertIn("RestoreSnapshot(originals, folder)", H)
        self.assertIn("SimpleEncryptor.Decrypt", H)
        self.assertIn("JsonConvert.DeserializeObject<ProgressionSaveFile>", H)
        self.assertIn("JsonConvert.DeserializeObject<StatsSaveFile>", H)
        self.assertIn("File.Move(Pending, applied)", H)
        self.assertIn("IOS_LAUNCHER_BACKUP_TEST_PASSED", H)

if __name__ == "__main__":
    unittest.main()
