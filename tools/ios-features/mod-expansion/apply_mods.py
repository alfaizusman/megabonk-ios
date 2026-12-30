#!/usr/bin/env python3
"""Apply the opt-in iOS mod expansion after the proven iOS feature overlay."""
from pathlib import Path
import argparse, re, shutil

HERE=Path(__file__).resolve().parent
GUARD='#if UNITY_ANDROID && !UNITY_EDITOR'
IOS='#if (UNITY_ANDROID || UNITY_IOS) && !UNITY_EDITOR'
def one(s,a,b,label):
    if s.count(a)!=1: raise ValueError(f"{label}: expected exactly one anchor, got {s.count(a)}")
    return s.replace(a,b,1)
def between(s,a,b,new,label):
    if s.count(a)!=1 or s.count(b)!=1: raise ValueError(f"{label}: anchors")
    x=s.index(a); y=s.index(b,x); return s[:x]+new+s[y:]
def p_invoke(s):
    if '[DllImport("megabonk_lua",' not in s: raise ValueError("Lua bridge anchor missing")
    return s.replace(GUARD,IOS).replace('[DllImport("megabonk_lua",','[DllImport(LuaLibrary,')
def add_library(s,classname):
    a='internal '+('static class ' if classname=='AndroidLuaMods' else 'sealed class ')+classname
    x=s.index('{',s.index(a))+1
    return s[:x]+'''
#if UNITY_IOS && !UNITY_EDITOR
    private const string LuaLibrary = "__Internal";
#else
    private const string LuaLibrary = "megabonk_lua";
#endif
'''+s[x:]
def lua(s):
    s=p_invoke(s)
    s=add_library(s,'AndroidLuaMods')
    s=one(s,'[Serializable] private sealed class Manifest','[Serializable, UnityEngine.Scripting.Preserve] private sealed class Manifest','Lua manifest preservation')
    s=between(s,'    private static AndroidJavaObject ModPreferences()','    internal static List<ModInfo> ListMods()', '''
#if UNITY_IOS && !UNITY_EDITOR
    private static bool Enabled(Manifest manifest) => IosModPackages.Enabled(manifest.id);
    internal static void SetEnabled(string id, bool enabled) { /* iOS launcher owns selection */ }
#else
'''+s[s.index('    private static AndroidJavaObject ModPreferences()'):s.index('    internal static List<ModInfo> ListMods()')]+'''#endif

''','lua prefs')
    s=s.replace('Path.Combine(Application.persistentDataPath, "Mods")', '''ModRoot''')
    s=one(s,'    private const long FileLimit = 65536;', '''    private const long FileLimit = 65536;
#if UNITY_IOS && !UNITY_EDITOR
    private static string ModRoot => IosModPackages.Root;
#else
    private static string ModRoot => Path.Combine(Application.persistentDataPath, "Mods");
#endif''','lua root')
    return s
def content(s):
    s=one(s,GUARD,IOS,'content guard')
    s=one(s,'using UnityEngine;', 'using UnityEngine;\nusing Assets.Scripts.Inventory__Items__Pickups.Weapons.Attacks;\nusing Assets.Scripts.Inventory__Items__Pickups.Weapons.Projectiles;', 'projectile types')
    s=one(s,'public HatSpec hat; public OpenBonkCharacterBaseConfig.StatSpec[]','public HatSpec hat; public IosJiggleRig.Bone[] jiggleBones; public OpenBonkCharacterBaseConfig.StatSpec[]','content jiggle metadata')
    s=one(s,'character.modelScale = c.scale;','character.modelScale = c.scale; character.iosJiggleBones = c.jiggleBones;','content jiggle assignment')
    s=between(s,'    private sealed class DismissDialog','    [RuntimeInitializeOnLoadMethod', '#if UNITY_ANDROID && !UNITY_EDITOR\n'+s[s.index('    private sealed class DismissDialog'):s.index('    [RuntimeInitializeOnLoadMethod')]+'#endif\n\n','Android dialog')
    s=one(s,'        string root = Path.Combine(Application.persistentDataPath, "Mods");','''#if UNITY_IOS && !UNITY_EDITOR
        string root = IosModPackages.Root;
#else
        string root = Path.Combine(Application.persistentDataPath, "Mods");
#endif''','content root')
    s=one(s,'        using var unity = new AndroidJavaClass("com.unity3d.player.UnityPlayer");\n        using var activity = unity.GetStatic<AndroidJavaObject>("currentActivity");\n        using var prefs = activity.Call<AndroidJavaObject>("getSharedPreferences", "megabonk_mod_state", 0);','''#if UNITY_ANDROID && !UNITY_EDITOR
        using var unity = new AndroidJavaClass("com.unity3d.player.UnityPlayer");
        using var activity = unity.GetStatic<AndroidJavaObject>("currentActivity");
        using var prefs = activity.Call<AndroidJavaObject>("getSharedPreferences", "megabonk_mod_state", 0);
#endif''','content Android preferences')
    s=one(s,'            if (!prefs.Call<bool>("getBoolean", id, false)) continue;','''#if UNITY_IOS && !UNITY_EDITOR
            if (!IosModPackages.Enabled(id)) continue;
#else
            if (!prefs.Call<bool>("getBoolean", id, false)) continue;
#endif''','content enable')
    s=one(s,'        if (failed.Count != 0) ShowLoadFailure(activity, failed);','''#if UNITY_ANDROID && !UNITY_EDITOR
        if (failed.Count != 0) ShowLoadFailure(activity, failed);
#else
        if (failed.Count != 0) Debug.LogWarning("IOS_CONTENT_MOD_FAILED: " + failed.Count);
#endif''','content failure')
    s=between(s,'    private static void ShowLoadFailure','    private static void ValidateStreetscapeJson', '#if UNITY_ANDROID && !UNITY_EDITOR\n'+s[s.index('    private static void ShowLoadFailure'):s.index('    private static void ValidateStreetscapeJson')]+'#endif\n','content Android error')
    s=one(s,'            LoadMap(folder, id, manifest); return;','''#if UNITY_IOS && !UNITY_EDITOR
            throw new InvalidDataException("Custom maps are not supported on iOS");
#else
            LoadMap(folder, id, manifest); return;
#endif''','reject maps')
    s=one(s,'            if (model == null || model.GetComponentsInChildren<SkinnedMeshRenderer>(true).Length == 0) throw new InvalidDataException("model missing");','''            if (model == null || model.GetComponentsInChildren<SkinnedMeshRenderer>(true).Length == 0) throw new InvalidDataException("model missing");
#if UNITY_IOS && !UNITY_EDITOR
            foreach (Component component in model.GetComponentsInChildren<Component>(true))
                if (component == null || !(component is Transform || component is Animator || component is SkinnedMeshRenderer || component is MeshRenderer || component is MeshFilter))
                    throw new InvalidDataException("Unsupported iOS content model component");
            foreach (var r in model.GetComponentsInChildren<Renderer>(true))
                foreach (var m in r.sharedMaterials)
                    if (m == null || m.shader == null || !m.shader.isSupported) throw new InvalidDataException("Unsupported iOS shader");
#endif''','content visual validation')
    s=one(s,'model, walk, idle, run, jump, surf, surfboard, portrait;','model, walk, idle, run, jump, fall, surf, surfboard, portrait;','fall schema')
    s=one(s,'effect, icon, lightningColor, soundClip, swingColor;','effect, icon, lightningColor, soundClip, swingColor, projectileVisual, iosNativeEffect;','projectile visual schema')
    s=one(s,'public bool dischargeOnAim; }','public bool dischargeOnAim; public float projectileRadius, explosionRadius; public WeaponStatSpec[] iosBaseStats; public WeaponUpgradeSpec[] iosUpgrades; }','weapon stats schema')
    s=one(s,'    [Serializable, UnityEngine.Scripting.Preserve] private sealed class PassiveSpec', '    [Serializable, UnityEngine.Scripting.Preserve] private sealed class WeaponStatSpec { public string stat; public float amount; }\n    [Serializable, UnityEngine.Scripting.Preserve] private sealed class WeaponUpgradeSpec { public string stat, mode; public float amount; }\n    [Serializable, UnityEngine.Scripting.Preserve] private sealed class PassiveSpec','weapon spec classes')
    s=one(s,'bool projectile = w.effect == "fireball" || w.effect == "arrow", chainsaw = w.effect == "chainsaw";',"""WeaponData exactTemplate = null;
#if UNITY_IOS && !UNITY_EDITOR
        // Resolve the original native projectile class from the *loaded* base
        // game. Prefer its named template, otherwise select a deterministic
        // vanilla match. Never use another external mod as a host.
        string requestedEffect = !string.IsNullOrEmpty(w.iosNativeEffect) ? w.iosNativeEffect : w.effect;
        Type required = requestedEffect == "bluetooth" ? typeof(ProjectileBluetooth) :
            requestedEffect == "basic" ? typeof(ProjectileBasic) :
            requestedEffect == "arrow" ? typeof(ProjectileArrow) :
            requestedEffect == "fireball" ? typeof(ProjectileExploding) : null;
        if (required != null)
        {
            try
            {
                EWeapon preferred = TemplateWeapon(requestedEffect);
                foreach (var candidate in DataManager.Instance.GetAllWeapons())
                {
                    if (candidate == null || !Enum.IsDefined(typeof(EWeapon),candidate.eWeapon) ||
                        candidate.attack == null) continue;
                    var attack = candidate.attack.GetComponent<WeaponAttack>();
                    var candidateProjectile = attack != null && attack.prefabProjectile != null ? attack.prefabProjectile.GetComponent<ProjectileBase>() : null;
                    if (candidateProjectile == null || candidateProjectile.GetType() != required) continue;
                    if (exactTemplate == null || (int)candidate.eWeapon < (int)exactTemplate.eWeapon)
                        exactTemplate = candidate;
                    if (candidate.eWeapon == preferred) { exactTemplate = candidate; break; }
                }
            }
            catch (Exception) { exactTemplate = null; }
            if (exactTemplate != null)
            {
                w.effect = requestedEffect;
                Debug.Log("IOS_PROJECTILE_HOST_NATIVE: " + requestedEffect + " via " + exactTemplate.eWeapon);
            }
            else
            {
                if (w.effect == "bluetooth" || w.effect == "basic") w.effect = "arrow";
                Debug.LogWarning("IOS_PROJECTILE_HOST_FALLBACK: " + requestedEffect);
            }
        }
#endif
        bool projectile = w.effect == "fireball" || w.effect == "arrow" || w.effect == "bluetooth" || w.effect == "basic", chainsaw = w.effect == "chainsaw";""",'projectile host')
    s=one(s,'        var baseWeapon = DataManager.Instance.GetWeapon(TemplateWeapon(w.effect));','        var baseWeapon = exactTemplate ?? DataManager.Instance.GetWeapon(TemplateWeapon(w.effect));','selected native template')
    s=one(s,'weapon.chargeSeconds = w.chargeSeconds;','if (exactTemplate != null && Finite(baseWeapon.spawnProjectileRange,.1f,100f)) weapon.spawnProjectileRange = baseWeapon.spawnProjectileRange;\n        weapon.chargeSeconds = w.chargeSeconds;','native targeting range')
    s=one(s,'        return weapon;\n    }\n    private static bool KnownEffect',"""        weapon.iosBaseStats = ReadWeaponStats(w.iosBaseStats);
        if (weapon.iosBaseStats != null && weapon.iosBaseStats.ContainsKey(EStat.AttackSpeed)) weapon.endCooldown = 1f;
        if (w.iosUpgrades != null) weapon.upgradeData.upgradeModifiers = ReadWeaponUpgrades(w.iosUpgrades);
        if (!Finite(w.projectileRadius,0f,20f) || !Finite(w.explosionRadius,0f,30f))
            throw new InvalidDataException("Invalid custom projectile radius");
        weapon.iosProjectileRadius = w.projectileRadius;
        weapon.iosExplosionRadius = w.explosionRadius;
        return weapon;
    }
    private static bool WeaponStatRange(EStat stat, float value)
    {
        switch (stat)
        {
            case EStat.SizeMultiplier: return Finite(value,.01f,20f);
            case EStat.DurationMultiplier:
            case EStat.ProjectileSpeedMultiplier:
            case EStat.AttackSpeed: return Finite(value,.01f,100f);
            case EStat.DamageMultiplier: return Finite(value,0f,10000f);
            case EStat.KnockbackMultiplier: return Finite(value,0f,100f);
            case EStat.Projectiles: return Finite(value,1f,16f);
            case EStat.ProjectileBounces: return Finite(value,0f,16f);
            case EStat.CritChance: return Finite(value,0f,10f);
            case EStat.CritDamage: return Finite(value,0f,20f);
            default: return false;
        }
    }
    private static Dictionary<EStat,float> ReadWeaponStats(WeaponStatSpec[] specs)
    {
        if (specs == null) return null;
        if (specs.Length > 10) throw new InvalidDataException("Too many weapon stats");
        var d = new Dictionary<EStat,float>();
        foreach (var v in specs)
        {
            if (v == null || !Enum.TryParse(v.stat,false,out EStat stat) || stat.ToString()!=v.stat ||
                !WeaponStatRange(stat,v.amount) || d.ContainsKey(stat))
                throw new InvalidDataException("Invalid authored weapon stat");
            d.Add(stat,v.amount);
        }
        return d;
    }
    private static List<StatModifier> ReadWeaponUpgrades(WeaponUpgradeSpec[] specs)
    {
        if (specs.Length == 0 || specs.Length > 32) throw new InvalidDataException("Invalid upgrade list");
        var result = new List<StatModifier>();
        foreach (var v in specs)
        {
            if (v == null || !Enum.TryParse(v.stat,false,out EStat stat) || stat.ToString()!=v.stat ||
                !WeaponStatRange(stat,1f) || !Enum.TryParse(v.mode,false,out EStatModifyType mode) ||
                mode.ToString()!=v.mode || !Enum.IsDefined(typeof(EStatModifyType),mode) ||
                !Finite(v.amount,-10f,100f))
                throw new InvalidDataException("Invalid authored weapon upgrade");
            result.Add(new StatModifier { stat=stat, modifyType=mode, modification=v.amount });
        }
        return result;
    }
    private static bool KnownEffect""",'weapon data validation')
    s=one(s,'effect == "chainsaw";\n    private static EWeapon TemplateWeapon','effect == "chainsaw" || effect == "bluetooth" || effect == "basic";\n    private static EWeapon TemplateWeapon','known host effects')
    s=one(s,'effect == "chainsaw" ? EWeapon.Sword : EWeapon.LightningStaff;','effect == "chainsaw" ? EWeapon.Sword : effect == "bluetooth" ? EWeapon.BluetoothDagger : effect == "basic" ? EWeapon.Revolver : EWeapon.LightningStaff;','native templates')
    s=one(s,'(!string.IsNullOrEmpty(c.jump) && !Text(c.jump, 120))','(!string.IsNullOrEmpty(c.jump) && !Text(c.jump, 120)) || (!string.IsNullOrEmpty(c.fall) && !Text(c.fall, 120))','fall validation')
    s=one(s,'run = null, jump = null, surf = null;','run = null, jump = null, fall = null, surf = null;','fall variable')
    s=one(s,'if (clip.name == c.jump) jump = clip;','if (clip.name == c.jump) jump = clip; if (clip.name == c.fall) fall = clip;','fall loading')
    s=one(s,'(!string.IsNullOrEmpty(c.jump) && jump == null)','(!string.IsNullOrEmpty(c.jump) && jump == null) || (!string.IsNullOrEmpty(c.fall) && fall == null)','fall availability')
    s=one(s,'character.jumpAnimation = jump;','character.jumpAnimation = jump; character.fallAnimation = fall;','fall assignment')
    a='            var weapon = CreateWeapon(id, w, source, weaponIcon != null ? weaponIcon : baseWeapon.icon);'
    s=one(s,a,a+"""
#if UNITY_IOS && !UNITY_EDITOR
            if (!string.IsNullOrEmpty(w.projectileVisual) && Text(w.projectileVisual,120) && (w.effect == "arrow" || w.effect == "fireball" || w.effect == "bluetooth" || w.effect == "basic"))
            {
                var projectileVisual = bundle.LoadAsset<GameObject>(w.projectileVisual);
                if (IosProjectileVisuals.Valid(projectileVisual)) weapon.iosProjectileVisual = projectileVisual;
                else Debug.LogWarning("IOS_PROJECTILE_VISUAL_UNAVAILABLE: " + id);
            }
#endif""",'projectile visual loading')
    return s
def external_animator(s):
    if s.count('public sealed class OpenBonkExternalAnimator : MonoBehaviour')!=1 or s.count('time = (time + Time.deltaTime * MyTime.timeScale * animator.speed) % next.length;')!=1:
        raise ValueError('Unexpected pinned external animator')
    return (HERE/'IosExternalAnimator.cs').read_text()
def projectile_data(s):
    return one(s,'    public AudioClip swingSound;','    public AudioClip swingSound;\n    public GameObject iosProjectileVisual;\n    public Dictionary<EStat,float> iosBaseStats;\n    public float iosProjectileRadius, iosExplosionRadius;','weapon visual')
def weapon_data(s):
    a='\t\t\t{ EStat.CritDamage, 0f }\n\t\t};'
    return one(s,a,a+'\n#if UNITY_IOS && !UNITY_EDITOR\n\t\tif (this is OpenBonkLuaWeaponData external && external.iosBaseStats != null)\n\t\t\tforeach (var entry in external.iosBaseStats) if (baseStats.ContainsKey(entry.Key)) baseStats[entry.Key]=entry.Value;\n#endif','authored weapon base stats')
def weapon_session(s):
    s=add_library(p_invoke(s),'OpenBonkLuaWeaponSession')
    return one(s,'data.effect == "fireball" || data.effect == "arrow" || data.effect == "chainsaw"','data.effect == "fireball" || data.effect == "arrow" || data.effect == "chainsaw" || data.effect == "bluetooth" || data.effect == "basic"','native projectile dispatch')
def attack(s):
    a='\t\t\tprojectile.Set(weaponBase, this, projectileIndex);'
    return one(s,a,'#if UNITY_IOS && !UNITY_EDITOR\n\t\t\tif (weaponBase.weaponData is OpenBonkLuaWeaponData external)\n\t\t\t{\n\t\t\t\tif (external.iosProjectileRadius>0f) projectile.projectileRadius=external.iosProjectileRadius;\n\t\t\t\tif (external.iosExplosionRadius>0f && projectile is ProjectileExploding exploding) exploding.explosionRadius=external.iosExplosionRadius;\n\t\t\t}\n#endif\n'+a+'\n#if UNITY_IOS && !UNITY_EDITOR\n\t\t\tIosProjectileVisuals.Apply(projectile.gameObject, prefabProjectile, weaponBase);\n#endif','projectile visual hook')
def skin(s):
    s=one(s,'    private static GameObject selectedPrefab;\n    private static int selectedCharacter = -1;', '''    private static readonly Dictionary<int,GameObject> selectedPrefabs = new Dictionary<int,GameObject>();
    private static readonly Dictionary<int,IosJiggleRig.Bone[]> jiggle = new Dictionary<int,IosJiggleRig.Bone[]>();
    private static readonly List<AssetBundle> activeBundles = new List<AssetBundle>();
    public static void AttachPhysics(ECharacter character, GameObject instance)
    {
        if (jiggle.TryGetValue((int)character, out var bones)) IosJiggleRig.Attach(instance,bones);
    }''','skin state')
    s=one(s,'        public string[] materialPaths;','        public string[] materialPaths;\n        public IosJiggleRig.Bone[] jiggleBones;','skin metadata')
    a=s.index('            selectedPrefab = null;')
    b=s.index('\n        }\n#endif',a)
    s=s[:a]+'''            selectedPrefabs.Clear();
            jiggle.Clear();
            retiredBundles.AddRange(activeBundles);
            activeBundles.Clear();'''+s[b:]
    a=s.index('        if (!scanned)');b=s.index('    private static string Key',a)
    s=s[:a]+'''        if (Application.platform == RuntimePlatform.IPhonePlayer && IosModPackages.VanillaSession) return null;
        if (!scanned)
        {
            scanned = true;
            try
            {
                Directory.CreateDirectory(ModsDirectory);
                string selection = Path.Combine(ModsDirectory, "active.txt");
                string[] names;
                if (File.Exists(selection))
                {
                    if (new FileInfo(selection).Length > 4096) throw new InvalidDataException("Invalid skin selection");
                    names = File.ReadAllLines(selection);
                }
                else
                {
                    string[] zips = Directory.GetFiles(ModsDirectory, "*.zip", SearchOption.TopDirectoryOnly);
                    names = zips.Length == 1 ? new[] {Path.GetFileName(zips[0])} : Array.Empty<string>();
                }
                var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                long total = 0;
                foreach (string raw in names)
                {
                    if (activeBundles.Count >= 3 || retiredBundles.Count + activeBundles.Count >= 6) break;
                    string name = raw.Trim();
                    if (!IosModPackages.SafeLeaf(name) || !seen.Add(name)) continue;
                    try
                    {
                        string path = Path.Combine(ModsDirectory, name);
                        var info = new FileInfo(path);
                        if (!info.Exists || info.Length > MaxBundle || total + info.Length > 96L*1024*1024) continue;
                        total += info.Length;
                        LoadLocal(path);
                        activeBundles.Add(loadedBundle); loadedBundle = null;
                    }
                    catch (Exception e)
                    {
                        if (loadedBundle != null) { loadedBundle.Unload(true); loadedBundle = null; }
                        Debug.LogWarning("IOS_SKIN_IGNORED: " + e.GetType().Name);
                    }
                }
            }
            catch (Exception e) { Debug.LogWarning("IOS_SKIN_SELECTION_FAILED: " + e.GetType().Name); }
        }
        return selectedPrefabs.TryGetValue((int)character, out var found) ? found : null;
    }

'''+s[b:]
    s=one(s,'            selectedCharacter = skin.eCharacter;\n            selectedPrefab = prefab;\n            Debug.Log("IOS_SKIN_LOADED: character=" + selectedCharacter + " meshes=" + renderers.Length);','''            if (selectedPrefabs.ContainsKey(skin.eCharacter)) throw new InvalidDataException("One enabled skin per character");
            selectedPrefabs.Add(skin.eCharacter,prefab);
            if (skin.jiggleBones != null) jiggle[skin.eCharacter]=skin.jiggleBones;
            Debug.Log("IOS_SKIN_LOADED: character=" + skin.eCharacter + " meshes=" + renderers.Length);''','skin registration')
    return s
def apply(assets, native=True, launcher_artwork=False):
    root=assets/'Scripts'/'Assembly-CSharp'
    def read(n):
        matches=list(root.rglob(n))
        if len(matches)!=1: raise ValueError(f"{n}: missing/duplicate")
        return matches[0],matches[0].read_text()
    changes={}
    def update(n,transform):
        p,s=read(n);changes[p]=transform(s)
    update('AndroidLuaMods.cs',lua)
    update('AndroidContentMods.cs',content)
    update('OpenBonkExternalAnimator.cs',external_animator)
    update('OpenBonkLuaWeaponData.cs',projectile_data)
    update('WeaponData.cs',weapon_data)
    update('WeaponAttack.cs',attack)
    update('OpenBonkExternalCharacterData.cs',lambda s:one(s,'    public float modelScale = 1f;','    public float modelScale = 1f;\n    public IosJiggleRig.Bone[] iosJiggleBones;\n    public AnimationClip fallAnimation;','custom character jiggle/fall'))
    update('OpenBonkLuaWeaponSession.cs',weapon_session)
    update('OpenBonkLuaItemSession.cs',lambda s:add_library(p_invoke(s),'OpenBonkLuaItemSession'))
    update('MyPlayer.cs',lambda s:one(s,GUARD+'\n\t\t\tAndroidLuaMods.ApplySpawnTomes(inventory);',IOS+'\n\t\t\tAndroidLuaMods.ApplySpawnTomes(inventory);','spawn tomes'))
    # Only proven stats and starting tome hooks in API 1/2; no arbitrary scripts.
    update('IosSkinMods.cs',skin)
    update('PlayerRenderer.cs',lambda s:one(s,'\t\trendererObject = Instantiate(visualPrefab, transform);','\t\trendererObject = Instantiate(visualPrefab, transform);\n\t\tif (usingIosSkin) IosSkinMods.AttachPhysics(characterData.eCharacter, rendererObject);\n\t\telse if (characterData is OpenBonkExternalCharacterData custom) IosJiggleRig.Attach(rendererObject, custom.iosJiggleBones);','jiggle instance'))
    update('IosLeaderboard.cs',lambda s:one(one(s,'if (settings == null || !Enum.IsDefined(typeof(ECharacter), character)) return;','if (settings == null || IosModPackages.HasGameplayMods || !Enum.IsDefined(typeof(ECharacter), character)) return;','gameplay mod leaderboard'), 'if (settings == null || settings.playerName != runName || !Configured) return;','if (settings == null || settings.playerName != runName || !Configured || IosModPackages.HasGameplayMods) return;','gameplay mod submission'))
    for n in ('IosModPackages.cs','IosJiggleRig.cs','IosProjectileVisuals.cs'):
        p=root/n
        if p.exists(): raise ValueError("Already patched")
        changes[p]=(HERE/n).read_text()
    if native:
        p=assets/'Plugins/iOS/IosSkinPicker.mm'
        if not p.exists(): raise ValueError("Missing launcher")
        changes[p]=(HERE/'IosSkinPicker.mm').read_text()
    for p,s in changes.items(): p.write_text(s)
    if native:
        from launcher_artwork import install_artwork
        install_artwork(assets, local=HERE/"launcher-art", enabled=launcher_artwork)
    print("IOS_MOD_EXPANSION_PATCH_OK",len(changes))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('assets',type=Path);p.add_argument('--launcher-artwork',action='store_true');a=p.parse_args();apply(a.assets,launcher_artwork=a.launcher_artwork)
