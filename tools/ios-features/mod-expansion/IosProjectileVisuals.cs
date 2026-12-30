using System;
using System.Collections.Generic;
using UnityEngine;
using Assets.Scripts.Inventory__Items__Pickups.Weapons;

// Only a cosmetic child of the existing pooled host projectile. Never replace
// its collider, Rigidbody, combat script, damage, targeting or pool identity.
public sealed class IosProjectileVisuals : MonoBehaviour
{
    private GameObject visual;
    private GameObject appliedPrefab;
    private Renderer[] hostRenderers;
    private TrailRenderer[] trails;
    private Animator[] animators;
    private bool[] originalEnabled;
    private bool failed;
    private static readonly HashSet<GameObject> loggedPrefabs = new HashSet<GameObject>();

    internal static bool Valid(GameObject prefab)
    {
        if (prefab == null) return false;
        var components = prefab.GetComponentsInChildren<Component>(true);
        if (components.Length == 0 || components.Length > 256) return false;
        int renderers = 0;
        foreach (var c in components)
        {
            if (c == null || !(c is Transform || c is MeshFilter || c is MeshRenderer ||
                c is SkinnedMeshRenderer || c is Animator || c is TrailRenderer)) return false;
            if (c is Renderer r)
            {
                if (++renderers > 16) return false;
                foreach (var m in r.sharedMaterials)
                    if (m == null || m.shader == null || !m.shader.isSupported) return false;
                if (r is TrailRenderer trail &&
                    (!Finite(trail.time, 0f, 10f) || !Finite(trail.widthMultiplier, 0f, 20f))) return false;
                if (r is SkinnedMeshRenderer skinned &&
                    (skinned.sharedMesh == null || skinned.sharedMesh.vertexCount > 100000)) return false;
            }
            if (c is MeshFilter mesh && (mesh.sharedMesh == null || mesh.sharedMesh.vertexCount > 100000)) return false;
        }
        return renderers > 0;
    }

    private static bool Finite(float x, float min, float max) =>
        !float.IsNaN(x) && !float.IsInfinity(x) && x >= min && x <= max;

    internal static void Apply(GameObject projectile, GameObject hostPrefab, WeaponBase weapon)
    {
#if UNITY_IOS && !UNITY_EDITOR
        if (projectile == null || !projectile.activeInHierarchy || hostPrefab == null ||
            weapon == null || !(weapon.weaponData is OpenBonkLuaWeaponData content) ||
            content.iosProjectileVisual == null) return;
        var instance = projectile.GetComponent<IosProjectileVisuals>();
        if (instance == null) instance = projectile.AddComponent<IosProjectileVisuals>();
        instance.Show(content.iosProjectileVisual, hostPrefab.transform.localScale);
#endif
    }

    private void Show(GameObject prefab, Vector3 hostScale)
    {
        if (failed) return;
        try
        {
            if (appliedPrefab == null)
            {
                if (!Valid(prefab)) throw new InvalidOperationException("invalid projectile visual");
                var src = prefab.transform.localScale;
                if (!Finite(hostScale.x, .001f, 100f) || !Finite(hostScale.y, .001f, 100f) ||
                    !Finite(hostScale.z, .001f, 100f)) throw new InvalidOperationException("invalid host scale");
                var scale = new Vector3(src.x/hostScale.x, src.y/hostScale.y, src.z/hostScale.z);
                if (!Finite(scale.x, .0001f, 100f) || !Finite(scale.y, .0001f, 100f) ||
                    !Finite(scale.z, .0001f, 100f)) throw new InvalidOperationException("invalid visual scale");
                hostRenderers = GetComponentsInChildren<Renderer>(true);
                originalEnabled = new bool[hostRenderers.Length];
                for (int i=0;i<hostRenderers.Length;i++) originalEnabled[i] = hostRenderers[i].enabled;
                visual = Instantiate(prefab, transform, false);
                visual.transform.localPosition = Vector3.zero;
                visual.transform.localRotation = Quaternion.identity;
                visual.transform.localScale = scale;
                foreach (var t in visual.GetComponentsInChildren<Transform>(true)) t.gameObject.layer = gameObject.layer;
                trails = visual.GetComponentsInChildren<TrailRenderer>(true);
                animators = visual.GetComponentsInChildren<Animator>(true);
                appliedPrefab = prefab;
                if (loggedPrefabs.Add(prefab)) Debug.Log("IOS_PROJECTILE_VISUAL_READY: " + prefab.name);
            }
            if (appliedPrefab != prefab || visual == null) throw new InvalidOperationException("pool visual mismatch");
            visual.SetActive(true);
            foreach (var r in hostRenderers) if (r != null) r.enabled = false;
            foreach (var t in trails) if (t != null) t.Clear();
            foreach (var a in animators) if (a != null && a.runtimeAnimatorController != null)
            {
                a.Rebind();
                a.Update(0f);
            }
        }
        catch (Exception e)
        {
            failed = true;
            if (visual != null) { visual.SetActive(false); Destroy(visual); }
            if (hostRenderers != null && originalEnabled != null)
                for (int i=0;i<hostRenderers.Length;i++) if (hostRenderers[i] != null) hostRenderers[i].enabled = originalEnabled[i];
            Debug.LogWarning("IOS_PROJECTILE_VISUAL_FALLBACK: "+e.GetType().Name);
        }
    }
}
