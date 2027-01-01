#!/usr/bin/env python3
"""Add iPhone Duo support to an already prepared iOS workspace."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def exact(source, old, new, label, count=1):
    found = source.count(old)
    if found != count:
        raise ValueError(f"{label}: expected {count} source anchor(s), found {found}")
    return source.replace(old, new)


def patch_video(source):
    """Follow the live screen instead of the one the game launched on."""
    if "ScreenChanged()" in source:
        raise ValueError("Duo video patch already applied")
    source = exact(source, "int w = Display.main.systemWidth, h = Display.main.systemHeight;",
                   "int w = 0, h = 0;\n"
                   "            if (IosDuoScreen.TryViewSize(out var view)) { w = view.x; h = view.y; }\n"
                   "            if (w <= 0 || h <= 0) { w = Display.main.systemWidth; h = Display.main.systemHeight; }",
                   "native size")
    source = exact(source, "internal static bool Apply(int index, bool lowPerformance)\n    {",
                   """private static int lastIndex = -1;
    private static bool lastLowPerformance;

    internal static Vector2Int CurrentSize
    {
        get
        {
            if (RequestedSize != Vector2Int.zero) return RequestedSize;
            return IosDuoScreen.TryViewSize(out var view) ? view : new Vector2Int(Screen.width, Screen.height);
        }
    }

    // Keeps the chosen 100/75/50% when the phone folds or unfolds. Without a
    // choice Unity already follows the screen by itself.
    internal static void ScreenChanged()
    {
        nativeSize = Vector2Int.zero;
        if (RequestedSize == Vector2Int.zero) return;
        Apply(lastIndex, lastLowPerformance);
    }

    internal static bool Apply(int index, bool lowPerformance)
    {
        lastIndex = index;
        lastLowPerformance = lowPerformance;""", "apply resolution")
    return source


def patch_touch(source):
    """Give the inner display its own button positions and sizes."""
    if "IosDuoScreen" in source:
        raise ValueError("Duo touch patch already applied")
    if "RefreshIosSafeArea()" not in source:
        raise ValueError("Apply the iOS safe-area overlay first")
    source = exact(source, "    private int lastIosWidth, lastIosHeight;",
                   "    private int lastIosWidth, lastIosHeight;\n    private bool lastDuoInner;", "touch field")
    source = exact(source, "lastIosHeight == Screen.height && lastIosSafeArea == area) return;",
                   "lastIosHeight == Screen.height && lastIosSafeArea == area &&\n"
                   "            lastDuoInner == IosDuoScreen.Inner) return;", "touch refresh check")
    source = exact(source, "        layoutEditor.ReflowIosSafeArea();\n",
                   "        layoutEditor.ReflowIosSafeArea();\n        lastDuoInner = IosDuoScreen.Inner;\n", "touch refresh")
    source = exact(source, "        if (iosValidArea && safe.rect.width > 0f && safe.rect.height > 0f)\n        {\n",
                   "        if (iosValidArea && safe.rect.width > 0f && safe.rect.height > 0f)\n        {\n"
                   "            lastDuoInner = IosDuoScreen.Inner;\n", "touch initial geometry")

    # Everything below belongs to one class; keep other PlayerPrefs untouched.
    start = source.index("    internal string Id { get; private set; }")
    end = source.index("// Launcher edits are queued separately", start)
    target = source[start:end]
    for key, uses in (("x", 4), ("y", 4), ("scale", 3)):
        target = exact(target, f'prefix + "{key}"', f'LayoutKey("{key}")', "layout key " + key, uses)
    target = exact(target, "prefix + key)", "LayoutKey(key))", "profile keys", 4)
    target = exact(target, "PlayerPrefs.SetFloat(prefix + key,", "PlayerPrefs.SetFloat(LayoutKey(key),", "profile load")
    target = exact(target, "    private void LoadSettings()\n    {\n",
                   """    // The outer display keeps the existing keys, so current layouts carry over.
    private string LayoutKey(string key) => prefix + (IosDuoScreen.Inner && key != "opacity" ? "duo." : "") + key;

    // The first time the phone is opened, start from the outer layout.
    private void SeedInnerLayout()
    {
        if (!IosDuoScreen.Inner || PlayerPrefs.HasKey(prefix + "duo.seeded")) return;
        foreach (string name in new[] { "x", "y", "scale" })
            if (PlayerPrefs.HasKey(prefix + name)) PlayerPrefs.SetFloat(prefix + "duo." + name, PlayerPrefs.GetFloat(prefix + name));
        PlayerPrefs.SetInt(prefix + "duo.seeded", 1);
    }

    private void LoadSettings()
    {
        SeedInnerLayout();
""", "layout load")
    return source[:start] + target + source[end:]


def unique(root, name):
    paths = sorted(root.rglob(name))
    if len(paths) != 1:
        raise ValueError(f"Expected one {name}; found {len(paths)}")
    return paths[0]


def apply(assets):
    assets = Path(assets)
    video, touch = unique(assets, "IosMobileVideo.cs"), unique(assets, "AndroidTouchControls.cs")
    screen = touch.parent / "IosDuoScreen.cs"
    scene = assets / "Plugins/iOS/MegabonkScene.mm"
    if screen.exists() or scene.exists():
        raise ValueError("Duo support already applied")
    # Check every anchor before writing anything.
    new_video, new_touch = patch_video(video.read_text()), patch_touch(touch.read_text())
    scene.parent.mkdir(parents=True, exist_ok=True)
    video.write_text(new_video)
    touch.write_text(new_touch)
    screen.write_text((HERE / "IosDuoScreen.cs").read_text())
    scene.write_text((HERE / "MegabonkScene.mm").read_text())
    print("IOS_DUO_SOURCE_OK")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: apply_duo.py PATH/TO/Assets")
    apply(sys.argv[1])
