#if UNITY_EDITOR
using System;
using UnityEngine;

public static class IosSafeAreaEditorCheck
{
    private static void Check(bool condition, string message)
    {
        if (!condition) throw new Exception("IosSafeAreaEditorCheck: " + message);
    }

    private static void Near(float value, float expected, string message)
    {
        Check(Mathf.Abs(value - expected) < .0001f, message + ": " + value + " != " + expected);
    }

    public static void Run()
    {
        // Example asymmetric cutout geometry for both landscape orientations.
        Check(IosSafeArea.TryNormalize(new Rect(100, 40, 2380, 1080), 2500, 1120, out var left), "left cutout valid");
        Check(IosSafeArea.TryNormalize(new Rect(20, 40, 2380, 1080), 2500, 1120, out var right), "right cutout valid");
        Near(left.xMin, .04f, "left edge");
        Near(left.xMax, .992f, "right edge");
        Near(right.xMin, .008f, "mirrored left edge");
        Near(right.xMax, .96f, "mirrored right edge");
        Near(IosSafeArea.MapAnchor(left, Vector2.zero).x, left.xMin, "left-side HUD");
        Near(IosSafeArea.MapAnchor(right, Vector2.one).x, right.xMax, "right-side HUD");
        Near(IosSafeArea.MapAnchor(left, Vector2.one * .5f).x, left.center.x, "center anchor");
        Check(IosSafeArea.TryNormalize(new Rect(0, 0, 1920, 1080), 1920, 1080, out var full), "full-screen valid");
        Check(IosSafeArea.MapAnchor(full, new Vector2(.23f, .71f)) == new Vector2(.23f, .71f), "full-screen preserves original anchor");
        Check(!IosSafeArea.TryNormalize(new Rect(0, 0, 1120, 2500), 2500, 1120, out var invalid), "stale rotated bounds rejected");
        Check(!IosSafeArea.TryNormalize(new Rect(0, 0, 1, 1), 0, 0, out invalid), "invalid resolution rejected");

        var parent = new Rect(-1250, -560, 2500, 1120);
        Check(IosSafeArea.TryParentBounds(parent, new Vector2(-1150, -520), new Vector2(1230, 560), out var local), "parent projection");
        Near(local.xMin, left.xMin, "projected minimum");
        Near(local.xMax, left.xMax, "projected maximum");
        Check(IosSafeArea.TryParentBounds(new Rect(-100, -100, 200, 200), new Vector2(-120, -120), new Vector2(120, 120), out var alreadyInset), "existing safe parent");
        Check(alreadyInset == full, "no double inset of an already safe parent");
        Check(!IosSafeArea.TryParentBounds(parent, new Vector2(2000, 2000),new Vector2(2200, 2200),out invalid), "disjoint parent rejected");
        var original = new Vector2(.8f, .25f);
        Near(IosSafeArea.MapAnchor(left, original).x, .8016f, "authored anchor in left orientation");
        Near(IosSafeArea.MapAnchor(right, original).x, .7696f, "authored anchor in right orientation");
        Near(IosSafeArea.MapAnchor(left, original).x, .8016f, "return to left orientation without accumulated inset");
        Debug.Log("IOS_SAFE_AREA_EDITOR_CHECK_OK");
    }
}
#endif
