using System;
using System.IO;
using System.Collections.Generic;
using System.Text;
using System.Globalization;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Assets.Scripts.Saves___Serialization.SaveFiles;
using UnityEngine;

// This is only an iOS launcher backup bridge, not an alternate save writer.
public static class IosProgressBackup
{
    private const int MaxSave = 8 * 1024 * 1024;
    private const int MaxBackup = 24 * 1024 * 1024;
    private const int MaxSnapshot = 48 * 1024 * 1024;
    private const string Format = "megabonk-ios-progress-v1";
    private static readonly string[] Names = { "progression.json", "stats.json" };
    private static string RootPath =>
#if UNITY_EDITOR
        testRoot ?? Application.persistentDataPath;
    private static string testRoot;
#else
        Application.persistentDataPath;
#endif
    private static string Settings => Path.Combine(RootPath, "MegabonkIOS");
    private static string Pending => Path.Combine(Settings, "pending-progress-restore.json");
    private static string Active => Path.Combine(Settings, "active-profile.json");
    private static string Status => Path.Combine(Settings, "restore-status.txt");
    private static string History => Path.Combine(Settings, "RestoreHistory");
    private static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);

    // Only fixed filenames and a decimal Steam/local ID from SaveManager are used.
    private static string Profile(string folder)
    {
        string expectedParent = Path.Combine(RootPath, "Saves", "CloudDir");
        string full = Path.GetFullPath(folder);
        if (!String.Equals(Path.GetDirectoryName(full), Path.GetFullPath(expectedParent), StringComparison.Ordinal))
            throw new InvalidDataException("Unexpected save directory.");
        string profile = Path.GetFileName(full);
        if (!UInt64.TryParse(profile, NumberStyles.None, CultureInfo.InvariantCulture, out ulong parsed) ||
            profile != parsed.ToString(CultureInfo.InvariantCulture))
            throw new InvalidDataException("Unexpected profile identifier.");
        CheckPath(full);
        return profile;
    }

    private static void CheckPath(string path)
    {
        string full = Path.GetFullPath(path);
        string root = Path.GetFullPath(RootPath).TrimEnd(Path.DirectorySeparatorChar);
        if (!String.Equals(full, root, StringComparison.Ordinal) &&
            !full.StartsWith(root + Path.DirectorySeparatorChar, StringComparison.Ordinal))
            throw new InvalidDataException("File is outside the save directory.");
        while (!String.Equals(full, root, StringComparison.Ordinal))
        {
            try
            {
                if ((File.GetAttributes(full) & FileAttributes.ReparsePoint) != 0)
                    throw new InvalidDataException("Unexpected linked file.");
            }
            catch (FileNotFoundException) { }
            catch (DirectoryNotFoundException) { }
            full = Path.GetDirectoryName(full);
        }
    }

    private static void EnsureFolder(string path)
    {
        CheckPath(path);
        Directory.CreateDirectory(path);
        CheckPath(path);
    }

    private static byte[] ReadBounded(string path, int max)
    {
        CheckPath(path);
        using (var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            if (stream.Length <= 0 || stream.Length > max) throw new InvalidDataException("File size is outside backup limits.");
            var data = new byte[(int)stream.Length];
            int pos = 0;
            while (pos < data.Length)
            {
                int n = stream.Read(data, pos, data.Length - pos);
                if (n == 0) throw new EndOfStreamException();
                pos += n;
            }
            if (stream.ReadByte() != -1) throw new InvalidDataException("File changed while reading.");
            return data;
        }
    }

    private static void AtomicWrite(string path, byte[] data)
    {
        CheckPath(path);
        string temp = path + ".launcher-" + Guid.NewGuid().ToString("N") + ".tmp";
        CheckPath(temp);
        try
        {
            using (var f = new FileStream(temp, FileMode.CreateNew, FileAccess.Write))
            { f.Write(data, 0, data.Length); f.Flush(true); }
            if (File.Exists(path)) File.Replace(temp, path, null);
            else File.Move(temp, path);
        }
        finally { if (File.Exists(temp)) File.Delete(temp); }
    }

    private static void WriteStatus(string value)
    {
        try { EnsureFolder(Settings); AtomicWrite(Status, Utf8.GetBytes(value)); }
        catch (Exception) { Debug.LogWarning("[IosProgressBackup] Could not record restore status."); }
    }

    internal static void ClearActiveProfile()
    {
        try { CheckPath(Active); if (File.Exists(Active)) File.Delete(Active); }
        catch (Exception) { Debug.LogWarning("[IosProgressBackup] Could not clear backup profile marker."); }
    }

    internal static void MarkLoadedProfile(string folder, bool statsBackup, bool progressionBackup)
    {
        try
        {
            string profile = Profile(folder);
            EnsureFolder(Settings);
            var marker = new JObject { ["profile"] = profile, ["statsBackup"] = statsBackup, ["progressionBackup"] = progressionBackup };
            byte[] data = Utf8.GetBytes(marker.ToString(Formatting.None));
            if (File.Exists(Active))
            {
                try { if (Utf8.GetString(ReadBounded(Active, 2048)) == Utf8.GetString(data)) return; }
                catch (Exception) { }
            }
            AtomicWrite(Active, data);
        }
        catch (Exception) { Debug.LogWarning("[IosProgressBackup] Could not record loaded profile."); }
    }

    private static JObject ParseObject(byte[] data)
    {
        return JObject.Parse(Utf8.GetString(data), new JsonLoadSettings
        { DuplicatePropertyNameHandling = DuplicatePropertyNameHandling.Error });
    }

    private static byte[] Decode(JToken token)
    {
        if (token == null || token.Type != JTokenType.String) throw new InvalidDataException("Invalid backup payload.");
        string value = (string)token;
        if (value.Length > MaxSave * 4 / 3 + 8) throw new InvalidDataException("Backup payload too large.");
        byte[] bytes = Convert.FromBase64String(value);
        if (bytes.Length == 0 || bytes.Length > MaxSave) throw new InvalidDataException("Backup payload outside limits.");
        return bytes;
    }

    private static Dictionary<string,byte[]> ParseBackup(JObject wrapper)
    {
        if (wrapper == null || wrapper.Count != 2 || (string)wrapper["format"] != Format ||
            !(wrapper["files"] is JObject files) || files.Count != Names.Length)
            throw new InvalidDataException("Invalid backup format.");
        var result = new Dictionary<string,byte[]>(StringComparer.Ordinal);
        foreach (string name in Names)
        {
            byte[] bytes = Decode(files[name]);
            // Validate with the actual pinned save decoder and typed data model, before touching files.
            string json = SimpleEncryptor.Decrypt(Utf8.GetString(bytes).TrimStart('\uFEFF').Trim());
            if (String.IsNullOrWhiteSpace(json)) throw new InvalidDataException("Empty save.");
            JObject.Parse(json);
            if (name == "progression.json")
            {
                var progression = JsonConvert.DeserializeObject<ProgressionSaveFile>(json);
                if (progression == null || progression.shopItems == null || progression.characterProgression == null || progression.menuMeta == null)
                    throw new InvalidDataException("Invalid progression.");
            }
            else
            {
                var stats = JsonConvert.DeserializeObject<StatsSaveFile>(json);
                if (stats == null || stats.stats == null || stats.enemyLogs == null || stats.times == null)
                    throw new InvalidDataException("Invalid statistics.");
            }
            result.Add(name, bytes);
        }
        return result;
    }

    private static IEnumerable<string> TargetNames()
    {
        foreach (string name in Names) { yield return name; yield return name + ".bak"; }
    }

    private static void CreateSnapshot(string path, string folder, string profile)
    {
        // A complete snapshot is committed atomically before the first save replacement.
        var originals = new JObject();
        foreach (string name in TargetNames())
        {
            string target = Path.Combine(folder, name);
            CheckPath(target);
            originals.Add(name, File.Exists(target) ? new JValue(Convert.ToBase64String(ReadBounded(target, MaxSave))) : JValue.CreateNull());
        }
        byte[] data = Utf8.GetBytes(new JObject { ["profile"] = profile, ["originals"] = originals }.ToString(Formatting.None));
        if (data.Length > MaxSnapshot) throw new InvalidDataException("Current save backup is too large.");
        AtomicWrite(path, data);
    }

    private static Dictionary<string,byte[]> ReadSnapshot(string path, string profile)
    {
        var root = ParseObject(ReadBounded(path, MaxSnapshot));
        if (root.Count != 2 || (string)root["profile"] != profile ||
            !(root["originals"] is JObject files) || files.Count != Names.Length * 2)
            throw new InvalidDataException("Invalid pre-restore backup.");
        var result = new Dictionary<string,byte[]>(StringComparer.Ordinal);
        foreach (string name in TargetNames())
        {
            JToken token = files[name];
            if (token == null) throw new InvalidDataException("Missing original save entry.");
            result.Add(name, token.Type == JTokenType.Null ? null : Decode(token));
        }
        return result;
    }

    // In addition to raw transactional rollback bytes, keep a normal importable backup
    // of the old profile when both original saves are readable. Never delete the snapshot.
    private static void KeepImportableOriginal(Dictionary<string,byte[]> data, string id)
    {
        try
        {
            string path = Path.Combine(History, "before-" + id + "-progress-backup.json");
            CheckPath(path);
            if (File.Exists(path)) return;
            var files = new JObject();
            foreach (string name in Names)
            {
                byte[] old = data[name] ?? data[name + ".bak"];
                if (old == null) return; // new profile, no existing pair
                files.Add(name, Convert.ToBase64String(old));
            }
            var backup = new JObject { ["format"] = Format, ["files"] = files };
            ParseBackup(backup);
            AtomicWrite(path, Utf8.GetBytes(backup.ToString(Formatting.None)));
        }
        catch (Exception) { Debug.LogWarning("[IosProgressBackup] Previous raw save snapshot retained."); }
    }

    private static void RestoreSnapshot(Dictionary<string,byte[]> data, string folder)
    {
        foreach (string name in TargetNames())
        {
            string path = Path.Combine(folder, name);
            CheckPath(path);
            if (data[name] == null)
            { if (File.Exists(path)) File.Delete(path); }
            else AtomicWrite(path, data[name]);
        }
    }

    private static bool Quarantine(string name)
    {
        try
        {
            EnsureFolder(History);
            string destination = Path.Combine(History, name + "-" + Guid.NewGuid().ToString("N") + ".json");
            CheckPath(Pending); CheckPath(destination);
            File.Move(Pending, destination);
            return true;
        }
        catch (Exception) { return false; }
    }

    internal static void PreparePendingRestore(string folder)
    {
        CheckPath(Pending);
        if (!File.Exists(Pending)) return;
        string profile = Profile(folder);
        Dictionary<string,byte[]> replacement;
        string id;
        try
        {
            JObject staged = ParseObject(ReadBounded(Pending, MaxBackup));
            if (staged.Count != 2 || !Guid.TryParse((string)staged["transaction"], out Guid transaction))
                throw new InvalidDataException("Missing restore transaction.");
            id = transaction.ToString("N");
            replacement = ParseBackup(staged["backup"] as JObject);
        }
        catch (Exception)
        {
            if (Quarantine("rejected")) WriteStatus("rejected");
            Debug.LogWarning("[IosProgressBackup] Invalid backup rejected before save load.");
            return;
        }

        string snapshot = Path.Combine(History, "before-" + id + ".json");
        Dictionary<string,byte[]> originals;
        try
        {
            EnsureFolder(History);
            CheckPath(snapshot);
            // Interrupted restoration reuses its original pre-write snapshot on next boot.
            if (!File.Exists(snapshot)) CreateSnapshot(snapshot, folder, profile);
            originals = ReadSnapshot(snapshot, profile);
            KeepImportableOriginal(originals, id);
        }
        catch (Exception)
        {
            // No live writes occur unless a readable pre-restore snapshot exists.
            // If a previous interrupted transaction has a damaged snapshot, don't load possibly mixed saves.
            if (File.Exists(snapshot)) throw new InvalidDataException("Pre-restore backup is unreadable; progress was not loaded.");
            if (Quarantine("rejected")) WriteStatus("rejected");
            Debug.LogWarning("[IosProgressBackup] Restore rejected because current progress could not be backed up.");
            return;
        }

        try
        {
            foreach (string name in Names)
            {
                // Keep recovery fallback consistent; all old .bak bytes are retained in snapshot.
                AtomicWrite(Path.Combine(folder, name + ".bak"), replacement[name]);
                AtomicWrite(Path.Combine(folder, name), replacement[name]);
            }
            string applied = Path.Combine(History, "applied-" + id + ".json");
            CheckPath(applied);
            File.Move(Pending, applied); // commit, so a successful restore cannot reapply on a later boot
        }
        catch (Exception)
        {
            try { RestoreSnapshot(originals, folder); }
            catch (Exception) { throw new InvalidDataException("Restore interrupted and rollback could not finish. Existing backup was retained."); }
            if (Quarantine("rejected")) WriteStatus("rejected");
            Debug.LogWarning("[IosProgressBackup] Restore failed and original files were restored.");
            return;
        }
        WriteStatus("restored");
        Debug.Log("[IosProgressBackup] Progress restore applied before save load.");
    }

#if UNITY_EDITOR
    // Exercise the actual decoder, transaction and profile marker only in an isolated
    // synthetic directory. Never open a real profile or use real game payloads.
    public static void RunEditorCheck()
    {
        try { VerifyEditorCheck(); UnityEditor.EditorApplication.Exit(0); }
        catch (Exception e) { Debug.LogError("IOS_LAUNCHER_BACKUP_TEST_FAILED: " + e); UnityEditor.EditorApplication.Exit(1); }
    }

    // Called by the existing build entry point as well; throw on failure but
    // never exit the editor before exporting the IPA.
    public static void VerifyEditorCheck()
    {
        string root = Path.Combine(Path.GetTempPath(), "megabonk-launcher-test-" + Guid.NewGuid().ToString("N"));
        testRoot = root;
        try
        {
            string profile = Path.Combine(root, "Saves", "CloudDir", "0");
            EnsureFolder(profile); EnsureFolder(Settings);
            byte[] old = Utf8.GetBytes(SimpleEncryptor.Encrypt("{}"));
            byte[] newer = Utf8.GetBytes(SimpleEncryptor.Encrypt("{\"syntheticLauncherCheck\":true}"));
            foreach (string name in TargetNames()) AtomicWrite(Path.Combine(profile, name), old);
            MarkLoadedProfile(profile, true, false);
            var marker = ParseObject(ReadBounded(Active, 2048));
            if ((string)marker["profile"] != "0" || !(bool)marker["statsBackup"] || (bool)marker["progressionBackup"])
                throw new InvalidDataException("Incorrect active profile marker.");
            ClearActiveProfile();
            if (File.Exists(Active)) throw new InvalidDataException("Marker was not cleared.");
            AtomicWrite(Pending, Utf8.GetBytes("{\"bad\":true}"));
            PreparePendingRestore(profile);
            if (File.Exists(Pending) || File.ReadAllText(Status) != "rejected" ||
                Convert.ToBase64String(ReadBounded(Path.Combine(profile, Names[0]), MaxSave)) != Convert.ToBase64String(old))
                throw new InvalidDataException("Invalid backup changed progress.");
            Guid transaction = Guid.NewGuid();
            var files = new JObject();
            foreach (string name in Names) files.Add(name, Convert.ToBase64String(newer));
            var staged = new JObject { ["transaction"] = transaction.ToString(), ["backup"] = new JObject { ["format"] = Format, ["files"] = files } };
            AtomicWrite(Pending, Utf8.GetBytes(staged.ToString(Formatting.None)));
            EnsureFolder(History);
            string snapshot = Path.Combine(History, "before-" + transaction.ToString("N") + ".json");
            CreateSnapshot(snapshot, profile, "0");
            // Simulate an interruption after only one replacement; retain original snapshot.
            AtomicWrite(Path.Combine(profile, Names[0]), newer);
            PreparePendingRestore(profile);
            if (File.Exists(Pending) || File.ReadAllText(Status) != "restored") throw new InvalidDataException("Restore did not commit.");
            var original = ReadSnapshot(snapshot, "0");
            foreach (string name in TargetNames())
            {
                if (Convert.ToBase64String(ReadBounded(Path.Combine(profile, name), MaxSave)) != Convert.ToBase64String(newer) ||
                    Convert.ToBase64String(original[name]) != Convert.ToBase64String(old))
                    throw new InvalidDataException("Interrupted restore did not preserve the old snapshot and restore the pair.");
            }
            Debug.Log("IOS_LAUNCHER_BACKUP_TEST_PASSED");
        }
        finally
        {
            testRoot = null;
            try { if (Directory.Exists(root)) Directory.Delete(root, true); }
            catch (Exception) { }
        }
    }
#endif
}
