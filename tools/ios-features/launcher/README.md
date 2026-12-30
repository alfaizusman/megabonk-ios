# iOS launcher update

Apply **after** the tested skin runtime overlay has copied its native picker:

    python3 tools/ios-features/launcher/apply_launcher_patch.py /path/to/Assembly-CSharp --assets /path/to/Assets

The patch verifies the original native launcher Git blob and five SaveManager
anchors before writing. The existing exported native skin functions are unchanged.
Compile the replacement native file with the iPhone SDK, as with the original
picker. The backup helper's implementation compiles in the Unity Editor too.

Run the source-level preflight with the pinned SaveManager and original launcher:

    python3 tools/ios-features/launcher/test_launcher_patch.py /path/to/SaveManager.cs /path/to/original/IosSkinPicker.mm

After Unity import, run the actual synthetic backup transaction check:

    Unity -batchmode -nographics -projectPath /path/to/project -executeMethod IosProgressBackup.RunEditorCheck -logFile launcher-check.log

Expect `IOS_LAUNCHER_BACKUP_TEST_PASSED`. It creates a synthetic encrypted save
pair in a unique temp directory and tests profile resolution, invalid backup
rejection, successful restore and interrupted-transaction recovery. No real
game save files are read or changed by the test.

## Launcher design

A dark native gradient launcher retains Play / Mods, the original ZIP importer
and skin selection. The Settings panel adds leaderboard opt-in, progress export /
restore, and diagnostic log export. The cover respects safe-area margins,
scrolls on compact screens, and disappears on Play like the verified launcher.

## Progress backup

Export contains only the active profile's progression.json and stats.json,
encoded into a JSON backup. Config, touch profiles, user identities, Mods and
mod-only progress are excluded. SaveManager reads from the primary or recovered
backup as identified by its loaded profile marker. It neither changes current
game data on export nor copies unrelated files. Exports require Files selection.

Restore selects a previously exported JSON from Files, validates its envelope and
stages a transaction. Since AlwaysManager loads saves before the menu/launcher
appears, it **does not** replace any live save at that point. Restart the app
completely to apply the restore. The launcher disables Play while restoration
is pending; cancel in Settings if needed.

On next load, SaveManager resolves the real profile, then the helper validates
both encrypted saves using the game's exact decoder and data types. Before
replacing the primary pair and recovery copies it atomically saves a complete
pre-restore snapshot under Documents/MegabonkIOS/RestoreHistory. An interrupted
transaction reuses that original snapshot and retries the same pair. A failed
live replacement rolls back the snapshot. A readable old pair is also retained
as an importable before-<transaction>-progress-backup.json in that directory.
An invalid staged file is rejected without opening it as a game save.

## Diagnostics and opt-in

Diagnostics export uses only the existing boot.log (bounded tail), allowlisted
diagnostic categories, exception type names and method names. Arbitrary message
bodies, file paths, URLs, account details and raw logs are omitted. Review the
result before sharing.

Leaderboard preferences are stored atomically in
Documents/MegabonkIOS/leaderboard-settings.json as enabled (bool), playerName
(string). Default is disabled. The name is 1–24 ASCII letters/digits, spaces,
underscore, hyphen and dot; no manual score entry. This launcher does not
contact any remote service.

Device layout, native SDK and Unity checks still need execution in the build
environment; source preflight alone cannot prove runtime rendering.
