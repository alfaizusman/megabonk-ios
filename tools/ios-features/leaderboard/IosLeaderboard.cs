// Dedicated iOS community leaderboard. No dependency on Steam or OpenBonk servers.
using System;
using System.Collections;
using System.IO;
using System.Text;
using Assets.Scripts.Actors.Player;
using Assets.Scripts.Saves___Serialization.Progression.Stats;
using Assets.Scripts.Utility;
using UnityEngine;
using UnityEngine.Networking;

internal sealed class IosLeaderboard : MonoBehaviour
{
    private const string PlayerIdKey = "megabonk.ios.leaderboard.player-id";
    private const int MaxResponse = 256 * 1024;
    private string runId;
    private string runName;
    private string runCharacter;
    private bool modded;

    internal static bool Configured => !string.IsNullOrEmpty(IosLeaderboardConfig.Endpoint);
    internal const int MaxEntries = 50;
    internal static bool LastSubmittedModded { get; private set; }

    [Serializable, UnityEngine.Scripting.Preserve]
    internal sealed class Settings
    {
        public bool enabled;
        public string playerName;
    }

    [Serializable, UnityEngine.Scripting.Preserve]
    internal sealed class Score
    {
        public string runId, playerId, playerName, character, gameVersion;
        public int kills, level, durationSeconds;
        public bool modded;
    }

    [Serializable, UnityEngine.Scripting.Preserve]
    internal sealed class Entry
    {
        public int rank, kills, level, durationSeconds;
        public string playerName, character, gameVersion;
        public bool modded;
    }

    [Serializable, UnityEngine.Scripting.Preserve]
    internal sealed class Response { public Entry[] entries; }

    internal static bool ValidName(string value)
    {
        if (string.IsNullOrEmpty(value) || value.Length > 24 || value != value.Trim()) return false;
        bool hasLetterOrDigit = false;
        foreach (char c in value)
        {
            bool letterOrDigit = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9');
            if (letterOrDigit) hasLetterOrDigit = true;
            else if (c != ' ' && c != '_' && c != '.' && c != '-') return false;
        }
        return hasLetterOrDigit;
    }

    private static Settings ReadSettings()
    {
        try
        {
            string path = Path.Combine(Application.persistentDataPath, "MegabonkIOS", "leaderboard-settings.json");
            if (!File.Exists(path) || new FileInfo(path).Length > 4096) return null;
            var settings = JsonUtility.FromJson<Settings>(File.ReadAllText(path));
            if (settings == null || !settings.enabled || !ValidName(settings.playerName)) return null;
            return settings;
        }
        catch { return null; } // Missing or malformed settings are opt-out.
    }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
    private static void Install()
    {
        if (Application.platform != RuntimePlatform.IPhonePlayer || !Configured) return;
        var obj = new GameObject("Megabonk iOS community leaderboard");
        DontDestroyOnLoad(obj);
        obj.AddComponent<IosLeaderboard>();
    }

    private void Awake()
    {
        GameManager.A_RunStarted += OnRunStarted;
        GameManager.A_GameOver += OnGameOver;
    }

    private void OnDestroy()
    {
        GameManager.A_RunStarted -= OnRunStarted;
        GameManager.A_GameOver -= OnGameOver;
    }

    private void OnRunStarted()
    {
        runId = null;
        runName = null;
        runCharacter = null;
        modded = false;
        try
        {
            var settings = ReadSettings();
            var character = CharacterMenu.selectedCharacter;
            if (settings == null || !Enum.IsDefined(typeof(ECharacter), character)) return;
            runId = Guid.NewGuid().ToString("N");
            runName = settings.playerName;
            runCharacter = character.ToString();
            DetectMod();
        }
        catch { runId = null; }
    }

    private void Update()
    {
        if (runId != null) DetectMod();
    }

    private void DetectMod()
    {
        var player = MyPlayer.Instance;
        if (player != null && player.playerRenderer != null &&
            player.playerRenderer.IosLeaderboardHasVisualMod) modded = true;
    }

    private void OnGameOver()
    {
        // Consume before any work; a duplicate event must never submit twice.
        if (runId == null) return;
        string finishedRun = runId;
        runId = null;
        try
        {
            var settings = ReadSettings();
            if (settings == null || settings.playerName != runName || !Configured) return;
            var player = MyPlayer.Instance;
            if (player == null || player.inventory == null || player.inventory.playerXp == null ||
                player.character.ToString() != runCharacter) return;
            DetectMod();
            int kills = RunStats.GetStat(EMyStat.kills);
            int level = player.inventory.GetCharacterLevel();
            float seconds = MyTime.runTimer; // cumulative game time, not menu/paused wall clock
            if (kills <= 0 || level < 0 || float.IsNaN(seconds) || float.IsInfinity(seconds) ||
                seconds <= 0f || seconds > 259200f) return;
            var score = new Score
            {
                runId = finishedRun, playerId = GetOrCreateId(), playerName = runName,
                character = runCharacter, modded = modded, gameVersion = IosLeaderboardConfig.GameVersion,
                kills = kills, level = level, durationSeconds = Mathf.Max(1, Mathf.RoundToInt(seconds))
            };
            StartCoroutine(SendScore(score));
        }
        catch { Debug.LogWarning("iOS leaderboard: score not submitted"); }
    }

    private static string GetOrCreateId()
    {
        string stored = PlayerPrefs.GetString(PlayerIdKey, "");
        Guid guid;
        if (Guid.TryParseExact(stored, "N", out guid)) return stored;
        string id = Guid.NewGuid().ToString("N");
        PlayerPrefs.SetString(PlayerIdKey, id);
        PlayerPrefs.Save();
        return id;
    }

    private IEnumerator SendScore(Score score)
    {
        // Recheck consent before touching the network. No persisted queue, no startup upload.
        var settings = ReadSettings();
        if (settings == null || settings.playerName != score.playerName || !Configured) yield break;
        using (var request = new UnityWebRequest(IosLeaderboardConfig.Endpoint + "/api/v1/score", "POST"))
        {
            request.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(JsonUtility.ToJson(score)));
            request.downloadHandler = new DownloadHandlerBuffer();
            request.SetRequestHeader("Content-Type", "application/json");
            request.timeout = 10;
            request.redirectLimit = 0;
            yield return request.SendWebRequest();
            if (request.result != UnityWebRequest.Result.Success)
                Debug.LogWarning("iOS leaderboard: score upload unavailable (HTTP " + request.responseCode + ", no retry)");
            else
            {
                LastSubmittedModded = score.modded;
                Debug.Log("IOS_LEADERBOARD_SCORE_ACCEPTED: modded=" + score.modded);
            }
        }
    }

    internal static IEnumerator Fetch(bool weekly, bool moddedOnly, string character, Action<Entry[], string> complete)
    {
        if (!Configured)
        {
            complete(null, "Leaderboard server not configured");
            yield break;
        }
        string url = IosLeaderboardConfig.Endpoint + "/api/v1/leaderboard?period=" +
            (weekly ? "weekly" : "all") + "&modded=" + (moddedOnly ? "1" : "0") + "&limit=" + MaxEntries;
        if (!string.IsNullOrEmpty(character)) url += "&character=" + UnityWebRequest.EscapeURL(character);
        using (var request = UnityWebRequest.Get(url))
        {
            request.timeout = 10;
            request.redirectLimit = 0;
            yield return request.SendWebRequest();
            if (request.result != UnityWebRequest.Result.Success || request.downloadedBytes > MaxResponse)
            {
                complete(null, "Leaderboard unavailable — try again");
                yield break;
            }
            Response response = null;
            try { response = JsonUtility.FromJson<Response>(request.downloadHandler.text); }
            catch { }
            if (response == null || response.entries == null || response.entries.Length > MaxEntries)
            {
                complete(null, "Leaderboard response unavailable");
                yield break;
            }
            complete(response.entries, "");
        }
    }
}
