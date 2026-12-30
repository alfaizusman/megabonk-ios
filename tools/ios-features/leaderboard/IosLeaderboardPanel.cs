// Touch-friendly paginated leaderboard, attached to the existing menu flow.
// A dedicated canvas avoids modifying the recovered leaderboard prefab's layout.
using System;
using System.Globalization;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

internal sealed class IosLeaderboardPanel : MonoBehaviour
{
    private const int PageSize = 6;
    private static IosLeaderboardPanel visible;
    private MainMenu menu;
    private RectTransform safeRoot;
    private Rect lastSafe;
    private int width, height;
    private Font font;
    private bool weekly = true, moddedOnly;
    private int characterIndex, page;
    private string[] characters;
    private Text periodLabel, modeLabel, characterLabel, statusLabel, pageLabel;
    private Text[,] rows;
    private Button backButton, prevPage, nextPage;
    private IosLeaderboard.Entry[] entries;
    private GameObject previousSelection;
    private Coroutine request;
    private float lastRequest = -100f;

    internal static bool IsOpen => visible != null;

    internal static void Open(MainMenu menu)
    {
        if (Application.platform != RuntimePlatform.IPhonePlayer || menu == null ||
            menu.tabMenu == null || !menu.tabMenu.activeInHierarchy) return;
        if (visible != null) return;
        var root = new GameObject("Megabonk iOS rankings", typeof(RectTransform));
        var panel = root.AddComponent<IosLeaderboardPanel>();
        visible = panel;
        panel.menu = menu;
        panel.previousSelection = EventSystem.current != null ? EventSystem.current.currentSelectedGameObject : null;
        try { panel.Build(); Debug.Log("IOS_LEADERBOARD_PANEL_OPEN"); }
        catch (Exception e)
        {
            Debug.LogWarning("iOS leaderboard menu unavailable: " + e.GetType().Name);
            panel.CloseOverlay();
        }
    }

    private void Update()
    {
        if (menu == null || menu.tabMenu == null || !menu.tabMenu.activeInHierarchy)
        {
            CloseOverlay();
            return;
        }
        ApplySafeArea();
    }

    private void OnDestroy()
    {
        if (visible == this) visible = null;
    }

    private void CloseOverlay()
    {
        if (request != null) StopCoroutine(request);
        if (EventSystem.current != null && previousSelection != null && previousSelection.activeInHierarchy)
            EventSystem.current.SetSelectedGameObject(previousSelection);
        gameObject.SetActive(false);
        Destroy(gameObject);
        if (visible == this) visible = null;
    }

    private RectTransform RectChild(Transform parent, string name)
    {
        var child = new GameObject(name, typeof(RectTransform));
        var rect = (RectTransform)child.transform;
        rect.SetParent(parent, false);
        return rect;
    }

    private static void Stretch(RectTransform rect)
    {
        rect.anchorMin = Vector2.zero;
        rect.anchorMax = Vector2.one;
        rect.offsetMin = Vector2.zero;
        rect.offsetMax = Vector2.zero;
    }

    private void ApplySafeArea()
    {
        if (safeRoot == null || Screen.width <= 0 || Screen.height <= 0) return;
        Rect safe = Screen.safeArea;
        if (safe.width <= 0 || safe.height <= 0) safe = new Rect(0, 0, Screen.width, Screen.height);
        if (safe == lastSafe && width == Screen.width && height == Screen.height) return;
        lastSafe = safe;
        width = Screen.width;
        height = Screen.height;
        safeRoot.anchorMin = new Vector2(Mathf.Clamp01(safe.xMin / width), Mathf.Clamp01(safe.yMin / height));
        safeRoot.anchorMax = new Vector2(Mathf.Clamp01(safe.xMax / width), Mathf.Clamp01(safe.yMax / height));
        safeRoot.offsetMin = Vector2.zero;
        safeRoot.offsetMax = Vector2.zero;
    }

    private Text Label(Transform parent, string value, int size, TextAnchor alignment, float weight)
    {
        var rect = RectChild(parent, value);
        var layout = rect.gameObject.AddComponent<LayoutElement>();
        layout.flexibleWidth = weight;
        layout.minWidth = 0f;
        layout.preferredWidth = 0f;
        var label = rect.gameObject.AddComponent<Text>();
        label.font = font;
        label.fontSize = size;
        label.resizeTextForBestFit = true;
        label.resizeTextMinSize = 11;
        label.resizeTextMaxSize = size;
        label.alignment = alignment;
        label.color = new Color(0.94f, 0.96f, 0.98f);
        label.supportRichText = false;
        label.raycastTarget = false;
        label.horizontalOverflow = HorizontalWrapMode.Wrap;
        label.verticalOverflow = VerticalWrapMode.Truncate;
        label.text = value;
        return label;
    }

    private RectTransform Line(Transform parent, string name, float preferredHeight, float flexibleHeight = 0f)
    {
        var rect = RectChild(parent, name);
        var layout = rect.gameObject.AddComponent<LayoutElement>();
        layout.preferredHeight = preferredHeight;
        layout.flexibleHeight = flexibleHeight;
        layout.minHeight = 0;
        var group = rect.gameObject.AddComponent<HorizontalLayoutGroup>();
        group.spacing = 8;
        group.childControlWidth = true;
        group.childControlHeight = true;
        group.childForceExpandWidth = true;
        group.childForceExpandHeight = true;
        return rect;
    }

    private Button Control(Transform parent, string title, Action action, float weight, out Text label)
    {
        var rect = RectChild(parent, title);
        var layout = rect.gameObject.AddComponent<LayoutElement>();
        layout.flexibleWidth = weight;
        layout.preferredWidth = 0;
        var image = rect.gameObject.AddComponent<Image>();
        image.color = new Color(0.14f, 0.23f, 0.28f);
        var button = rect.gameObject.AddComponent<Button>();
        button.targetGraphic = image;
        var colors = button.colors;
        colors.highlightedColor = new Color(0.80f, 0.92f, 0.86f);
        colors.selectedColor = colors.highlightedColor;
        colors.pressedColor = new Color(0.67f, 0.80f, 0.74f);
        button.colors = colors;
        label = Label(rect, title, 21, TextAnchor.MiddleCenter, 1);
        Stretch(label.rectTransform);
        label.rectTransform.offsetMin = new Vector2(8, 4);
        label.rectTransform.offsetMax = new Vector2(-8, -4);
        button.onClick.AddListener(() => action());
        return button;
    }

    private void Build()
    {
        font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        if (font == null) throw new InvalidOperationException("Built-in UI font unavailable");
        characters = Enum.GetNames(typeof(ECharacter));
        moddedOnly = IosLeaderboard.LastSubmittedModded;
        var canvas = gameObject.AddComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        canvas.sortingOrder = 30000;
        var scaler = gameObject.AddComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1280, 720);
        scaler.matchWidthOrHeight = 0.5f;
        gameObject.AddComponent<GraphicRaycaster>();
        var shade = RectChild(transform, "Background");
        Stretch(shade);
        shade.gameObject.AddComponent<Image>().color = new Color(0.035f, 0.055f, 0.06f, 0.98f);

        safeRoot = RectChild(transform, "Safe area");
        Stretch(safeRoot);
        var content = RectChild(safeRoot, "Content");
        content.anchorMin = new Vector2(0.025f, 0.025f);
        content.anchorMax = new Vector2(0.975f, 0.975f);
        content.offsetMin = Vector2.zero;
        content.offsetMax = Vector2.zero;
        var stack = content.gameObject.AddComponent<VerticalLayoutGroup>();
        stack.spacing = 5;
        stack.childControlWidth = true;
        stack.childControlHeight = true;
        stack.childForceExpandWidth = true;
        stack.childForceExpandHeight = false;

        var title = Line(content, "Header", 49);
        Label(title, "MEGABONK iOS  /  COMMUNITY RANKINGS", 29, TextAnchor.MiddleLeft, 5);
        Text unused;
        backButton = Control(title, "Back", () => CloseOverlay(), 1, out unused);

        var filters = Line(content, "Filters", 47);
        Control(filters, "Weekly", () => { weekly = !weekly; Refresh(); }, 1, out periodLabel);
        Control(filters, "Normal runs", () => { moddedOnly = !moddedOnly; Refresh(); }, 1.3f, out modeLabel);
        Control(filters, "<", () => { CycleCharacter(-1); }, 0.4f, out unused);
        characterLabel = Label(filters, "All characters", 21, TextAnchor.MiddleCenter, 1.65f);
        Control(filters, ">", () => { CycleCharacter(1); }, 0.4f, out unused);
        Control(filters, "Refresh", Refresh, 1, out unused);

        var notices = Line(content, "Status", 26);
        statusLabel = Label(notices, "Community scores are not verified.", 18, TextAnchor.MiddleLeft, 1);

        var heading = Line(content, "Columns", 31);
        string[] headers = { "Rank", "Player", "Character", "Kills", "Level", "Time" };
        float[] weights = { 0.65f, 2.5f, 1.65f, 1.35f, 0.8f, 1.15f };
        for (int col = 0; col < headers.Length; col++)
            Label(heading, headers[col], 19, TextAnchor.MiddleCenter, weights[col]);

        rows = new Text[PageSize, headers.Length];
        for (int i = 0; i < PageSize; i++)
        {
            var line = Line(content, "Rank row " + i, 35, 1);
            var bg = line.gameObject.AddComponent<Image>();
            bg.color = i % 2 == 0 ? new Color(0.085f, 0.13f, 0.15f) : new Color(0.055f, 0.095f, 0.12f);
            bg.raycastTarget = false;
            for (int col = 0; col < headers.Length; col++)
            {
                rows[i, col] = Label(line, "", 21, col == 1 ? TextAnchor.MiddleLeft : TextAnchor.MiddleCenter, weights[col]);
                rows[i, col].GetComponent<LayoutElement>().preferredWidth = 0;
            }
        }

        var nav = Line(content, "Pages", 47);
        prevPage = Control(nav, "Previous", () => { if (page > 0) { page--; RenderRows(); } }, 1, out unused);
        pageLabel = Label(nav, "0 / 0", 20, TextAnchor.MiddleCenter, 2);
        nextPage = Control(nav, "Next", () => { if (entries != null && (page + 1) * PageSize < entries.Length) { page++; RenderRows(); } }, 1, out unused);

        ApplySafeArea();
        if (EventSystem.current != null)
        {
            EventSystem.current.SetSelectedGameObject(backButton.gameObject);
        }
        Refresh();
    }

    private void CycleCharacter(int direction)
    {
        int count = characters.Length + 1;
        characterIndex = (characterIndex + direction + count) % count;
        Refresh();
    }

    private void Refresh()
    {
        periodLabel.text = weekly ? "Weekly" : "All-time";
        modeLabel.text = moddedOnly ? "Modded runs" : "Normal runs";
        string character = characterIndex == 0 ? "" : characters[characterIndex - 1];
        characterLabel.text = characterIndex == 0 ? "All characters" : character;
        if (request != null) StopCoroutine(request);
        entries = null;
        page = 0;
        RenderRows();
        statusLabel.text = "Loading community rankings…";
        request = StartCoroutine(FetchAfterThrottle(character));
    }

    private System.Collections.IEnumerator FetchAfterThrottle(string character)
    {
        // Coalesce rapid filter changes; no polling while the screen is hidden.
        float gap = Time.realtimeSinceStartup - lastRequest;
        if (gap < 0.4f) yield return new WaitForSecondsRealtime(0.4f - gap);
        lastRequest = Time.realtimeSinceStartup;
        yield return IosLeaderboard.Fetch(weekly, moddedOnly, character, (result, error) =>
        {
            entries = result;
            statusLabel.text = !string.IsNullOrEmpty(error) ? error :
                entries.Length == 0 ? "No scores yet" : "Community scores are not cheat-verified.";
            RenderRows();
        });
        request = null;
    }

    private static string Display(string value, int limit)
    {
        if (string.IsNullOrEmpty(value)) return "—";
        string text = value.Replace("\r", "").Replace("\n", "").Replace("\t", " ");
        return text.Length <= limit ? text : text.Substring(0, limit);
    }

    private static string Duration(int seconds)
    {
        seconds = Mathf.Clamp(seconds, 0, 259200);
        return (seconds / 3600).ToString(CultureInfo.InvariantCulture) + ":" +
            ((seconds / 60) % 60).ToString("00") + ":" + (seconds % 60).ToString("00");
    }

    private void RenderRows()
    {
        int count = entries == null ? 0 : entries.Length;
        for (int row = 0; row < PageSize; row++)
        {
            int idx = page * PageSize + row;
            var entry = idx < count ? entries[idx] : null;
            string[] values = entry == null ? new string[6] : new[]
            {
                entry.rank.ToString(), Display(entry.playerName, 24), Display(entry.character, 24),
                entry.kills.ToString("N0"), entry.level.ToString(), Duration(entry.durationSeconds)
            };
            for (int col = 0; col < values.Length; col++) rows[row, col].text = values[col] ?? "";
        }
        int pages = (count + PageSize - 1) / PageSize;
        pageLabel.text = pages == 0 ? "0 / 0" : (page + 1) + " / " + pages;
        prevPage.interactable = page > 0;
        nextPage.interactable = page + 1 < pages;
    }
}

// The recovered preview is a Steam-only widget with no usable iOS click
// handler. Replace it with an independent, safe-area-aware menu shortcut.
// Keep the Unity scene and original gameplay unchanged.
internal sealed class IosLeaderboardEntryPoint : MonoBehaviour
{
    private MainMenu menu;
    private RectTransform safeRoot;
    private GameObject buttonObject;
    private Rect lastSafe;
    private int width, height;

    internal static void Install(MainMenu menu)
    {
        if (Application.platform != RuntimePlatform.IPhonePlayer || menu == null ||
            menu.tabMenu == null) return;
        var root = new GameObject("iOS Community Leaderboard Entry", typeof(RectTransform));
        var entry = root.AddComponent<IosLeaderboardEntryPoint>();
        entry.menu = menu;
        try
        {
            entry.Build();
            Debug.Log("IOS_LEADERBOARD_ENTRY_READY");
        }
        catch (Exception e)
        {
            Debug.LogWarning("iOS leaderboard entry unavailable: " + e.GetType().Name);
            Destroy(root);
        }
    }

    private void Build()
    {
        Font font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        if (font == null) throw new InvalidOperationException("Built-in UI font unavailable");
        var canvas = gameObject.AddComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        canvas.sortingOrder = 29990;
        var scaler = gameObject.AddComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1280, 720);
        scaler.matchWidthOrHeight = 0.5f;
        gameObject.AddComponent<GraphicRaycaster>();

        safeRoot = (RectTransform)new GameObject("Safe area", typeof(RectTransform)).transform;
        safeRoot.SetParent(transform, false);
        safeRoot.anchorMin = Vector2.zero;
        safeRoot.anchorMax = Vector2.one;
        safeRoot.offsetMin = safeRoot.offsetMax = Vector2.zero;
        var rect = (RectTransform)new GameObject("Community Rankings", typeof(RectTransform)).transform;
        rect.SetParent(safeRoot, false);
        rect.anchorMin = rect.anchorMax = new Vector2(1f, 0.55f);
        rect.pivot = new Vector2(1f, 0.5f);
        rect.anchoredPosition = new Vector2(-20f, 0f);
        rect.sizeDelta = new Vector2(240f, 80f);
        buttonObject = rect.gameObject;
        var bg = buttonObject.AddComponent<Image>();
        bg.color = new Color(0.10f, 0.18f, 0.18f, 0.97f);
        var button = buttonObject.AddComponent<Button>();
        button.targetGraphic = bg;
        var colors = button.colors;
        colors.highlightedColor = new Color(0.80f, 0.92f, 0.86f);
        colors.selectedColor = colors.highlightedColor;
        button.colors = colors;
        button.onClick.AddListener(() => IosLeaderboardPanel.Open(menu));

        var labelRect = (RectTransform)new GameObject("Rankings label", typeof(RectTransform)).transform;
        labelRect.SetParent(rect, false);
        labelRect.anchorMin = Vector2.zero;
        labelRect.anchorMax = Vector2.one;
        labelRect.offsetMin = new Vector2(10f, 8f);
        labelRect.offsetMax = new Vector2(-10f, -8f);
        var label = labelRect.gameObject.AddComponent<Text>();
        label.font = font;
        label.fontSize = 24;
        label.resizeTextForBestFit = true;
        label.resizeTextMinSize = 14;
        label.resizeTextMaxSize = 24;
        label.alignment = TextAnchor.MiddleCenter;
        label.color = Color.white;
        label.raycastTarget = false;
        label.text = "LEADERBOARDS\nCommunity rankings";
        Update();
    }

    private void Update()
    {
        if (menu == null) { Destroy(gameObject); return; }
        if (buttonObject != null)
        {
            bool show = menu.tabMenu != null && menu.tabMenu.activeInHierarchy &&
                        !IosLeaderboardPanel.IsOpen;
            if (buttonObject.activeSelf != show) buttonObject.SetActive(show);
        }
        if (safeRoot == null || Screen.width <= 0 || Screen.height <= 0) return;
        Rect safe = Screen.safeArea;
        if (safe.width <= 0 || safe.height <= 0) safe = new Rect(0, 0, Screen.width, Screen.height);
        if (safe == lastSafe && width == Screen.width && height == Screen.height) return;
        lastSafe = safe;
        width = Screen.width;
        height = Screen.height;
        safeRoot.anchorMin = new Vector2(Mathf.Clamp01(safe.xMin / width), Mathf.Clamp01(safe.yMin / height));
        safeRoot.anchorMax = new Vector2(Mathf.Clamp01(safe.xMax / width), Mathf.Clamp01(safe.yMax / height));
        safeRoot.offsetMin = safeRoot.offsetMax = Vector2.zero;
    }
}
