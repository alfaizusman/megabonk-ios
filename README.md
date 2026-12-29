<div align="center">

<img src="docs/megabonk-ios-banner.svg" alt="Megabonk iOS — first playable build" width="100%">

[![Status](https://img.shields.io/badge/Status-Playable%20Preview-238636?style=flat-square)](#project-status)
![iOS](https://img.shields.io/badge/iOS-ARM64-1677C7?style=flat-square&logo=apple&logoColor=white)
![Unity](https://img.shields.io/badge/Unity-2023.2-32383E?style=flat-square&logo=unity&logoColor=white)
![Rendering](https://img.shields.io/badge/Rendering-Metal-536471?style=flat-square)

**An unofficial native iOS port of Megabonk, built on [OpenBonk](https://github.com/martin2844/OpenBonk).**

[Project Status](#project-status) · [Features](#features) · [Architecture](#architecture) · [Credits](#credits)

</div>

---

## Project status

> **First playable milestone — December 29, 2026**  
> Megabonk **1.0.69** successfully reached active Forest gameplay on an iPhone 15.

The port supports menu navigation, character selection, procedural terrain, combat and touch controls. Two on-device Forest starts completed without logged errors. The project is still in development; full-game and wider device compatibility have not yet been verified.

## Features

| | Feature | Status |
| :---: | :--- | :--- |
| ✅ | Startup, main menu and localization | Working |
| ✅ | Touch input and on-screen controls | Working |
| ✅ | Forest terrain, enemies, HUD and combat | Verified on iPhone |
| ✅ | Resolution, audio and effects settings | Available |
| 🔬 | Other maps, bosses and longer sessions | Further testing needed |

<details>
<summary><strong>Known limitations</strong></summary>

- Wider device and iOS version compatibility has not yet been tested.
- A nonfatal controller settings warning remains.
- Only the first playable Forest milestone has been verified, not the entire game.

</details>

## Architecture

```text
Compatible PC game files
          ↓
Unity workspace reconstruction
          ↓
iOS platform adaptation
          ↓
Linux preflight & gameplay validation
          ↓
Unity iOS export + Xcode
          ↓
ARM64 iOS application
```

The pipeline restores serialized asset references and adapts platform-specific systems for iOS. Linux smoke tests catch gameplay initialization problems before the macOS build stage.

This repository contains upstream-derived source, tools and research. The iOS build pipeline is maintained separately. Inherited Android documentation is not an iOS installation guide.

## Requirements

- A compatible, legally obtained Steam copy of Megabonk.
- Unity and Xcode for development.
- An iOS device for runtime testing.

**Availability:** This is a development project and source showcase, not a public executable release. No original game files or downloadable IPA are included.

## Credits

| Project / contributor | Contribution |
| :--- | :--- |
| [OpenBonk](https://github.com/martin2844/OpenBonk) · Martin and contributors | Original reconstruction tools and Android groundwork |
| vedinad | Original Megabonk game |
| [Alfaiz Usman](https://github.com/alfaizusman) | iOS adaptation, build pipeline and testing |

---

<div align="center">
<sub>Unofficial community project. Not affiliated with or endorsed by the original developers.<br>All game assets and trademarks belong to their respective owners.</sub>
</div>
