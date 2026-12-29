// Standalone conversion proof for a locally recovered Unity project.
// This is not the in-game loader. No game/skin assets are included.
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

public static class BuildSkinBundle
{
    [Serializable] public class Plan
    {
        public string bundleName;
        public string outputDirectory;
        public string[] paths;
        public string[] addresses;
        public string prefab;
        public string icon;
        public string[] materials;
        public bool fallbackShader;
    }

    public static void Run()
    {
        if (EditorUserBuildSettings.activeBuildTarget != BuildTarget.iOS ||
            !BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.iOS, BuildTarget.iOS))
            throw new InvalidOperationException("Run Unity with -buildTarget iOS and iOS Build Support installed");
        if (File.Exists("Assets/Scripts/Assembly-CSharp/IosSkinMods.cs"))
        {
            Type loader = null;
            foreach (var assembly in AppDomain.CurrentDomain.GetAssemblies())
                if ((loader = assembly.GetType("IosSkinMods")) != null) break;
            if (loader == null) throw new InvalidOperationException("Runtime skin loader did not compile");
            Debug.Log("IOS_SKIN_LOADER_COMPILED");
        }
        var cfg = JsonUtility.FromJson<Plan>(File.ReadAllText("skin-conversion-plan.json"));
        if (cfg == null || cfg.paths == null || cfg.paths.Length != cfg.addresses.Length)
            throw new InvalidDataException("No valid conversion plan");
        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(cfg.prefab);
        if (!prefab || !AssetDatabase.LoadAssetAtPath<Texture2D>(cfg.icon))
            throw new InvalidDataException("Prefab or icon failed to import");
        var renderers = prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true);
        if (renderers.Length == 0)
            throw new InvalidDataException("No skinned mesh renderer");
        foreach (var r in renderers)
        {
            if (!r.sharedMesh || r.bones.Length == 0)
                throw new InvalidDataException("Missing mesh or rig");
            foreach (var bone in r.bones)
                if (!bone) throw new InvalidDataException("Missing rig bone");
            foreach (var mat in r.sharedMaterials)
                if (!mat) throw new InvalidDataException("Missing renderer material");
        }
        foreach (var a in prefab.GetComponentsInChildren<Animator>(true))
            if (!a.runtimeAnimatorController)
                throw new InvalidDataException("Missing animator controller");
        foreach (var t in prefab.GetComponentsInChildren<Transform>(true))
            if (GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject) != 0)
                throw new InvalidDataException("Missing script on prefab; not a self-contained skin");

        // AssetRipper generates a dummy shader rather than original GPU programs.
        // Use a self-contained bounded toon fallback for iOS; Standard was
        // confirmed to wash out the preview under the game's HDR lights.
        if (cfg.fallbackShader)
        {
            var shader = AssetDatabase.LoadAssetAtPath<Shader>("Assets/GeneratedSkinShaders/SkinPreview.shader");
            if (!shader) throw new InvalidOperationException("SkinPreview shader unavailable");
            var mats = new HashSet<Material>();
            foreach (var path in cfg.materials)
            {
                var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (!mat) throw new InvalidDataException("Missing declared material");
                mats.Add(mat);
            }
            foreach (var r in renderers)
                foreach (var mat in r.sharedMaterials) mats.Add(mat);
            foreach (var mat in mats)
            {
                Texture tex = null;
                Vector2 scale = Vector2.one, offset = Vector2.zero;
                Color tint = mat.HasProperty("_Color") ? mat.GetColor("_Color") : (mat.HasProperty("_AlbedoColor") ? mat.GetColor("_AlbedoColor") : Color.white);
                float alphaClip = mat.HasProperty("_AlphaClipping") ? mat.GetFloat("_AlphaClipping") : 0f;
                float cutoff = mat.HasProperty("_AlphaCutoff") ? mat.GetFloat("_AlphaCutoff") : .5f;
                var so = new SerializedObject(mat);
                var textures = so.FindProperty("m_SavedProperties.m_TexEnvs");
                if (textures != null && textures.isArray)
                {
                    foreach (string key in new[] { "_AlbedoMap", "_MainTex", "_BaseMap" })
                    {
                        for (int i = 0; i < textures.arraySize; i++)
                        {
                            var pair = textures.GetArrayElementAtIndex(i);
                            var first = pair.FindPropertyRelative("first");
                            var second = pair.FindPropertyRelative("second");
                            if (first == null || second == null || first.stringValue != key) continue;
                            var p = second.FindPropertyRelative("m_Texture");
                            if (p != null && p.objectReferenceValue is Texture t)
                            {
                                tex = t;
                                var s = second.FindPropertyRelative("m_Scale");
                                var o = second.FindPropertyRelative("m_Offset");
                                if (s != null) scale = s.vector2Value;
                                if (o != null) offset = o.vector2Value;
                            }
                        }
                        if (tex) break;
                    }
                }
                mat.shader = shader;
                if (tex) { mat.mainTexture = tex; mat.mainTextureScale = scale; mat.mainTextureOffset = offset; }
                mat.color = tint;
                mat.SetFloat("_AlphaClipping",alphaClip);
                mat.SetFloat("_Cutoff",cutoff);
                mat.DisableKeyword("_EMISSION");
                Debug.Log("IOS_SKIN_MATERIAL: "+mat.name+" shader="+mat.shader.name+" texture="+(tex ? tex.name : "<solid tint>"));
                EditorUtility.SetDirty(mat);
            }
            AssetDatabase.SaveAssets();
        }
        Directory.CreateDirectory(cfg.outputDirectory);
        var build = new AssetBundleBuild {
            assetBundleName = cfg.bundleName,
            assetNames = cfg.paths,
            addressableNames = cfg.addresses
        };
        var result = BuildPipeline.BuildAssetBundles(cfg.outputDirectory, new[] { build },
            BuildAssetBundleOptions.ChunkBasedCompression | BuildAssetBundleOptions.StrictMode,
            BuildTarget.iOS);
        if (!result || !File.Exists(Path.Combine(cfg.outputDirectory,cfg.bundleName)))
            throw new InvalidOperationException("iOS bundle build failed");
        Debug.Log("SKIN_IOS_BUNDLE_BUILT: " + cfg.bundleName);
    }
}
