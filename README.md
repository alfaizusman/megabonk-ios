<div align="center">

<img src="docs/megabonk-ios-banner.svg" alt="Megabonk iOS — first playable build" width="100%">

[![Status](https://img.shields.io/badge/Status-Playable%20Preview-238636?style=flat-square)](#project-status)
![iOS](https://img.shields.io/badge/iOS-ARM64-1677C7?style=flat-square&logo=apple&logoColor=white)
![Unity](https://img.shields.io/badge/Unity-2023.2-32383E?style=flat-square&logo=unity&logoColor=white)
![Rendering](https://img.shields.io/badge/Rendering-Metal-536471?style=flat-square)

**An unofficial native iOS port of Megabonk, built on [OpenBonk](https://github.com/martin2844/OpenBonk).**

[Build guide](docs/BUILD_IOS.md) · [Status](#project-status) · [Features](#features) · [Controls](docs/CONTROLS_IOS.md) · [Skin mods](tools/ios-skin/README.md) · [Architecture](#architecture) · [Roadmap](#roadmap) · [Credits](#credits)

</div>

---

## Overview

Megabonk iOS is a community project adapting the Unity-based PC game to Apple's mobile platform. Rather than running the original Windows executable through a compatibility layer, the project reconstructs a Unity workspace from a compatible PC copy and builds an iOS application targeting ARM64 with Metal rendering.

The work builds on OpenBonk's original reconstruction tooling and Android groundwork, extending the approach to iOS-specific rendering, input, settings, game initialization and the native build process.

The aim is to retain the original game's gameplay and visual identity while making it comfortable to play on a touchscreen. Development focuses on native iOS behavior, controller support and reliable gameplay; generic tools and reusable porting lessons are documented separately in [UnityForge](https://github.com/alfaizusman/UnityForge).

**Getting started:** follow the [iOS build guide](docs/BUILD_IOS.md) for the required PC files, Unity credentials, workflow setup and build output.

## Project status

> **Playable iOS preview — December 30, 2026**  
> Megabonk **1.0.69** now supports native touch controls, controllers, haptic feedback and runtime skin import. The first playable milestone was reached on December 29.

The current build progresses from startup through the main menu and character selection into a generated world, including combat, enemies, the HUD and on-screen controls. Two on-device Forest starts completed without logged errors.

This is a meaningful development milestone, not a claim that every level, character, boss or iOS device is fully supported.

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
| Controller support with fixed mapping; touch controls fade/hide automatically when a controller is connected | ✅ Working |
| Native startup launcher and Files ZIP importer | ✅ Device-tested |
| Optional custom character skins | ✅ Multiple skin packs verified in gameplay |
| Windows-to-iOS skin converter | ✅ Successful conversions on Linux |
| Additional maps and boss encounters | 🔬 Testing pending |
| Extended sessions and device coverage | 🔬 Testing pending |

### Mobile input

The iOS adaptation enables touch-based menu navigation and brings the existing mobile control layout to iPhone. Gameplay displays movement and camera sticks, action buttons and a customizable layout. The control editor supports size, position, opacity, icon/text labels and profiles in tested development builds.

Haptic feedback has been verified on an iPhone. Controller support uses a fixed mapping, and touch controls fade/hide automatically when a controller is connected. See the [iOS controls guide](docs/CONTROLS_IOS.md) for the input layout and test checklist.

### Skin mods

The native startup launcher provides **Play** and **Mods**. Import a converted skin ZIP through the iOS Files picker, select the skin, then launch the game. The launcher disappears during gameplay. Skins remain separate from the game: choose **Use original skin** to restore the default appearance without reinstalling the IPA.

The [skin converter workflow](.github/workflows/skin-converter.yml) rebuilds supported Windows CustomCharacterCreator `soloSkin` bundles for ARM64 iOS on a Linux runner. It does not require Xcode, a game archive or a new IPA build. ZIPs containing several compatible skin variants produce separate converted ZIPs.

**Quick start:**

1. Add the converter workflow to your build repository and configure the Unity credentials described in the [skin guide](tools/ios-skin/README.md).
2. Run **Convert Skin for iOS** with a direct ZIP URL in `skin_zip_url`.
3. Download and extract the `Converted-iOS-skins` artifact; import the individual `*-iOS.zip` from the launcher.
4. Select the corresponding in-game character and play.

Multiple independent rigs and skins have been converted; two different skin packs have been seen working in active gameplay. A standalone visual model extracted from a full custom-character mod has passed the regular converter. The workflow can now automatically isolate compatible visual models and skin variants, using the `model_target` input to choose their existing character; full character mechanics remain unsupported. Automatic extraction passed local project preparation and still needs a fresh iOS conversion test. Custom stats, weapons, passives, Windows plug-ins, Lua and embedded audio/video are not supported. Individual skin compatibility can vary.

See the [skin conversion and import guide](tools/ios-skin/README.md) for supported formats and limitations.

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

The development process deliberately separates build failures from runtime problems. Reproducing an issue, examining logs and validating targeted changes are preferred over speculative fixes.

## Repository structure

```text
megabonk-ios/
├── .github/       # IPA builder, skin converter and source checks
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

**Build your own IPA using GitHub Actions:** [Personal build guide](docs/BUILD_IOS.md) · [Download the workflow](.github/workflows/build-ios.yml).

The workflow uses the device-tested reconstruction pipeline, with an ARM macOS runner as default and Intel as an alternative. Supply one ZIP of the complete compatible Steam game folder and your Unity credentials as described in the guide. The workflow is configured for personal build output through GitHub Actions artifacts. See the guide for the repository setup and required secrets. The single-ZIP workflow template has been validated in preflight fixtures; a fresh end-to-end build with it remains to be verified.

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
| Model-only adaptation of a custom-character mod | Converter passed; device validation pending |

One known nonfatal controller settings warning remains. Further verification is needed for all maps, boss encounters, long sessions, save persistence and compatibility across devices.

## Roadmap

- [x] Recover a complete Unity workspace from compatible game files.
- [x] Get the native iOS build to launch.
- [x] Restore localization, main menu and character selection.
- [x] Enable touch controls and mobile settings.
- [x] Fix procedural Forest map generation.
- [x] Verify active gameplay on an iPhone.
- [ ] Test additional maps, stages, characters and bosses.
- [ ] Validate progression, saving and longer gameplay sessions.
- [ ] Test across more iPhone and iPad models.
- [ ] Benchmark memory use, graphics settings and frame-rate stability.
- [x] Provide a personal build workflow template.
- [ ] Validate a fresh end-to-end personal build using that template.
- [ ] Research a standalone on-device Windows-file importer.
- [x] Verify haptic feedback on iPhone.
- [x] Verify controller support with fixed mapping and touch-control auto-hide on device.
- [x] Add a native launcher and runtime skin import.
- [x] Verify converted rigged skins on iPhone across multiple packs.
- [x] Provide a separate Linux skin converter for compatible Windows skin ZIPs.
- [x] Verify model-only extraction through the regular converter.
- [ ] Broaden skin compatibility and verify additional models on device.
- [ ] Improve safe-area handling for HUD elements near rounded screen corners.
- [ ] Improve platform-specific polish and documentation.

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

This project would not be possible without the original work on Megabonk and OpenBonk.

Related project: **[UnityForge](https://github.com/alfaizusman/UnityForge)** collects reusable diagnostics, build-log analysis, Unity compatibility tooling and original iOS integration templates from the lessons learned during porting.

---

<div align="center">
<sub>Unofficial community project. Not affiliated with or endorsed by the original developers.<br>All game assets and trademarks belong to their respective owners.</sub>
</div>
