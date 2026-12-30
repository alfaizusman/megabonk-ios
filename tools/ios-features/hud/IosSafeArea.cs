using UnityEngine;
using UnityEngine.UI;

// The viewport and world camera are intentionally never modified by this helper.
// These geometry methods are also callable from the editor checks.
public static class IosSafeArea
{
    public static bool TryNormalize(Rect area, int width, int height, out Rect normalized)
    {
        normalized = new Rect(0f, 0f, 1f, 1f);
        if (width <= 0 || height <= 0 || area.width <= 0f || area.height <= 0f) return false;
        if (!Finite(area.xMin) || !Finite(area.xMax) || !Finite(area.yMin) || !Finite(area.yMax)) return false;
        // Reject stale geometry from an orientation/size transition, rather than shrinking
        // to an incorrect rect for a single frame.
        if (area.xMin < 0f || area.yMin < 0f || area.xMax > width || area.yMax > height) return false;
        normalized = Rect.MinMaxRect(area.xMin / width, area.yMin / height, area.xMax / width, area.yMax / height);
        return true;
    }

    public static bool TryScreen(out Rect normalized) =>
        TryNormalize(Screen.safeArea, Screen.width, Screen.height, out normalized);

    public static Vector2 MapAnchor(Rect safe, Vector2 original)
    {
        return new Vector2(safe.xMin + original.x * safe.width, safe.yMin + original.y * safe.height);
    }

    public static bool TryParentBounds(Rect parent, Vector2 minimum, Vector2 maximum, out Rect safe)
    {
        safe = new Rect(0f, 0f, 1f, 1f);
        if (parent.width <= 0f || parent.height <= 0f ||
            !Finite(minimum.x) || !Finite(minimum.y) || !Finite(maximum.x) || !Finite(maximum.y)) return false;
        float left = Mathf.Clamp01((minimum.x - parent.xMin) / parent.width);
        float bottom = Mathf.Clamp01((minimum.y - parent.yMin) / parent.height);
        float right = Mathf.Clamp01((maximum.x - parent.xMin) / parent.width);
        float top = Mathf.Clamp01((maximum.y - parent.yMin) / parent.height);
        if (right <= left || top <= bottom) return false;
        safe = Rect.MinMaxRect(left, bottom, right, top);
        return true;
    }

    private static bool Finite(float f) => !float.IsNaN(f) && !float.IsInfinity(f);
}

// Only UiManager.hud opts into this behavior. Menu panels, camera rects,
// render textures and world-space canvases are not searched or changed.
internal sealed class IosSafeHud : MonoBehaviour
{
    private sealed class Target
    {
        internal RectTransform rect;
        internal Vector2 anchorMin, anchorMax;
        internal Vector2 position, size;
        internal Rect applied;
        internal bool hasApplied;
    }

    private Target[] targets;
    private bool warned;
    private bool needsCapture = true;
    private readonly System.Collections.Generic.List<Target> candidates =
        new System.Collections.Generic.List<Target>();

    internal static void Attach(GameObject hud)
    {
        if (hud != null && hud.GetComponent<IosSafeHud>() == null)
            hud.AddComponent<IosSafeHud>();
    }

    private void Capture()
    {
        var rect = transform as RectTransform;
        var canvas = rect == null ? null : rect.GetComponentInParent<Canvas>();
        if (rect == null || canvas == null) return;
        var root = canvas.rootCanvas;
        if (root == null || root.renderMode == RenderMode.WorldSpace) return;
        candidates.Clear();
        // Canvas roots are driven by Unity; adjust their direct HUD groups instead.
        if (rect == root.transform)
        {
            for (int i = 0; i < rect.childCount; i++) Add(rect.GetChild(i) as RectTransform);
        }
        else Add(rect);
        if (candidates.Count == 0) return;
        targets = candidates.ToArray();
        needsCapture = false;
    }

    private void Add(RectTransform target)
    {
        var parent = target == null ? null : target.parent as RectTransform;
        if (parent == null) return;
        var group = parent.GetComponent<LayoutGroup>();
        if (group != null && group.isActiveAndEnabled) return; // don't fight layout-driven geometry
        candidates.Add(new Target
        {
            rect = target, anchorMin = target.anchorMin, anchorMax = target.anchorMax,
            position = target.anchoredPosition, size = target.sizeDelta
        });
    }

    private void OnEnable()
    {
        Refresh();
    }

    private void LateUpdate()
    {
        Refresh();
    }

    private void Refresh()
    {
        if (!IosSafeArea.TryScreen(out var normalized)) return;
        if (needsCapture) Capture();
        if (targets == null)
        {
            if (!warned)
            {
                warned = true;
                Debug.LogWarning("[IosSafeArea] HUD did not expose an eligible screen-space RectTransform; leaving the authored layout unchanged.");
            }
            return;
        }
        var safe = Screen.safeArea;
        foreach (var target in targets)
        {
            var rect = target.rect;
            var parent = rect == null ? null : rect.parent as RectTransform;
            var canvas = parent == null ? null : parent.GetComponentInParent<Canvas>();
            if (canvas == null || canvas.rootCanvas == null || canvas.rootCanvas.renderMode == RenderMode.WorldSpace) continue;
            var camera = canvas.rootCanvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.rootCanvas.worldCamera;
            if (canvas.rootCanvas.renderMode != RenderMode.ScreenSpaceOverlay && camera == null) continue;
            if (!RectTransformUtility.ScreenPointToLocalPointInRectangle(parent, safe.min, camera, out var min) ||
                !RectTransformUtility.ScreenPointToLocalPointInRectangle(parent, safe.max, camera, out var max)) continue;
            // If the existing parent is already inside the safe area, this becomes 0..1,
            // avoiding double insets.
            if (!IosSafeArea.TryParentBounds(parent.rect, min, max, out var inside)) continue;
            if (target.hasApplied && target.applied == inside) continue;
            rect.anchorMin = IosSafeArea.MapAnchor(inside, target.anchorMin);
            rect.anchorMax = IosSafeArea.MapAnchor(inside, target.anchorMax);
            rect.sizeDelta = target.size;
            rect.anchoredPosition = target.position;
            target.applied = inside;
            target.hasApplied = true;
        }
    }
}
