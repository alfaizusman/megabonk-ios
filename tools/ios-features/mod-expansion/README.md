# Experimental iOS Mod Expansion

The playable preview includes the device-tested native launcher and mod runtime.
The Linux converter can extend compatibility without rebuilding the current IPA.
Expanded content support remains experimental.

## Supported formats

- **Converted skin ZIPs:** choose up to three enabled skins, one per vanilla
  character. When two selected skins target the same character, the first wins.
  Existing soloSkin packages remain usable.
- **Jiggle physics:** a bounded, visual-only spring rig reads optional
  `soloSkin.jiggleBones` entries. The experimental converter automatically
  extracts relative bone paths from supported JiggleRigBuilder hierarchies
  before removing the Windows component. Existing converted skins must be
  reconverted to include metadata. This is an approximate secondary-motion
  effect, not the original Windows physics solver or collider simulation.
- **OpenBonk Lua API 1/2:** supported numeric stat and starting-tome hooks,
  including the existing bounded Lua evaluation and native instruction/memory
  limits. No native DLLs or BepInEx/MelonLoader execution. Use trusted packages.
- **OpenBonk content API 3:** experimental independent character slots with
  data-defined stats and level passives, Lua weapons (supported host effects)
  and items with bounded callbacks. Models must already be native iOS
  AssetBundles using supported meshes/materials/animation clips. The visual
  converter does not translate Windows gameplay scripts into API 3.
- Custom maps and arbitrary Windows executable plugins are not supported.

## Launcher and testing

The redesigned launcher has a borderless, safe-area-aware layout with cached artwork and compact mod rows. Tap a mod to edit its display name or short note, inspect its original ZIP, or export a copy. Search by display name or note, filter enabled/disabled packages, and sort by name, newest or size. Labels and notes are stored separately from the original ZIPs. Launcher Settings includes reduced animations, haptic feedback and mod storage usage. These launcher changes do not alter the mod runtime or game saves.

Tap **Mods → Skins** to select skins. Tap **Gameplay** to import OpenBonk Lua or
API 3 packages from Files (imported disabled). Enable individual packages
(maximum four) and completely close/reopen the app to apply. Disable all to
return to the normal game. Changing content packages needs a restart because
game content registers at data startup. Gameplay packages are not eligible for
the community leaderboard; cosmetic-only skins retain the existing modded board.

### Convert Mod for iOS

The main **Convert Mod for iOS** workflow defaults to content adaptation. Supply
your own authorized mod ZIP URL and leave `manifest` blank to inspect all declared variants.

| Workflow option | Behavior |
| :--- | :--- |
| **Keep compatible parts** (on by default) | Keep independently playable characters, compatible data, animations and weapon visuals where safe. If a valid local attack prefab has no supported projectile class, use an explicitly labeled native basic weapon fallback. Uncheck for strict content conversion. |
| **Skin only** (off by default) | Use the visual-only conversion route; overrides Keep compatible parts. |
| **Model target** | Vanilla character used for extracted model-only skin fallbacks. |
| **Override skin target** (off by default) | Retarget visual-only outputs to the selected vanilla character, including existing authored skins. Does not change gameplay ZIPs. |

By default, existing skins retain their authored character; extracted full-character visual fallbacks use `model_target`. Enable **override_skin_target** to apply the chosen `model_target` to all generated visual-only ZIPs, including authored skins. The optional post-processing step changes only `soloSkin.eCharacter` and checks the original bundle bytes. Full gameplay/content ZIPs remain unchanged. The conversion report records the original and final skin target. No IPA rebuild is needed.

- CCC character variants are inspected by their exact animator state mappings.
  The converter preserves the visual prefab, authored movement clips, base
  stats, authored uniform model scale, collider, portrait and supported per-level passives. Compatible
  projectile classes use native host logic, with explicit class checks for
  BluetoothDagger/basic projectile templates and a safe arrow fallback. Original
  visual mesh, animator and trail components are extracted separately and
  placed on the host's pooled projectile; no source gameplay, physics or
  audio components are executed. Supported base weapon stats, projectile
  radius and custom upgrade modifiers are copied into explicit typed data.
  Native hit effects, targeting/burst rules and unsupported PC scripts remain
  adaptations rather than exact reproductions. Each variant has a separate content ID.
  The current device-tested IPA supports these visuals and animation transitions.
  Reconvert original PC ZIPs when needed; the converter changes do not require
  rebuilding that IPA. Older IPAs may use the compatible native host effect.
  The full-character bundle automatically clears its competing root Animator
  controller reference, retaining all movement clips; this exact fix was
  verified on-device with Miku. Skin-only packages retain their controllers.
  The converter resolves exact same-address sprite/texture pairs, deduplicates
  identical asset/address entries, and uses explicit clip object IDs to distinguish
  same-named animation states in Keep compatible parts mode. Excessive horizontal
  humanoid root motion is removed without changing vertical or limb animation.
  Out-of-range explosion radii use the bounded native default, and wholly default
  white cube placeholder projectiles use the native host visual instead.
- Existing API 1/2 Lua and API 3 compatible iOS-ready character/weapon/item
  archives are checked and copied unchanged except for the device-proven
  controller fix on iOS-ready full character bundles. They do not install Unity.
  Windows API 3 model bundles and custom maps are not yet converted.
- Unsupported full-character cases fall back to a visual-only conversion
  where possible; the report identifies this explicitly. A failed iOS
  asset build is reported, not silently accepted. No Windows DLLs or source
  scripts from CCC packages are executed or translated.
- Import `*-Content-iOS.zip` under Gameplay mods and restart after enable.
  Import visual-only ZIPs under **Skins**. Ready Lua/API 3 content belongs under
  Gameplay even if its filename does not contain `Content`. Check the report's
  `kind` or `importTab` when present. It describes preserved and approximated
  features and is not an importable mod.
- Full content conversion is experimental: source preparation is validated
  separately from Unity compilation and physical-device testing. The final
  converter regression suite passed 52 tests, and both repositories passed
  source-only Linux checks. A successful conversion is not proof of gameplay behavior.

### Tested mod examples

| Package | Latest verified result |
| :--- | :--- |
| God of Death | Independent character with native-host scythe visual; iPhone-tested |
| Miku | Independent character with blue beam projectile visual and corrected jump animation; iPhone-tested |
| Cownoichi, Sonic | Independent characters; iPhone-tested |
| Shiori Novella | Independent character; native projectile visual fallback, iPhone-tested |
| Vergil | Independent character with in-place movement correction; iPhone-tested |
| Dante (Shirtless / Awakened) | Both variants converted with in-place movement correction; final device verification not recorded |
| Huss | Independent character, original basketball visual using native basic attack, iPhone-tested |
| Guts | Independent character with native fireball visual instead of the PC placeholder cube; iPhone-tested |
| Goth Witch Noelle, Yuzu | Visual-only skin adaptations verified on iPhone; Yuzu's optional gameplay adaptation passed local preparation only |
| Tiny Cowboy Cl4nk | Skin converted and preview applied; gameplay untested while character locked |

These examples describe individual observed results, not blanket compatibility
with all versions or original PC behaviors. The converted character or weapon
may behave differently from its Windows version; custom passive logic and
unsupported scripts are not ported. No third-party mod files are included in
this repository.

The source-only test workflow provides two original test-package ZIPs:
Example-Speed-Lua (15% movement increase) and Example-Practice-Bolt (Lua
weapon using the existing lightning host effect). Test them separately before
combining mods. Use the converter on `main` to add authored
jiggle metadata. No game assets are included in these examples.

The Lua archive and bridge are pinned to OpenBonk's source, with the included
Lua license. Linux smoke tests cover callbacks, sandbox limits, and bad input.
The macOS preflight compiles the static iPhone library and checks its exports
before downloading game data; Unity and on-device tests are still required.

Credits: OpenBonk's existing Lua runtime, content formats and data registries;
Lua 5.4.9 authors. This build does not claim universal mod compatibility.
