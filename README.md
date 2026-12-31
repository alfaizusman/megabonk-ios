<div align="center">

<img src="docs/megabonk-ios-banner.svg" alt="Megabonk iOS — first playable build" width="100%">

[![Status](https://img.shields.io/badge/Status-Device%20Tested-238636?style=flat-square)](#project-status)
![iOS](https://img.shields.io/badge/iOS-ARM64-1677C7?style=flat-square&logo=apple&logoColor=white)
![Unity](https://img.shields.io/badge/Unity-2023.2-32383E?style=flat-square&logo=unity&logoColor=white)
![Rendering](https://img.shields.io/badge/Rendering-Metal-536471?style=flat-square)

**An unofficial native iOS port of Megabonk, built on [OpenBonk](https://github.com/martin2844/OpenBonk).**

[Build guide](docs/BUILD_IOS.md) · [Status](#project-status) · [Screenshots](#screenshots) · [Features](#features) · [Controls](docs/CONTROLS_IOS.md) · [Mods](tools/ios-features/mod-expansion/README.md) · [Mod Hub](#community-mod-hub) · [Architecture](#architecture) · [Roadmap](#roadmap) · [Credits](#credits)

</div>

---

## Overview

Megabonk iOS is a community project adapting the Unity-based PC game to Apple's mobile platform. Rather than running the original Windows executable through a compatibility layer, the project reconstructs a Unity workspace from a compatible PC copy and builds an iOS application targeting ARM64 with Metal rendering.

The work builds on OpenBonk's original reconstruction tooling and Android groundwork, extending the approach to iOS-specific rendering, input, settings, game initialization and the native build process.

The aim is to retain the original game's gameplay and visual identity while making it comfortable to play on a touchscreen. Development focuses on native iOS behavior, controller support and reliable gameplay; generic tools and reusable porting lessons are documented separately in [UnityForge](https://github.com/alfaizusman/UnityForge).

**Getting started:** follow the [iOS build guide](docs/BUILD_IOS.md) for the required PC files, Unity credentials, workflow setup and build output.

## Project status

> **Device-tested iOS build — December 31, 2026**  
> Megabonk **1.0.69** now supports native touch controls, controllers, haptic feedback, launcher-based mod management, save backups and an optional community leaderboard. The first playable milestone was reached on December 29.

The current build progresses from startup through the main menu and character selection into a generated world, including combat, enemies, the HUD and on-screen controls. Two on-device Forest starts completed without logged errors.

The planned feature scope is complete and the current build has been tested on iPhone. Not every level, character, boss or iOS device has been verified.

## Screenshots

Captured on iPhone, with device frames added for presentation.

### Gameplay

| Native gameplay | Custom character — Miku |
| :---: | :---: |
| <img src="docs/screenshots/native-gameplay.jpg" alt="Sir Oofie in combat in the Forest with native iOS touch controls" width="480"> | <img src="docs/screenshots/miku-gameplay.jpg" alt="Miku custom character in the Forest on iPhone" width="480"> |

### Launcher

| Home | Skins |
| :---: | :---: |
| <img src="docs/screenshots/launcher.jpg" alt="Megabonk iOS launcher with Play, Mods and Settings" width="480"> | <img src="docs/screenshots/skins.jpg" alt="Skin manager with imported mods, notes, filters and toggles" width="480"> |
| **Gameplay mods** | **Settings** |
| <img src="docs/screenshots/gameplay-mods.jpg" alt="Gameplay mod manager with individually selectable content packages" width="480"> | <img src="docs/screenshots/settings.jpg" alt="Launcher settings with opt-in scores and progress backup and restore" width="480"> |

<sub>In-game and launcher artwork belongs to its respective rights holders. Launcher background art references are credited in the screenshots.</sub>

## Features

| Feature | Status |
| :--- | :--- |
| Main menu and localization | ✅ Working |
| Character selection | ✅ Working |
| Custom touch controls with adjustable size and opacity | ✅ Working |
| Procedural Forest terrain | ✅ Verified on iPhone |
| Enemies, combat, health and HUD | ✅ Observed in gameplay |
| Resolution and video settings | ✅ Available |
| Audio and effects settings | ✅ Available |
| Touch layout editor, icon labels and profile controls | ✅ Observed in gameplay |
| Haptic feedback | ✅ Verified on iPhone |
| iPhone Duo: both displays, folding during a run and separate touch layouts | 🔬 Optional build; runs on iPhone Duo, detailed checklist pending |
| Controller support with fixed mapping; touch controls fade/hide automatically when a controller is connected | ✅ Working |
| Native startup launcher and Files ZIP importer | ✅ Device-tested |
| Optional custom character skins | ✅ Multiple skin packs verified in gameplay |
| Windows-to-iOS mod converter | ✅ Skin and experimental content conversions verified |
| Save backup / restore and sanitized logs | ✅ Verified on iPhone |
| Community leaderboard | ✅ Verified on iPhone; opt-in |
| Multi-mod library, individual toggles and deletion | ✅ Device-tested (redesigned launcher and mod library) |
| Experimental custom characters, weapons and bounded Lua | ✅ Selected packages verified on iPhone |
| Custom projectile visuals and jump animation | ✅ God of Death and Miku verified on iPhone |
| Compatible-parts conversion and native weapon fallback | ✅ Huss and Guts verified on iPhone |
| Additional maps and boss encounters | 🔬 Testing pending |
| Extended sessions and device coverage | 🔬 Testing pending |

### Mobile input

The iOS adaptation enables touch-based menu navigation and brings the existing mobile control layout to iPhone. Gameplay displays movement and camera sticks, action buttons and a customizable layout. The control editor supports size, position, opacity, icon/text labels and profiles in tested development builds.

Haptic feedback has been verified on an iPhone. Controller support uses a fixed mapping, and touch controls fade/hide automatically when a controller is connected. See the [iOS controls guide](docs/CONTROLS_IOS.md) for the input layout and test checklist.

### Mod support

The native startup launcher includes **Play**, **Mods** and **Settings**. Import converted ZIPs via Files, search the installed library, enable or disable individual packages, or delete imported copies. Up to three skins (one per character) and four gameplay packages can be enabled. **Play without mods** stages a clean session on the next restart without deleting selections. Skins remain separate from the game. Gameplay packages apply after a full restart and are not eligible for community leaderboard scores.

The redesigned launcher has a borderless, safe-area-aware layout with cached artwork and compact mod rows. Tap a mod to edit its display name or short note, inspect its original ZIP, or export a copy. Search by display name or note, filter enabled/disabled packages, and sort by name, newest or size. Labels and notes are stored separately from the original ZIPs. Launcher Settings includes reduced animations, haptic feedback and mod storage usage. These launcher changes do not alter the mod runtime or game saves.

The [Convert Mod for iOS workflow](.github/workflows/skin-converter.yml) runs on Linux and defaults to experimental full-content conversion with **Keep compatible parts** enabled. It recovers supported character data, movement animations and weapon visuals, using clearly labeled native weapon fallbacks when the Windows attack cannot be reproduced. Enable **Skin only** for visual replacements, or **Override skin target** to retarget a skin to an unlocked vanilla character. Compatible Windows CustomCharacterCreator packages, selected iOS-ready OpenBonk content formats and bounded Lua hooks work with the current device-tested runtime; compatible converted ZIPs require no new IPA.

**Quick start:**

1. Copy the converter workflow to your personal private repository and add your Unity credentials.
2. Run **Convert Mod for iOS** on `main` using the authorized original PC mod ZIP URL in `skin_zip_url`.
3. Leave **Keep compatible parts** checked and **Skin only** unchecked for independent characters when possible. Download the `Converted-iOS-mods` artifact.
4. Import `*-Content-iOS.zip` under **Gameplay** and visual-only ZIPs under **Skins**. Check the conversion report for other compatible API/Lua packages.
5. Enable your selection; restart when adding or changing gameplay mods.

**Verified examples:** God of Death's scythe, Miku-Miku Beam's blue projectiles, Cownoichi, Sonic, Shiori Novella, Vergil, Huss's basketball and Guts's corrected native projectile fallback work on a physical iPhone. Goth Witch Noelle and Yuzu work as visual replacements. See the [mod test matrix](tools/ios-features/mod-expansion/README.md#tested-mod-examples) for precise outcomes. Reconvert older ZIPs to get the latest compatibility fixes.

Full content conversion is experimental, and not every Windows mod is compatible. Native PC DLLs, arbitrary Windows scripting, custom maps and custom bosses are unsupported. Compatible weapon behavior uses native host effects; it is not an exact reproduction of every PC mod script. The conversion report describes adaptations and visual-only fallbacks.

See the [mod compatibility and conversion guide](tools/ios-features/mod-expansion/README.md) and the [feature guide](tools/ios-features/README.md).

### Community Mod Hub

Browse compatible converted mods and submit new conversions for owner review. The optional **Supported Mods app** is a standalone WebForge website wrapper, not the Megabonk game IPA.

- [Open the Mod Hub website](https://megabonk-mod-hub.zaimaycry.workers.dev)
- Download the Supported Mods app (IPA): [DropDrive](https://dropdrive.rip/d/tYVKyXAi) · [Buzzheavier](https://buzzheavier.com/sc9xgai1nb2g)

Original mod creators retain their rights; converted downloads are listed only where redistribution permission has been confirmed. A compatible, independently built Megabonk iOS installation is required to import the mods.

### Save management and community leaderboard

Launcher Settings includes progress backup and restore, sanitized diagnostic export and optional automatic score submission. The community leaderboard separates normal and cosmetic-modified runs; gameplay-modified runs cannot submit competitive scores. It is opt-in and does not offer cheat-proof guarantees. A builder may leave the leaderboard URL blank or deploy a dedicated Cloudflare Worker/D1 service using their own account.

### Graphics and settings

The mobile build includes resolution choices, a lower-performance rendering option and separate settings for audio and visual effects. The rendering path uses Metal on iOS.

The project prioritizes correct game behavior before fine-tuning performance. An observed development session on the iPhone 15 showed approximately 60 FPS at the displayed gameplay scene; this is not a sustained performance benchmark. Frame rate, heat, battery life and peak memory consumption can vary substantially with device, resolution and scene complexity; performance may vary, and newer devices will provide the best experience.

## Compatibility

| Component | Current target / validation |
| :--- | :--- |
| Game version | Megabonk 1.0.69 |
| Input source | Compatible Windows Steam game files |
| Engine | Unity 2023.2.22f1 |
| Application architecture | ARM64 |
| Graphics API | Metal |
| Build tools | Unity iOS export and Xcode |
| Devices tested | iPhone 15 and iPhone 13 |
| Other devices and OS versions | Not yet verified |

The minimum supported version is iOS 15 or newer, but the minimum deployment setting alone does not establish that the game will run correctly on every device meeting that requirement.

## Architecture

```text
      Compatible PC game files
                  │
                  ▼
        Full IL2CPP input audit
                  │
                  ▼
      Unity workspace reconstruction
                  │
                  ▼
      Asset reference & localization repair
                  │
                  ▼
         iOS platform adaptation
                  │
                  ▼
       Linux preflight & gameplay checks
                  │
                  ▼
        Unity iOS export + Xcode
                  │
                  ▼
          ARM64 iOS application
```

### 1. Input verification

The reconstruction depends on the complete, matching PC input rather than the asset data directory alone. File inventories and hashes are checked before the more expensive build stages. The game's IL2CPP assembly is essential for recovering serialized script and component references correctly.

### 2. Workspace reconstruction

OpenBonk's extraction and assembly tools form the foundation of the recovered Unity project. The iOS pipeline restores missing serialized references, rebuilds localization data and prepares the workspace for the target platform.

### 3. iOS adaptation

Platform-specific initialization, touch input, graphics settings and menu behavior are adapted for Apple's mobile environment. Native Windows-only integrations are handled separately where they would otherwise block an iOS build.

### 4. Gameplay validation

Development smoke tests have opened the reconstructed game in Unity Play Mode on Linux, checking startup, settings, map generation, portal creation, the player and enemy spawning. Two Forest runs passed. These are recorded development checks, distinct from the source-only proof workflows currently available in this repository.

### 5. Native compilation

Unity exports an Xcode project, which is compiled for ARM64 iOS. The macOS build host can be Apple Silicon or Intel; the target application architecture remains ARM64. Actual device testing is still essential because an editor smoke test cannot validate iPhone touch behavior, Metal rendering or memory pressure.

## Development milestones

| Milestone | Result |
| :--- | :--- |
| Complete IL2CPP input recovery | Restored missing manager and menu references |
| Localization rebuild | Recovered locale assets and string tables |
| Native iOS build | Produced a working ARM64 application |
| Mobile input and presentation | Enabled touch menus and improved visual presentation |
| Settings recovery | Restored mobile resolution, audio and effects options |
| Map initialization | Adapted the gameplay startup path for iOS |
| Terrain reference repair | Recovered eight original procedural terrain prefab bindings |
| Linux validation | Two Forest smoke runs completed without errors |
| iPhone validation | Two successful Forest launches and active combat |
| Touch layout customization | Icon labels and editor options observed |
| Haptic feedback | Verified on iPhone |
| Controller integration | Fixed mapping; touch controls fade/hide automatically when a controller is connected |
| Native startup launcher | Play, Mods, Files picker and original-skin restore |
| Skin conversion | Linux platform rebuild and independent skin ZIP output |
| Skin runtime loader | Multiple skin packs verified in iPhone gameplay |
| Model-only adaptation | A custom-character model converted as a visual-only skin |
| Expanded mod support | Independent characters, bounded Lua and native-host weapons |
| Compatible-parts conversion | Recovery of supported model, weapon and animation data; 52 regression tests passed |
| Mod animation and projectile visuals | God of Death and Miku verified on iPhone |
| Launcher and persistence | Mod manager, save backup, diagnostics and opt-in leaderboard |

The development process deliberately separates build failures from runtime problems. Reproducing an issue, examining logs and validating targeted changes are preferred over speculative fixes.

## Repository structure

```text
megabonk-ios/
├── .github/       # IPA builder, mod converter and source checks
├── unity/         # Unity source and overlay components
├── tools/         # Export, reconstruction and validation tooling
├── native/        # Native and platform-specific components
├── ios-proof/     # iOS proof-of-concept work
├── docs/          # iOS build and controls documentation
└── third_party/   # Third-party components
```

The main branch focuses on the iOS adaptation and its reconstruction dependencies. The inherited Android release workflow, Android installation documentation, research inventories, mod examples and update files are preserved on the [OpenBonk inherited archive branch](https://github.com/alfaizusman/megabonk-ios/tree/archive/openbonk-inherited), not removed from project history. For generic Unity porting diagnostics and reusable templates, see [UnityForge](https://github.com/alfaizusman/UnityForge). The existing iOS workflow still uses its pinned reconstruction source.

## Build requirements and availability

Development requires:

- A compatible, legally obtained Steam copy of Megabonk.
- Matching game data and Windows IL2CPP files from the same game version.
- Unity with iOS build support, Xcode and a suitable development environment.
- An iOS device for runtime validation.

**Build your own IPA using GitHub Actions:** [Personal build guide](docs/BUILD_IOS.md).

| Workflow on `main` | Purpose |
| :--- | :--- |
| [Build Megabonk iOS](.github/workflows/build-ios.yml) | One complete game ZIP; build IPA, deploy optional leaderboard, or run source-only tests |
| [Convert Mod for iOS](.github/workflows/skin-converter.yml) | Experimental compatible-parts and skin-only conversion; no game ZIP needed |

Copy the workflows into a private personal build repository. The original iOS proof workflows remain development diagnostics only.

The workflow uses the device-tested reconstruction pipeline, with an ARM macOS runner as default and Intel as an alternative. Supply one ZIP of the complete compatible Steam game folder and your Unity credentials as described in the guide. The workflow is configured for personal build output through GitHub Actions artifacts. See the guide for the repository setup and required secrets. The updated single-ZIP template preserves the device-tested feature source and has passed local input fixtures and [GitHub Linux regression checks](https://github.com/alfaizusman/megabonk-ios/actions/runs/52913319472); a fresh end-to-end IPA build with this exact template remains to be verified.

**No original game files or downloadable game IPA are provided by this repository.** The standalone on-device data importer is still experimental. The current build method reconstructs and compiles the game for iOS using the owner's supplied files.

## Testing and known limitations

| Validation | Result |
| :--- | :--- |
| Linux input and asset reference checks | Passed |
| Linux Forest gameplay smoke test | Passed twice |
| Device startup and menu navigation | Passed |
| Device Forest generation and portal completion | Passed twice |
| Device combat and HUD | Observed |
| Custom skin conversion and import | Passed on multiple skin packs |
| Custom skin in character selection and gameplay | Verified on iPhone across two packs |
| Model-only adaptation of a custom-character mod | Converter passed |
| Full character weapon visuals | God of Death, Miku and Huss verified on iPhone |
| Compatible-parts and native visual fallback | Huss and Guts verified on iPhone; 52 converter regression tests passed |
| Jump animation | Verified on iPhone |
| Save backup, logs and optional leaderboard | Verified on iPhone |

One known nonfatal controller settings warning remains. Further verification is needed for all maps, boss encounters, long sessions, broader mod compatibility and compatibility across devices.

## Development status

The planned feature scope is complete: native gameplay, mobile controls, launcher, save management, opt-in leaderboard, skin and experimental gameplay mod support, personal IPA builds and a Linux mod conversion workflow.

Remaining compatibility limits are documented rather than promised as future features: additional maps and bosses, longer sessions, more iPhone/iPad devices, arbitrary PC mod scripts and a standalone on-device PC-data importer are not fully validated or supported. The public one-ZIP template has passed source checks; a fresh full build with that exact template remains unverified.

## Reporting issues

When reporting a reproducible problem with a development build, include:

- Device model, iOS version and game version.
- What happened and what you expected to happen.
- Steps to reproduce, including the map or character if relevant.
- Relevant error messages or sanitized crash-log excerpts.

Please do not attach game archives, proprietary binaries, private download links or credentials to public issues.

## Credits

| Project / contributor | Contribution |
| :--- | :--- |
| [OpenBonk](https://github.com/martin2844/OpenBonk) · Martin and contributors | Original reconstruction tools and Android groundwork |
| vedinad | Original Megabonk game |
| [Alfaiz Usman](https://github.com/alfaizusman) | iOS adaptation, build pipeline and testing |
| OpenAI Codex and Meta Muse | AI-assisted development |

This project would not be possible without the original work on Megabonk and OpenBonk.

Related project: **[UnityForge](https://github.com/alfaizusman/UnityForge)** collects reusable diagnostics, build-log analysis, Unity compatibility tooling and original iOS integration templates from the lessons learned during porting.

---

<div align="center">
<sub>Unofficial community project. Not affiliated with or endorsed by the original developers.<br>All game assets and trademarks belong to their respective owners.</sub>
</div>
