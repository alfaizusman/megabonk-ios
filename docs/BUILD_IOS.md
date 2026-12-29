# Build Megabonk iOS using GitHub Actions

This is a **personal builder for a compatible, legally obtained copy of Megabonk**. It reconstructs the game for iOS from your own PC files. The public project does not distribute game archives, compiled game IPAs, or credentials. The current template is based on the pipeline that successfully ran on iPhone 15; the new artifact-only packaging and privacy gates were validated offline. A fresh end-to-end run of this exact template is still pending.

## 1. Create a private repository

Create a new repository in your own GitHub account, choose **Private**, and initialize it with a README. Do not fork this repository into a public fork to build the game. A private repository is required because both the logs and resulting IPA must remain private.

Open [build-ios.yml](../.github/workflows/build-ios.yml), choose Raw to copy its contents, and create **`.github/workflows/build-ios.yml`** in your new private repository. The workflow fetches the pinned public source/tools itself; copying the entire source repository is not necessary.

## 2. Prepare your own game files

This builder targets the compatible Windows Steam **Megabonk 1.0.69** input. Steam → Megabonk → Properties → Installed Files → Browse opens the game folder. The exact pinned game data is validated before an expensive build.

Create **one ZIP of the entire Megabonk folder**, without separating the data directory from the Windows root files:

```text
Megabonk.zip
└── Megabonk/
    ├── Megabonk_Data/
    ├── GameAssembly.dll
    ├── Megabonk.exe
    ├── UnityPlayer.dll
    ├── baselib.dll
    ├── UnityCrashHandler64.exe
    └── D3D12/             # if present
```

The ZIP may contain the outer `Megabonk` folder or its contents at the ZIP root. Keep the Windows binaries and `Megabonk_Data` together and from the same installation.

Keep this archive private. Do not commit the ZIP or any game files to the repository. Store your own uploaded archive in an authorized private file service accessible to your runner using short-lived, private direct-download credentials. The URL must return the ZIP bytes directly and remain valid for the entire run, including runner queue time. Do not use public game-download sites or share download credentials.

## 3. Set your repository secrets

Open the private repository's **Settings → Secrets and variables → Actions → New repository secret**.

| Secret | Value |
| --- | --- |
| `GAME_ZIP_URL` | Authorized private direct-download URL for the complete game-folder ZIP |
| `UNITY_EMAIL` | Your Unity account email |
| `UNITY_PASSWORD` | Your Unity account password |

Use your own authorized Unity account/license. Do not paste credentials in workflow files, screenshots, logs or issues. Build availability, Unity licensing and GitHub Actions minutes depend on your account.

## 4. Run the builder

1. Open **Actions → Build Megabonk iOS → Run workflow**.
2. Select `main` and choose `macos-latest` (default, device-proven ARM build), or `macos-26-intel` for the Intel runner.
3. Wait for the Linux full-input preflight, native Unity iOS export and Xcode compilation.

The host can be Intel or ARM, but the exported app always targets **ARM64 iOS**. GitHub runner queue times are separate from actual compilation time. A failed input preflight avoids wasting a Mac build.

## 5. Download your personal IPA

When the run completes successfully, open the run summary and download the **Megabonk-iOS-unsigned** artifact. Extract the artifact ZIP to obtain `Megabonk-RouteA-unsigned.ipa`. The artifact expires after three days. Use your preferred iOS signing/sideloading method; this pipeline does not supply a signing certificate.

Keep the repository private, do not publish or redistribute the IPA, and delete the artifact once it is no longer needed. The workflow uploads only the IPA to GitHub Actions, not to a third-party host.

## Optional skin mods

The IPA build now includes the device-tested startup launcher and skin loader. No mods are embedded in the IPA. For compatible Windows `soloSkin` mods, copy [skin-converter.yml](../.github/workflows/skin-converter.yml) into your personal repository and follow the [skin converter guide](../tools/ios-skin/README.md). Download the converted ZIP separately and import it from the startup launcher. Enter the direct skin ZIP URL in the converter workflow's `skin_zip_url` input (visible in run metadata); only your existing Unity credentials are needed as secrets, not the game ZIP.

## Troubleshooting

- **Input hash mismatch:** Check that all files in the single ZIP are from the exact same compatible game version.
- **Missing Windows root files:** ZIP the entire game folder, including the matching executables and IL2CPP assembly. The Data folder alone is not enough for reliable reconstruction.
- **Missing Unity credentials or license error:** Check your private repository secrets and Unity account.
- **Waiting for a runner:** Try the alternate Mac runner option. Do not cancel a healthy build merely to switch hosts.
- **Runtime issue:** Test the game on device. Report the build step, device/iOS version, reproduction and sanitized logs. Never attach private URLs, credentials, or proprietary game archives.

This workflow is a first playable preview, not a claim of full compatibility with every stage, controller, device or game version. The standalone on-device PC-file importer remains a separate experimental project.
