# Megabonk iOS proof-build audit

Date: 2026-12-28
Status: prepared locally, nothing pushed, nothing run

## What I checked in the local OpenBonk clone

- Unity version is exactly **2023.2.22f1** (`unity/OpenBonk/ProjectSettings/ProjectVersion.txt`).
- `unity/OpenBonk/ProjectSettings/` contains only `ProjectVersion.txt`.
  There is no `EditorBuildSettings.asset`, no `ProjectSettings.asset`, and
  **no `.unity` scene anywhere in the repo**.
- The Unity project is scripts and shaders only: 2,035 C# files
  (1,328 under `Assets/Scripts`, 1,718 files in `Assembly-CSharp`),
  plus `Assets/Editor` checks, `Assets/Shader`, and Android plugins.
- The real game project is **generated** from the user's own Steam
  `Megabonk_Data` by the tools in `tools/` (AssetRipper export,
  `assemble-unity-workspace.py`, `prepare-unity-workspace.py`,
  `build-steam-research-launcher.py`). The Android build needs a
  compatible Steam install, AssetRipper 2.0.0, Unity with Android
  support, and about 35 GB of disk for a dual-platform build
  (`docs/BUILD_QUICKSTART.md`).
- Android coupling in the scripts is large: 323 script files mention
  `UNITY_ANDROID` / Android Java APIs, 273 files use
  `AndroidJavaObject` / `AndroidJavaClass` / `AndroidJNI`, and there are
  422 `UNITY_ANDROID` references in total. The Java launcher lives in
  `Assets/AndroidSplitLauncher` and `Assets/AndroidModPicker`.
- Native pieces are Android-only: `libmegabonk_lua.so` (Lua bridge,
  source in `native/lua/`), ControllerVibration / ModPicker /
  OpenBonkArt `.androidlib` plugins, and the Steamworks.NET DLL whose
  plugin importer is enabled for Android only.

## What this means for the proof build

The original plan ("compile the OpenBonk project for iOS and boot to a
menu") cannot work as-is, because there is no buildable Unity project
in the repo until the Steam-data workspace assembly has run. Pointing
GameCI at `unity/OpenBonk` would fail before any iOS question is even
tested, and it would tell us nothing useful.

So the proof is split into two honest stages:

### Stage 0 — pipeline proof (prepared now, in this folder)

A tiny standalone Unity project (`ios-proof/`) with no game data:

- `Assets/ProofBootstrap.cs` draws a simple screen at runtime:
  "Megabonk iOS proof", credit to Martin / OpenBonk, device model,
  iOS version, screen size, and a touch counter so Alfaiz can confirm
  touch input works on the iPhone.
- `Assets/Editor/IosProofBuild.cs` creates the scene, sets iOS player
  settings (bundle id `com.alfaizusman.megabonkios.proof`, landscape,
  IL2CPP, ARM64, minimum iOS 13), reads GameCI's `-customBuildPath`
  argument, builds the Xcode project, and exits non-zero on failure.
- `workflows/ios-proof.yml` (draft, not pushed): Ubuntu job runs
  GameCI `unity-builder@v4` with Unity 2023.2.22f1 and
  `targetPlatform: iOS`, uploads the Xcode project; macOS job builds it
  unsigned with `xcodebuild` (`CODE_SIGNING_ALLOWED=NO`), packages
  `Payload/*.app` into `MegabonkIOSProof-unsigned.ipa`, verifies the
  IPA contents, and uploads it as an artifact.
- `workflows/unity-activation.yml` (draft, not pushed): one-time
  GameCI activation-file request for the free Personal license.

Stage 0 proves: Unity Personal license activation on GitHub runners,
Unity 2023.2.22f1 iOS export, current macOS runner Xcode compatibility
with that old Unity, unsigned IPA packaging, and sideload + boot +
touch on Alfaiz's iPhone 15. It contains no game data, so running it
from the public repo is safe; artifacts would be public but harmless.

Stage 0 does **not** prove anything about Megabonk itself, the
OpenBonk scripts compiling for iOS, or game data conversion.

### Stage 1 — script compile proof (next, after Stage 0)

Compile the OpenBonk C# scripts against the iOS target to get the real
list of Android-only compile errors, then guard/stub them
(`#if UNITY_ANDROID`, iOS stubs for Lua/Steamworks/vibration/mod
picker). This needs the generated workspace or a script-only harness,
so it is designed after Stage 0 passes, not guessed now.

### Stage 2 — data pipeline (later)

ASTC texture conversion, Metal shaders, iOS import flow replacing the
Java launcher, pinned Steam version. Needs Alfaiz's own Megabonk Steam
files and exact version. Game data must never go into the public repo
or a public workflow run.

## Blockers only Alfaiz can clear

1. A Unity account (free Personal license). The activation workflow
   produces a `.alf` file; Alfaiz uploads it at
   license.unity3d.com/manual, downloads the `.ulf`, and adds three
   repository secrets himself: `UNITY_LICENSE` (the `.ulf` contents),
   `UNITY_EMAIL`, `UNITY_PASSWORD`. Secrets must never be pasted in
   chat.
2. Approval to push `ios-proof/` and the two workflow files to the
   public `alfaizusman/megabonk-ios` repo (or a private build copy if
   he prefers), and approval for the first manual workflow runs.
3. Sideloading the unsigned proof IPA on his iPhone 15 and confirming
   the screen + touch counter.

## Risks to state plainly

- Unity 2023.2.22f1 is old; the current macOS runner Xcode may reject
  or warn on its generated project. Stage 0 is exactly how we find out
  cheaply, before any game work depends on it.
- GameCI Personal license activation is a known fiddly step; the
  `.alf` must come from the GitHub runner, not a local machine.
- Nothing here is proven until a run passes and the IPA boots on the
  phone. The workflow YAML and C# are logic-checked locally only.
