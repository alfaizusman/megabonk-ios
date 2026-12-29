// Experimental visual-only loader. Does not register a character or change saves.
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
#if UNITY_IOS && !UNITY_EDITOR
using System.Runtime.InteropServices;
#endif
using UnityEngine;

public static class IosSkinMods
{
    private const int MaxBundle = 64 * 1024 * 1024;
    private const int MaxManifest = 128 * 1024;
    private const int MaxEntries = 128;
    private static bool scanned;
    private static int selectionGeneration = -1;
    private static readonly List<AssetBundle> retiredBundles = new List<AssetBundle>();
    private static AssetBundle loadedBundle;
    private static GameObject selectedPrefab;
    private static int selectedCharacter = -1;
    [Serializable, UnityEngine.Scripting.Preserve] private sealed class Manifest { public string version; public SoloSkin soloSkin; }
    [Serializable, UnityEngine.Scripting.Preserve] private sealed class SoloSkin
    {
        public string skinName;
        public int eCharacter = -1;
        public string prefabPath, iconPath;
        public string[] materialPaths;
    }

#if UNITY_IOS && !UNITY_EDITOR
    [DllImport("__Internal")] private static extern void MegabonkShowSkinPicker(int visible);
    [DllImport("__Internal")] private static extern int MegabonkSkinSelectionGeneration();
#endif
    public static void ShowPickerButton(bool visible)
    {
#if UNITY_IOS && !UNITY_EDITOR
        if (Application.platform == RuntimePlatform.IPhonePlayer) MegabonkShowSkinPicker(visible ? 1 : 0);
#endif
    }

    public static string ModsDirectory => Path.Combine(Application.persistentDataPath, "Mods");

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
    private static void PrepareFolder()
    {
        if (Application.platform != RuntimePlatform.IPhonePlayer) return;
        try { Directory.CreateDirectory(ModsDirectory); }
        catch (Exception e) { Debug.LogWarning("iOS skin folder unavailable: " + e.GetType().Name); }
    }

    public static GameObject GetPrefab(ECharacter character)
    {
        // Editor and other platforms keep the existing behavior.
        if (Application.platform != RuntimePlatform.IPhonePlayer) return null;
#if UNITY_IOS && !UNITY_EDITOR
        int generation = MegabonkSkinSelectionGeneration();
        if (generation != selectionGeneration)
        {
            selectionGeneration = generation;
            scanned = false;
            selectedPrefab = null;
            selectedCharacter = -1;
            // Existing preview instances may still reference the old bundle.
            // Retain it until process exit rather than destroying live assets.
            if (loadedBundle != null)
            {
                retiredBundles.Add(loadedBundle);
                loadedBundle = null;
            }
        }
#endif
        if (!scanned)
        {
            scanned = true;
            if (retiredBundles.Count >= 4) { Debug.LogWarning("Restart required after multiple skin changes"); return null; }
            try
            {
                Directory.CreateDirectory(ModsDirectory);
                string selection = Path.Combine(ModsDirectory, "active.txt");
                string path = null;
                if (File.Exists(selection))
                {
                    if (new FileInfo(selection).Length > 1024) throw new InvalidDataException("Invalid skin selection");
                    string name = File.ReadAllText(selection).Trim();
                    if (string.IsNullOrEmpty(name) || name.Equals("off", StringComparison.OrdinalIgnoreCase)) return null;
                    if (Path.GetFileName(name) != name || name.Contains("/") || name.Contains("\\") || name.Contains(":") || !name.EndsWith(".zip", StringComparison.OrdinalIgnoreCase))
                        throw new InvalidDataException("Select a local ZIP filename");
                    path = Path.Combine(ModsDirectory, name);
                }
                else
                {
                    // First proof: one ZIP in Mods automatically enables that skin.
                    // Multiple ZIPs need an explicit active.txt filename.
                    string[] zips = Directory.GetFiles(ModsDirectory, "*.zip", SearchOption.TopDirectoryOnly);
                    if (zips.Length != 1) return null;
                    path = zips[0];
                }
                if (!File.Exists(path)) return null;
                LoadLocal(path);
            }
            catch (Exception e)
            {
                selectedPrefab = null; selectedCharacter = -1;
                if (loadedBundle != null) { loadedBundle.Unload(true); loadedBundle = null; }
                Debug.LogWarning("iOS skin ignored: " + e.GetType().Name + ": " + e.Message);
            }
        }
        return (int)character == selectedCharacter ? selectedPrefab : null;
    }

    private static string Key(string name)
    {
        if (string.IsNullOrEmpty(name) || name.StartsWith("/") || name.Contains("\\") || name.Contains(":") || name.IndexOf('\0') >= 0)
            throw new InvalidDataException("Invalid ZIP path");
        foreach (string part in name.TrimEnd('/').Split('/'))
            if (string.IsNullOrEmpty(part) || part == "." || part == "..")
                throw new InvalidDataException("Invalid ZIP path");
        return name.TrimEnd('/');
    }

    private static byte[] Read(ZipArchiveEntry entry, int cap)
    {
        if (entry.Length <= 0 || entry.Length > cap) throw new InvalidDataException("Entry too large or empty");
        using (var input = entry.Open())
        using (var bytes = new MemoryStream((int)entry.Length))
        {
            byte[] buffer = new byte[16384];
            int read;
            while ((read = input.Read(buffer, 0, buffer.Length)) > 0)
            {
                if (bytes.Length + read > cap) throw new InvalidDataException("Entry exceeds size limit");
                bytes.Write(buffer, 0, read);
            }
            if (bytes.Length != entry.Length) throw new InvalidDataException("ZIP entry length mismatch");
            return bytes.ToArray();
        }
    }

    private static void LoadLocal(string path)
    {
        if (new FileInfo(path).Length > MaxBundle) throw new InvalidDataException("ZIP exceeds size limit");
        using (var file = File.OpenRead(path))
        using (var zip = new ZipArchive(file, ZipArchiveMode.Read))
        {
            if (zip.Entries.Count > MaxEntries) throw new InvalidDataException("Too many ZIP entries");
            var files = new Dictionary<string, ZipArchiveEntry>(StringComparer.OrdinalIgnoreCase);
            long total = 0;
            foreach (var entry in zip.Entries)
            {
                string name = Key(entry.FullName);
                if (entry.FullName.EndsWith("/")) continue;
                total += entry.Length;
                if (total > MaxBundle + MaxManifest || files.ContainsKey(name))
                    throw new InvalidDataException("Invalid or oversized ZIP");
                files.Add(name, entry);
            }
            string manifestName = null;
            foreach (var pair in files)
                if (pair.Key.EndsWith(".custom.json", StringComparison.OrdinalIgnoreCase))
                {
                    if (manifestName != null) throw new InvalidDataException("Select a single converted soloSkin ZIP");
                    manifestName = pair.Key;
                }
            if (manifestName == null) throw new InvalidDataException("Missing skin manifest");
            string bundleName = manifestName.Substring(0, manifestName.Length - ".custom.json".Length);
            if (!files.TryGetValue(bundleName, out var bundleEntry))
                throw new InvalidDataException("Missing paired skin bundle");
            var json = System.Text.Encoding.UTF8.GetString(Read(files[manifestName], MaxManifest));
            var skin = JsonUtility.FromJson<Manifest>(json)?.soloSkin;
            if (skin == null || !Enum.IsDefined(typeof(ECharacter), skin.eCharacter) || string.IsNullOrEmpty(skin.skinName) ||
                string.IsNullOrEmpty(skin.prefabPath) || string.IsNullOrEmpty(skin.iconPath) ||
                skin.materialPaths == null || skin.materialPaths.Length == 0 || skin.materialPaths.Length > 64)
                throw new InvalidDataException("Unsupported soloSkin manifest");

            // Load only assets, not DLLs, scripts or plugins from the ZIP.
            byte[] data = Read(bundleEntry, MaxBundle);
            if (data.Length < 8 || System.Text.Encoding.ASCII.GetString(data, 0, 7) != "UnityFS")
                throw new InvalidDataException("Expected a converted UnityFS bundle");
            loadedBundle = AssetBundle.LoadFromMemory(data);
            if (loadedBundle == null) throw new InvalidDataException("Bundle incompatible with this iOS build");
            GameObject prefab = loadedBundle.LoadAsset<GameObject>(skin.prefabPath.ToLowerInvariant());
            if (prefab == null || loadedBundle.LoadAsset<Texture2D>(skin.iconPath.ToLowerInvariant()) == null)
                throw new InvalidDataException("Missing skin prefab or icon");
            foreach (string material in skin.materialPaths)
                if (string.IsNullOrEmpty(material) || loadedBundle.LoadAsset<Material>(material.ToLowerInvariant()) == null)
                    throw new InvalidDataException("Missing declared skin material");

            // This visual-only proof permits ordinary rig components, not mod
            // behaviors, colliders, particles or gameplay objects.
            foreach (Component c in prefab.GetComponentsInChildren<Component>(true))
                if (c == null || !(c is Transform || c is Animator || c is SkinnedMeshRenderer || c is MeshRenderer || c is MeshFilter))
                    throw new InvalidDataException("Unsupported component in skin prefab");
            var animator = prefab.GetComponent<Animator>();
            var renderers = prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            if (!animator || !animator.runtimeAnimatorController || renderers.Length == 0)
                throw new InvalidDataException("Skin rig is incomplete");
            foreach (var renderer in renderers)
            {
                if (!renderer.sharedMesh || renderer.bones.Length == 0)
                    throw new InvalidDataException("Skin mesh is incomplete");
                foreach (var bone in renderer.bones)
                    if (!bone) throw new InvalidDataException("Missing skin rig bone");
                foreach (var mat in renderer.sharedMaterials)
                    if (!mat || !mat.shader || !mat.shader.isSupported)
                        throw new InvalidDataException("Missing or unsupported skin material");
            }
            selectedCharacter = skin.eCharacter;
            selectedPrefab = prefab;
            Debug.Log("IOS_SKIN_LOADED: character=" + selectedCharacter + " meshes=" + renderers.Length);
        }
    }
}
