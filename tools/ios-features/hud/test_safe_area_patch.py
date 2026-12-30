#!/usr/bin/env python3
"""Validate exact prepared source anchors before mutation; no game assets imported."""
from pathlib import Path
import sys

from patch_safe_area import patch_ui, patch_touch, unique


def validate(ui, touch):
    new_ui = patch_ui(ui)
    new_touch = patch_touch(touch)
    assert new_ui.count("IosSafeHud.Attach(hud);") == 1
    assert new_touch.count("internal void ReflowIosSafeArea()") == 2
    assert new_touch.count("lastIosWidth = Screen.width;") == 2
    assert 'PlayerPrefs.SetFloat(prefix + "x", Mathf.Clamp01(rect.anchoredPosition.x / safe.rect.width));' in new_touch
    # Preserve prior controller auto-hide logic and profile-save implementation.
    for line in touch.splitlines():
        if "hideForController" in line:
            assert line in new_touch
    invalid = [
        (patch_touch, touch.replace("#if (UNITY_ANDROID || UNITY_IOS) && !UNITY_EDITOR", "#if UNITY_ANDROID && !UNITY_EDITOR")),
        (patch_touch, touch.replace("private AndroidTouchLayoutEditor layoutEditor;", "missing")),
        (patch_touch, new_touch),
        (patch_ui, ui.replace("Instance = this;", "missing")),
        (patch_ui, new_ui),
        (patch_ui, ui + ui),
    ]
    for patch, source in invalid:
        try:
            patch(source)
        except ValueError:
            continue
        raise AssertionError("Found a source mismatch which was not rejected")
    print("IOS_SAFE_AREA_PATCH_TEST_OK: two prepared sources and six rejected invalid shapes")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: test_safe_area_patch.py PATH/TO/Assets")
    root = Path(sys.argv[1])
    validate(unique(root, "UiManager.cs").read_text(), unique(root, "AndroidTouchControls.cs").read_text())
