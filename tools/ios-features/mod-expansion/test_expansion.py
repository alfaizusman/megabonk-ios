"""Source contract regressions, no game data or third-party mods."""
import unittest, tempfile
from pathlib import Path
from apply_mods import lua,content,skin,one,external_animator
from jiggle_manifest import patch_converter
HERE=Path(__file__).resolve().parent
class Tests(unittest.TestCase):
    def test_native_sdk_contract(self):
        text=(HERE/'IosSkinPicker.mm').read_text()
        for token in ('PickerGameplay','enabled.txt','active.txt','ModPackages','Fully close and reopen','skinSelectionGeneration++','names.count >= 3','current.count>=(gameplay?4:3)','seekToEndReturningOffset:'):
            self.assertIn(token,text)
        self.assertNotIn('@try',text)
        for token in ('MegabonkModsController','Search installed mods','MegabonkToggle','SelectionFeedback','setArtTheme','TransitionCrossDissolve','UIBackgroundConfiguration','deletePackage:','packageURL:','SafeLeaf(name)','Play without mods','vanilla-next.txt','vanilla-active.txt','github.com/alfaizusman/megabonk-ios','Data/Raw/MegabonkLauncher','CFBundleVersion','self.gameplayChanged'):
            self.assertIn(token,text)
        self.assertNotIn('shown++ >= 12',text)
        self.assertNotIn('UIAlertControllerStyleActionSheet',text)
        a=text.index('- (BOOL)deletePackage:(NSString *)name gameplay:(BOOL)gameplay {')
        b=text.index('- (void)pickMod:',a)
        delete=text[a:b]
        self.assertLess(delete.index('setPackage:name gameplay:gameplay enabled:NO'),delete.index('removeItemAtURL:url'))
    def test_launcher_artwork(self):
        import base64, io, zipfile
        from launcher_artwork import parse_zip, jpeg_size, NAMES, install_artwork
        jpg=base64.b64decode("/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAQABADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDxuiiitjI//9k=")
        self.assertEqual(jpeg_size(jpg),(16,16))
        def pack(names):
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,"w") as z:
                for name in names: z.writestr(name,jpg)
            return buf.getvalue()
        self.assertEqual(set(parse_zip(pack(NAMES))),set(NAMES))
        with self.assertRaises(ValueError): parse_zip(pack(("home.jpg","skins.jpg","gameplay.jpg","../settings.jpg")))
        with self.assertRaises(ValueError): parse_zip(pack(NAMES+("extra.jpg",)))
        with self.assertRaises(ValueError): jpeg_size(b"not jpeg")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); local=root/"local"; local.mkdir()
            for name in NAMES: (local/name).write_bytes(jpg)
            self.assertEqual(len(install_artwork(root/"Assets",local=local)),4)
            for name in NAMES: self.assertEqual((root/"Assets"/"StreamingAssets"/"MegabonkLauncher"/name).read_bytes(),jpg)
    def test_vanilla_session_contract(self):
        runtime=(HERE/'IosModPackages.cs').read_text()
        self.assertIn('VanillaSession',runtime)
        self.assertIn('ReadVanillaRequest();\n            if (vanilla) return;',runtime)
        self.assertIn('File.Delete(request)',runtime)
        self.assertNotIn('File.Delete(listPath)',runtime)
        self.assertIn('IosModPackages.VanillaSession) return null',(HERE/'apply_mods.py').read_text())
    def test_bounded_package_contract(self):
        text=(HERE/'IosModPackages.cs').read_text()
        for token in ('enabled.Count >= 4','96L*1024*1024','OpenBonkContentArchive.Install','AndroidModPackageImporter.Install','FileAttributes.ReparsePoint','json["map"] != null','HasGameplayMods','Directory.Delete(root, true)'):
            self.assertIn(token,text)
    def test_physics_contract(self):
        text=(HERE/'IosJiggleRig.cs').read_text()
        for token in ('bones.Length > 24','Time.deltaTime','Vector3.ClampMagnitude','Quaternion.Inverse','Finite(spec.stiffness','transform.Find(spec.path)'):
            self.assertIn(token,text)
    def test_airborne_animation_contract(self):
        source=(HERE/'IosExternalAnimator.cs').read_text()
        for t in ('groundedTime >= .06f','fallPhase = true','Mathf.Min(time + dt, next.length)','airborne && next == jump','animator.runtimeAnimatorController = null'):
            self.assertIn(t,source)
        self.assertNotIn('time = (time + Time.deltaTime * MyTime.timeScale * animator.speed) % next.length;',source)
    def test_projectile_candidate_scope(self):
        # C# CS0136: a nested local may not reuse a name declared by the
        # enclosing block, even when that enclosing declaration comes later.
        source=(HERE/'apply_mods.py').read_text()
        block=source.split('WeaponData exactTemplate = null;',1)[1].split(",'projectile host')",1)[0]
        self.assertIn('var candidateProjectile =',block)
        self.assertIn('candidateProjectile.GetType() != required',block)
        self.assertNotIn('var projectile =',block)
        self.assertIn('bool projectile =',block)
    def test_projectile_scope_with_csharp_compiler(self):
        # The source-only Linux runner normally has a .NET SDK. Compile the
        # exact inserted iOS selection block with small API-shaped stubs so
        # lexical scope conflicts fail here, before the Unity/Mac build.
        import ast, shutil, subprocess
        if not shutil.which("dotnet"): self.skipTest("No local .NET SDK")
        sdk = subprocess.check_output(["dotnet","--version"],text=True).strip()
        major = int(sdk.split(".")[0])
        source = ast.parse((HERE/"apply_mods.py").read_text())
        blocks = [node.args[2].value for node in ast.walk(source) if isinstance(node,ast.Call)
                  and len(node.args)==4 and isinstance(node.args[3],ast.Constant)
                  and node.args[3].value=="projectile host" and isinstance(node.args[2],ast.Constant)]
        self.assertEqual(len(blocks),1)
        stubs = """
using System;
enum EWeapon { Bow }
class WeaponSpec { public string iosNativeEffect = "", effect = ""; }
class ProjectileBase { }
class ProjectileBluetooth : ProjectileBase { }
class ProjectileBasic : ProjectileBase { }
class ProjectileArrow : ProjectileBase { }
class ProjectileExploding : ProjectileBase { }
class Obj { public T GetComponent<T>() where T : class => null; }
class WeaponAttack { public Obj prefabProjectile; }
class WeaponData { public EWeapon eWeapon; public Obj attack; }
class DataManager {
    public static DataManager Instance = new DataManager();
    public WeaponData[] GetAllWeapons() => Array.Empty<WeaponData>();
}
static class Debug { public static void Log(string s) {} public static void LogWarning(string s) {} }
static class ScopeProof {
    static EWeapon TemplateWeapon(string s) => EWeapon.Bow;
    static bool Compile(WeaponSpec w) {
"""
        with tempfile.TemporaryDirectory(prefix="ios-projectile-scope-") as tmp:
            root=Path(tmp)
            (root/"Scope.cs").write_text(stubs + blocks[0] + "\nreturn projectile || chainsaw; } }\n")
            (root/"Scope.csproj").write_text(f'<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net{major}.0</TargetFramework><DefineConstants>UNITY_IOS</DefineConstants><NuGetAudit>false</NuGetAudit></PropertyGroup></Project>')
            (root/"NuGet.Config").write_text('<configuration><packageSources><clear /></packageSources></configuration>')
            result=subprocess.run(["dotnet","build","--nologo","--verbosity","quiet"],cwd=root,text=True,capture_output=True,timeout=90)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
    def test_projectile_visual_contract(self):
        source=(HERE/'IosProjectileVisuals.cs').read_text()
        for t in ('content.iosProjectileVisual','hostRenderers','r.enabled = false','trail.widthMultiplier','mesh.sharedMesh.vertexCount > 100000','t.Clear()','IOS_PROJECTILE_VISUAL_FALLBACK'):
            self.assertIn(t,source)
        self.assertNotIn('GetComponent<Collider>',source)
        self.assertNotIn('DamageFromPlayer',source)
    def test_exact_anchor(self):
        with self.assertRaises(ValueError):one('a a','a','b','test')
    def test_converter_patch_rejects_changed_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'visual_extract.py';p.write_text('different')
            with self.assertRaises(ValueError):patch_converter(p)
    def test_converter_patch_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'visual_extract.py';p.write_text('    overrides={}\n    before=model_info(env,skin["prefabPath"],strip=overrides)\nif kind=="model-only" or {"AudioClip","VideoClip"}.intersection(detail["objects"]):\n')
            patch_converter(p);s=p.read_text()
            self.assertIn('skin["jiggleBones"]=bones',s)
            self.assertIn('REMOVABLE_COLLIDERS',s)
if __name__=='__main__':unittest.main()
