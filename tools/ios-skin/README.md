# iOS skin converter and runtime loader

The skin tools are separate from the game's IPA. A compatible Windows
CustomCharacterCreator skin can be reconstructed and rebuilt as an iOS
Unity AssetBundle, then loaded by the native iOS launcher. The game does
not need to be recompiled for each skin.

## Supported input

- ZIP containing one or more `.custom.json` **soloSkin** manifests and
  their paired UnityFS bundles (extensionless bundle files).
- Existing character skins; retain the original target character.
- Full custom-character manifests can be scanned for independent rigged visual models and declared skin variants. The converter extracts only visual assets and retargets these models to the selected vanilla character.
- Compatible manifests can appear in any folder of the ZIP. Unrelated binaries and unsupported manifests are skipped. Unrelated duplicate asset addresses are ignored; ambiguous visual references are rejected. The isolated skin removes authored colliders and the known optional JigglePhysics rig builder so it uses the existing game's collision and animation behavior. Arbitrary script-dependent rigs, external packages, unsupported components or unresolved references cannot be converted. Variant material remapping uses only unambiguous declared slots; unused materials and unrelated authored appearance are preserved. Full custom characters, weapons, passives, Lua, Windows DLLs and embedded audio/video are not imported into the game.

Only use your own authorized mod files. Keep them and converted outputs
in your personal repository; do not redistribute third-party mods without
their creators' permission. No skin assets or game files are supplied by
this repository.

## Convert with GitHub Actions

Copy [skin-converter.yml](../../.github/workflows/skin-converter.yml) into
`.github/workflows/skin-converter.yml` in your personal repository.
The workflow fetches pinned source automatically.

Configure these Actions secrets:

| Secret | Value |
| --- | --- |
| `UNITY_EMAIL` | Your Unity account email |
| `UNITY_PASSWORD` | Your Unity account password |

Open **Actions → Convert Skin for iOS → Run workflow**. Enter a direct HTTPS
skin ZIP URL in **skin_zip_url**. Workflow inputs are visible in the run
metadata; do not enter credentials or private signed links here. Ubuntu 24.04
is the default. Leave **manifest** blank to convert every compatible soloSkin
variant in the ZIP (up to eight), or specify its exact `.custom.json`
archive path to select a manifest. Choose **model_target** for visual-only extraction from full custom characters (default Sir Oofie); existing standalone skins retain their original target. No game ZIP or Xcode is required.

Download the **Converted-iOS-skins** artifact. Extract the outer Actions
archive and keep the individual `*-iOS.zip` packages intact. In a
compatible Megabonk iOS build, open **Mods → Import ZIP from Files** on the
startup launcher, select a converted ZIP, then Play. Select the original
character named by the mod. To disable it, choose **Use original skin** in
Mods on the next launch. The launcher does not remain over gameplay.

## Local converter

Python 3.11/3.12, AssetRipper 2.0.0, and Unity 2023.2.22f1 with iOS Build
Support and a valid license are required.

```sh
python -m pip install -r requirements.txt
python inspect_skin.py /path/to/skin.zip
python -m unittest -v test_skin_proof.py test_convert_batch.py test_visual_extract.py
python convert_batch.py /path/to/skin.zip --model-target SirOofie --plan-only
python convert_batch.py /path/to/skin.zip \
  --assetripper /path/to/AssetRipper.GUI.Free \
  --unity /path/to/Unity \
  --work /path/to/new-private-working-directory
```

The converter rebuilds for iOS rather than relabeling Windows files, keeps the original standalone skin metadata (or creates visual-only metadata for an extracted model), and checks the resulting bundle target, references,
mesh and animation counts. It uses a bounded toon shader that preserves
the textures and avoids the overexposed Standard fallback observed on
iPhone. The shader is a practical visual fallback, not an exact
reconstruction of every original shader.

Multiple independent skin packs have been converted with the Linux workflow,
and two packs have been imported and played successfully on iPhone, including
the character selection preview and active Forest gameplay. A standalone
model extracted from a full custom-character mod has also passed the regular
converter after being repackaged as a visual-only `soloSkin`. Automatic model-only extraction has now passed local inspection and game-independent project preparation on five full-character packs; the generic path still needs an end-to-end iOS runner and device test. It does not implement custom character mechanics. Broader pack compatibility, custom physics, hats and animation fidelity remain experimental.
A fresh end-to-end run of the combined single-ZIP public IPA builder remains
pending.

See [runtime integration](runtime/README.md) for source details. Built on
the repository's existing AssetRipper tools and the
[CustomCharacterCreator format](https://github.com/PeterMoras/MEGABONK_CustomCharacterLoader).

For mixed archives, the conversion report lists matched variants, successful output files, and skipped or rejected entries. Up to eight compatible variants are converted per run. The iPhone importer still limits each converted skin to 64 MiB. A ZIP without a supported manifest and independent visual rig is not a supported skin package.
