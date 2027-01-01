# iPhone Duo support

Optional overlay used when **iphone_duo** is ticked in the *Build Megabonk iOS* workflow. Normal builds do not include it. The resulting IPA also runs on regular iPhones.

| File | Purpose |
| --- | --- |
| `MegabonkScene.mm` | Starts Unity 2023.2 through the UIScene life cycle, which apps built with the iOS 27 SDK must use. |
| `IosDuoScreen.cs` | Notices folding and unfolding, pauses the run, keeps the chosen 100/75/50% resolution and rebuilds the death screen. |
| `apply_duo.py` | Adds both files and gives the inner display its own touch layout. |
| `xcode_duo.py` | Prepares the exported Xcode project and checks the finished app. |

The first time the phone is opened, the inner layout is copied from the outer one. After that they are edited and reset separately. Opacity, visibility and button actions stay shared.

## Device checklist

1. Launch closed, then launch open. The game should fill each display.
2. Unfold and fold during a run. It should pause, then look sharp and unstretched after resuming.
3. Repeat with resolution set to 75% and 50%.
4. Fold on the death screen.
5. Move a button on each display, then fold and unfold. Each display should keep its own position.
6. Background the app, fold or unfold, and return.
7. Check the launcher, mods, settings and level-up screens on both displays.

### Tested so far

On an iPhone Duo with iOS 27.4, built with Xcode 27.1:

- The no-game proof app started closed, then followed unfolding and folding without restarting. It reported 2034x1398 on the outer display and 2853x2007 on the inner one.
- The full Megabonk 1.0.69 build worked when folding and unfolding during a run, at reduced resolution, with buttons moved separately on each display, when folding on the death screen, and when folding while the app was in the background.

Mods and custom skins have not been tested on iPhone Duo.

### Known limits

- The inner display reports more pixels than its 2670x1878 panel, so 100% resolution probably renders about 14% more than needed. Choose 75% if performance drops.
- Hinge-specific layouts are not included.
