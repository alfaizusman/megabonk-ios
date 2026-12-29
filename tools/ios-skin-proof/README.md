# iOS skin compatibility proof (local tooling)

This is the first, isolated step toward a runtime skin loader. It is not the
game launcher and not a working iOS mod installation yet. No game assets,
mods, credentials, platform bundles, or exported Unity projects belong in
this directory or in repository history.

The PC CustomCharacterCreator format pairs a UnityFS file with a
`.custom.json` manifest. A `soloSkin` manifest points to an existing
character ID, prefab, icon and materials. Full custom characters (weapons,
passives, etc.) are intentionally deferred.

## 1. Inspect a local ZIP

Use Python 3.11 or 3.12 and install `UnityPy==1.25.4` in a virtual environment.

```sh
python -m pip install -r requirements.txt
python inspect_skin.py /path/to/skin.zip
python -m unittest -v test_skin_proof.py
```

The inspector reads only structure and metadata. It resolves manifest
references against bundle contents and records target platform, meshes,
textures, animation and rig counts. Windows bundles require a platform
rebuild; merely changing the platform number is not a conversion.

## 2. Rebuild a skin bundle (experimental)

Requires a local AssetRipper 2.0.0 executable and Unity 2023.2.22f1 with
iOS Build Support and a valid Unity license. A compatible Unity 2023.2 patch
release may also work, but has not been validated by this experiment.
Run on a supported Unity host, keeping all inputs and outputs local.

```sh
python convert_skin.py /path/to/skin.zip \
  --assetripper /path/to/AssetRipper.GUI.Free \
  --unity /path/to/Unity \
  --work /path/to/new-private-working-directory
```

For a ZIP containing multiple skin variants, add `--manifest exact/path.custom.json`.
This reads a single selected package member, recovers its editable Unity
workspace, maps original asset addresses, asks Unity to build an iOS
AssetBundle, and verifies target platform and original reference, mesh,
renderer and animation counts before writing a separate converted ZIP.
It keeps the original manifest intact.

The editor proof uses a standalone bounded iOS toon shader (SkinPreviewV2), preserving existing texture, tint and UV transform. The earlier Standard fallback was verified to render an overexposed model on iPhone even though textures were intact. This is intentionally a visual fallback, **not** an exact reconstruction of the original shader. Device testing of the new shader remains pending. Complex rendering, custom components, material parameters,
jiggle/physics bones, animation behavior and game-specific integration need
independent validation. No Windows plugins are executed or installed.

## What has been verified

- Three soloSkin manifests from externally supplied, local packages resolved
  every declared prefab, icon and material reference; all targeted Windows x64.
- One real rigged skin was recovered with two meshes, five animation clips,
  four materials, three textures and its original prefab/animator.
- The recovered prefab, controller and material references had no missing
  non-builtin GUIDs. The conversion plan resolved all six declared asset paths.
- Twelve synthetic unit tests pass. The C# editor method is source-reviewed
  only; actual iOS bundle compilation and runtime loading are still pending.
- Full custom character packages are identified and deliberately deferred.

The eventual in-game importer will load converted skin packages from app
storage at runtime; no skin assets will be merged into the base IPA.
This branch changes neither existing iOS build logic nor gameplay.

The export helper adapts the repository's existing local AssetRipper
automation. The package format is documented by the
[CustomCharacterCreator project](https://github.com/PeterMoras/MEGABONK_CustomCharacterLoader).
Use only mods for which you have permission to convert or test privately.
