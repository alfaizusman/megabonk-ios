#!/usr/bin/env python3
"""Apply safe-area overlays to the already prepared controller/skin workspace."""
from pathlib import Path
import sys


def exact(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise ValueError(f"{label}: expected one source anchor, found {count}")
    return source.replace(old, new)


def patch_ui(source):
    if "IosSafeHud.Attach(hud);" in source:
        raise ValueError("HUD patch already applied")
    return exact(source, "\t\tInstance = this;\n\t\thud.SetActive(false);",
                 """\t\tInstance = this;
\t\thud.SetActive(false);
#if UNITY_IOS && !UNITY_EDITOR
\t\tIosSafeHud.Attach(hud);
#endif""", "UiManager initialization")


def patch_touch(source):
    # Install after the existing mobile/controller patches. This deliberately
    # fails instead of silently preparing an Android-only touch controller.
    if "RefreshIosSafeArea()" in source:
        raise ValueError("Touch patch already applied")
    if "#if (UNITY_ANDROID || UNITY_IOS) && !UNITY_EDITOR" not in source:
        raise ValueError("Prepare the existing iOS touch overlay first")
    source = exact(source, "    private AndroidTouchLayoutEditor layoutEditor;",
                   """    private AndroidTouchLayoutEditor layoutEditor;
#if UNITY_IOS && !UNITY_EDITOR
    private RectTransform iosSafeRect;
    private Rect lastIosSafeArea;
    private int lastIosWidth, lastIosHeight;
#endif""", "touch fields")
    source = exact(source, """        if (overlay != null)
        {
            string currentLocale""",
                   """        if (overlay != null)
        {
#if UNITY_IOS && !UNITY_EDITOR
            if (overlay.activeInHierarchy) RefreshIosSafeArea();
#endif
            string currentLocale""", "touch update")
    source = exact(source, """        Rect area = Screen.safeArea;
        safe.anchorMin = new Vector2(area.xMin / Screen.width, area.yMin / Screen.height);
        safe.anchorMax = new Vector2(area.xMax / Screen.width, area.yMax / Screen.height);
        safe.offsetMin = safe.offsetMax = Vector2.zero;""",
                   """#if UNITY_IOS && !UNITY_EDITOR
        iosSafeRect = safe;
        bool iosValidArea = IosSafeArea.TryScreen(out var area);
        if (!iosValidArea) area = new Rect(0f, 0f, 1f, 1f);
        safe.anchorMin = area.min;
        safe.anchorMax = area.max;
        lastIosWidth = lastIosHeight = 0;
#else
        Rect area = Screen.safeArea;
        safe.anchorMin = new Vector2(area.xMin / Screen.width, area.yMin / Screen.height);
        safe.anchorMax = new Vector2(area.xMax / Screen.width, area.yMax / Screen.height);
#endif
        safe.offsetMin = safe.offsetMax = Vector2.zero;""", "touch normalized rect")
    source = exact(source, """        layoutEditor.Initialize(safe, buttons);
        locale = null;""",
                   """        layoutEditor.Initialize(safe, buttons);
#if UNITY_IOS && !UNITY_EDITOR
        if (iosValidArea && safe.rect.width > 0f && safe.rect.height > 0f)
        {
            lastIosSafeArea = area;
            lastIosWidth = Screen.width;
            lastIosHeight = Screen.height;
        }
#endif
        locale = null;""", "initial safe-area geometry")
    source = exact(source, "    private AndroidTouchStick CreateStick(RectTransform parent, string name, Vector2 position, bool rightAnchor)",
                   """#if UNITY_IOS && !UNITY_EDITOR
    private void RefreshIosSafeArea()
    {
        if (iosSafeRect == null || layoutEditor == null || !IosSafeArea.TryScreen(out var area)) return;
        if (lastIosWidth == Screen.width && lastIosHeight == Screen.height && lastIosSafeArea == area) return;

        // Cancel only gestures tied to the old geometry. The saved profile is
        // never rewritten, and visibility/controller auto-hide is untouched.
        AndroidTouchInput.ReleaseAll();
        if (buttons != null) foreach (var button in buttons) button.ResetPointer();
        if (sticks != null) foreach (var stick in sticks) stick.ResetPointer();
        iosSafeRect.anchorMin = area.min;
        iosSafeRect.anchorMax = area.max;
        iosSafeRect.offsetMin = iosSafeRect.offsetMax = Vector2.zero;
        Canvas.ForceUpdateCanvases();
        if (iosSafeRect.rect.width <= 0f || iosSafeRect.rect.height <= 0f) return;

        layoutEditor.ReflowIosSafeArea();
        lastIosSafeArea = area;
        lastIosWidth = Screen.width;
        lastIosHeight = Screen.height;
    }
#endif

    private AndroidTouchStick CreateStick(RectTransform parent, string name, Vector2 position, bool rightAnchor)""", "touch geometry refresh")
    source = exact(source, "    private void AddTarget(System.Collections.Generic.List<AndroidTouchLayoutTarget> list, RectTransform rect, string id, AndroidTouchButton button)",
                   """#if UNITY_IOS && !UNITY_EDITOR
    internal void ReflowIosSafeArea()
    {
        if (targets == null) return;
        foreach (var target in targets) target.ReflowIosSafeArea();
    }
#endif

    private void AddTarget(System.Collections.Generic.List<AndroidTouchLayoutTarget> list, RectTransform rect, string id, AndroidTouchButton button)""", "layout editor refresh")
    source = exact(source, "    private void LoadSettings()\n    {",
                   """#if UNITY_IOS && !UNITY_EDITOR
    internal void ReflowIosSafeArea()
    {
        pointer = int.MinValue;
        // LoadSettings re-applies the authored default or saved normalized
        // coordinates to the new bounds; it does not save or reset them.
        LoadSettings();
    }
#endif

    private void LoadSettings()
    {""", "layout target refresh")
    return source


def unique(root, name):
    paths = sorted(root.rglob(name))
    if len(paths) != 1:
        raise ValueError(f"Expected one {name}; found {len(paths)}")
    return paths[0]


def apply(assets):
    assets = Path(assets)
    here = Path(__file__).resolve().parent
    ui = unique(assets, "UiManager.cs")
    touch = unique(assets, "AndroidTouchControls.cs")
    helper = touch.parent / "IosSafeArea.cs"
    editor_check = assets / "Editor" / "IosSafeAreaEditorCheck.cs"
    if helper.exists() or editor_check.exists():
        raise ValueError("Unexpected pre-existing safe-area helper; not applying twice")
    # Validate every anchor and source before touching the prepared project.
    new_ui = patch_ui(ui.read_text())
    new_touch = patch_touch(touch.read_text())
    helper_text = (here / "IosSafeArea.cs").read_text()
    editor_text = (here / "IosSafeAreaEditorCheck.cs").read_text()
    editor_check.parent.mkdir(parents=True, exist_ok=True)
    ui.write_text(new_ui)
    touch.write_text(new_touch)
    helper.write_text(helper_text)
    editor_check.write_text(editor_text)
    print("IOS_SAFE_AREA_PREP_OK: HUD scoped layout and rotation-safe touch profiles")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: patch_safe_area.py PATH/TO/Assets")
    apply(sys.argv[1])
