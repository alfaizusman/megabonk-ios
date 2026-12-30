using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Text;
using UnityEngine;
using Newtonsoft.Json.Linq;

// Gameplay packages are explicit opt-in and applied on the next cold launch.
// No package is executed until the existing OpenBonk archive validators accept it.
public static class IosModPackages
{
    private static bool prepared;
    private static bool vanilla;
    public static bool VanillaSession { get { Prepare(); return vanilla; } }
    private static string root;
    private static readonly HashSet<string> enabled = new HashSet<string>(StringComparer.Ordinal);
    private const long Limit = 64L * 1024 * 1024;
    public static string Root { get { Prepare(); return root; } }
    public static bool Enabled(string id) { Prepare(); return enabled.Contains(id); }
    public static bool HasGameplayMods { get { Prepare(); return enabled.Count > 0; } }

    internal static bool SafeLeaf(string leaf) =>
        !string.IsNullOrEmpty(leaf) && leaf.Length <= 180 && leaf == Path.GetFileName(leaf)
        && leaf.IndexOfAny(new[] {'/', '\\', ':', '\r', '\n', '\0'}) < 0
        && leaf.EndsWith(".zip", StringComparison.OrdinalIgnoreCase);

    private static bool Content(Stream stream)
    {
        using var zip = new ZipArchive(stream, ZipArchiveMode.Read, true);
        if (zip.Entries.Count > 128) throw new InvalidDataException("Too many mod entries");
        var entry = zip.GetEntry("manifest.json");
        if (entry == null) return false; // API 1/2 also support one enclosing directory.
        if (entry.Length <= 0 || entry.Length > 65536) throw new InvalidDataException("Invalid manifest length");
        using var input = entry.Open();
        using var ms = new MemoryStream();
        var buffer = new byte[4096]; int n;
        while ((n = input.Read(buffer,0,buffer.Length)) > 0)
        {
            if (ms.Length+n > 65536) throw new InvalidDataException("Invalid manifest length");
            ms.Write(buffer,0,n);
        }
        var json = JObject.Parse(new UTF8Encoding(false,true).GetString(ms.ToArray()));
        int api = (int?)json["api"] ?? 0;
        if (api <= 2) return false;
        if (api != 3 || (string)json["kind"] != "content" || json["map"] != null)
            throw new InvalidDataException("Only API 3 character, weapon and item packages are supported");
        foreach (var item in (JArray)json["files"])
        {
            string path = (string)item["path"];
            string ext = Path.GetExtension(path ?? "").ToLowerInvariant();
            if (ext == ".dll" || ext == ".exe" || ext == ".dylib" || ext == ".so" || ext == ".cs" || ext == ".js")
                throw new InvalidDataException("Native code is not supported");
        }
        return true;
    }

    private static void ReadVanillaRequest()
    {
        string folder = Path.Combine(Application.persistentDataPath, "MegabonkIOS");
        if (!Directory.Exists(folder)) Directory.CreateDirectory(folder);
        if ((File.GetAttributes(folder) & FileAttributes.ReparsePoint) != 0) return;
        string active = Path.Combine(folder, "vanilla-active.txt");
        string request = Path.Combine(folder, "vanilla-next.txt");
        if (File.Exists(active)) File.Delete(active);
        if (!File.Exists(request)) return;
        var info = new FileInfo(request);
        if ((info.Attributes & FileAttributes.ReparsePoint) != 0 || info.Length != 1 || File.ReadAllText(request) != "1") return;
        vanilla = true;
        File.Delete(request); // Consume only the one-shot flag, never the enabled lists.
        File.WriteAllText(active, "1");
        Debug.Log("IOS_VANILLA_SESSION");
    }

    private static void Prepare()
    {
        if (prepared) return;
        prepared = true;
        // Reset only the dedicated generated cache on every cold launch.
        root = Path.Combine(Application.temporaryCachePath, "MegabonkIOSModRuntime-v1");
        if (Application.platform != RuntimePlatform.IPhonePlayer) return;
        try
        {
            if (Directory.Exists(root)) Directory.Delete(root, true);
            ReadVanillaRequest();
            if (vanilla) return;
            string folder = Path.Combine(Application.persistentDataPath, "ModPackages");
            string listPath = Path.Combine(folder, "enabled.txt");
            if (!File.Exists(listPath) || new FileInfo(listPath).Length > 4096) return;
            var names = File.ReadAllLines(listPath);
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            long total = 0;
            foreach (string filename in names)
            {
                if (enabled.Count >= 4) break;
                if (!SafeLeaf(filename) || !seen.Add(filename)) continue;
                try
                {
                    string path = Path.Combine(folder, filename);
                    var info = new FileInfo(path);
                    if (!info.Exists || (info.Attributes & FileAttributes.ReparsePoint) != 0 || info.Length <= 0 || info.Length > Limit || total + info.Length > 96L*1024*1024) continue;
                    total += info.Length;
                    using var stream = File.OpenRead(path);
                    bool content = Content(stream);
                    stream.Position = 0;
                    string id = content ? OpenBonkContentArchive.Install(stream, root) : AndroidModPackageImporter.Install(stream, root);
                    enabled.Add(id);
                    Debug.Log("IOS_MOD_INSTALLED: " + id);
                }
                catch (Exception e) { Debug.LogWarning("IOS_MOD_SKIPPED: " + e.GetType().Name); }
            }
        }
        catch (Exception e) { Debug.LogWarning("IOS_MOD_DIRECTORY_FAILED: " + e.GetType().Name); }
    }
}
