# iOS safe-area HUD and touch layout

This overlay changes only the existing authored `UiManager.hud` screen-space RectTransform (or direct HUD children when the HUD is itself the root Canvas). It maps the original anchors into the device safe-area bounds, preserves the authored offsets and size, and intersects those bounds with each target's parent rect so an already-inset parent does not get inset twice. World-space UI and layout-driven targets are left alone. A missing/non-screen-space HUD shape warns without moving unknown objects.

The existing iOS touch controls already create a safe-area root but did not refresh it after rotation. This adds screen-size/safe-area change detection, clears gestures tied to the old geometry, forces UI geometry refresh, then re-applies the existing saved normalized layout via the touch editor. It does not save, delete, reset, or modify profiles; controller auto-hide is preserved. Default map and pause targets remain in the same relative safe-area positions.

The camera viewport, aspect ratio, graphics resolution, world render, menu layout, launcher, and save/score handling are not changed.

## Preparation

Run after the established iOS mobile-touch and controller-polish overlays in **both Linux preflight and Mac build**:

```sh
python3 -B tools/ios-features/hud/test_safe_area_patch.py work/workspace/Assets
python3 tools/ios-features/hud/patch_safe_area.py work/workspace/Assets
```

The patch validates unique source anchors before writing and will reject repeated application, incomplete preparation, and ambiguous/disappeared sources. It installs `IosSafeArea.cs` alongside the existing touch scripts and `IosSafeAreaEditorCheck.cs` in Assets/Editor; the latter can run after Unity compilation:

```sh
Unity -batchmode -nographics -quit -projectPath work/workspace -executeMethod IosSafeAreaEditorCheck.Run -logFile safe-area.log
```

Require the `IOS_SAFE_AREA_EDITOR_CHECK_OK` log marker (and normal compile success). Editor checks exercise simulated left/right cutout, no cutout, parent intersection, invalid transitional screen dimensions, and return-to-original orientation.

Device QA still required: test left/right landscape on a notched iPhone, ensure HUD counters/text/minimap remain visible and minimap ghost tap target aligns, move and save custom controls, rotate in-game/while editor is open, check no stuck inputs, and connect/disconnect a controller. Confirm gameplay renders full-screen and authored effects outside the HUD are unchanged. No device testing or game's recovered scene geometry is included in the source-only check.
