# Megabonk iOS

**An unofficial iOS port of Megabonk, built on the OpenBonk project.**

![Status: First playable build](https://img.shields.io/badge/status-first%20playable%20build-2ea44f)
![Platform: iOS](https://img.shields.io/badge/platform-iOS-007AFF)
![Unity 2023.2](https://img.shields.io/badge/Unity-2023.2-222222)

## Overview

Megabonk iOS adapts OpenBonk's Unity reconstruction approach for Apple's mobile platform, using data from a compatible, legally obtained PC copy of Megabonk. The goal is a native, playable iPhone experience with touch controls and mobile-friendly graphics settings.

## Project status

**First playable milestone — December 29, 2026**

Tested with Megabonk 1.0.69 on an iPhone 15. The game now progresses from startup through character selection into the Forest, with terrain generation, enemies, combat, the HUD and on-screen controls.

| Feature | Status |
| --- | --- |
| Startup, main menu and localization | Working |
| Touch input and on-screen controls | Working |
| Forest map generation and gameplay | Verified on device |
| Resolution, audio and effects settings | Available |
| Other maps, bosses and long-session stability | Further testing needed |

Two Forest starts completed successfully in the iOS boot log with no logged errors. Controller settings have a known nonfatal warning. This is a development milestone, not a claim of complete compatibility or a public binary release.

## Technical approach

The build pipeline reconstructs a Unity workspace from the user's own game files, restores serialized asset references, adapts platform-specific behavior, and exports an ARM64 iOS application using Unity and Xcode. Linux preparation and gameplay smoke tests help catch issues before using a macOS runner.

The iOS build pipeline is maintained separately from this upstream-derived source repository. The source tree includes inherited Android tools, documentation and research; those are not necessarily applicable to iOS.

## Requirements and availability

- A compatible, legally obtained Steam copy of Megabonk.
- An appropriate Unity and Xcode build environment for development.
- An iOS device for verifying gameplay, touch input and Metal rendering.

This repository is for source, tooling and documentation. It does not provide the original game files or a downloadable game IPA.

## Credits

- [OpenBonk](https://github.com/martin2844/OpenBonk) by Martin and contributors — original reconstruction tooling and Android groundwork.
- vedinad — the original Megabonk game.
- [Alfaiz Usman](https://github.com/alfaizusman) — iOS adaptation, build pipeline and testing.

Megabonk iOS is an unofficial community project. It is not affiliated with or endorsed by the original game developers. All game assets and trademarks belong to their respective owners.
