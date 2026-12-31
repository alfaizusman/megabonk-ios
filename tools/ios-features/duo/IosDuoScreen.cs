using UnityEngine;
using UnityEngine.UI;
#if UNITY_IOS && !UNITY_EDITOR
using System.Runtime.InteropServices;
#endif

// Reacts to iPhone Duo folding and unfolding while the game is running.
internal sealed class IosDuoScreen : MonoBehaviour
{
    private const float SettleSeconds = .15f;

    // The inner display is 2670x1878 and the outer one 2034x1398. Regular
    // iPhones are far wider, so they never match.
    internal static bool IsInner(int width, int height)
    {
        int longSide = Mathf.Max(width, height), shortSide = Mathf.Min(width, height);
        return shortSide >= 1600 && longSide < shortSide * 1.6f;
    }

#if UNITY_IOS && !UNITY_EDITOR
    [DllImport("__Internal")] private static extern int MegabonkViewPixelSize(out int width, out int height);

    internal static bool TryViewSize(out Vector2Int size)
    {
        bool valid = MegabonkViewPixelSize(out int width, out int height) != 0 && width > 0 && height > 0;
        size = valid ? new Vector2Int(Mathf.Max(width, height), Mathf.Min(width, height)) : Vector2Int.zero;
        return valid;
    }

    internal static bool Inner => TryViewSize(out var size) && IsInner(size.x, size.y);

    private Vector2Int applied, pending;
    private float pendingSince;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    private static void Install()
    {
        var host = new GameObject("iPhone Duo screen");
        DontDestroyOnLoad(host);
        host.AddComponent<IosDuoScreen>();
    }

    private void Update()
    {
        if (!TryViewSize(out var size)) return;
        if (applied == Vector2Int.zero) { applied = pending = size; return; }
        if (size != pending)
        {
            pending = size;
            pendingSince = Time.unscaledTime;
            if (size != applied) PauseRun();
        }
        if (pending == applied || Time.unscaledTime - pendingSince < SettleSeconds) return;
        Debug.Log($"[IosDuo] Screen changed: {applied.x}x{applied.y} -> {pending.x}x{pending.y}");
        applied = pending;
        IosMobileVideo.ScreenChanged();
        RebuildDeathView();
    }

    private static void PauseRun()
    {
        // Pause() itself ignores menus, cutscenes, level-ups and finished runs.
        var handler = FindObjectOfType<PauseHandler>();
        if (handler != null && handler.pauseUi != null) handler.pauseUi.Pause();
    }

    private static void RebuildDeathView()
    {
        var view = PlayerCamera.Instance;
        if (view == null || view.deathCamera == null || view.deathRenderTexture == null) return;
        var old = view.deathRenderTexture;
        var target = IosMobileVideo.CurrentSize;
        if (target.x <= 0 || target.y <= 0 || (old.width == target.x && old.height == target.y)) return;
        var next = new RenderTexture(target.x, target.y, 24, RenderTextureFormat.ARGB32)
            { useMipMap = false, autoGenerateMips = false };
        view.deathRenderTexture = next;
        view.deathCamera.targetTexture = next;
        foreach (var image in FindObjectsOfType<RawImage>(true))
            if (image.texture == old) image.texture = next;
        old.Release();
        Destroy(old);
    }
#else
    internal static bool Inner => false;
#endif
}
