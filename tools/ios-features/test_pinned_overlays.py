#!/usr/bin/env python3
"""Pinned-source integration check. Never downloads game data or runs Unity."""
from pathlib import Path
import argparse, os, re, shutil, subprocess, sys, tempfile, textwrap, urllib.request

HERE = Path(__file__).resolve().parent
CORE = "4d66eed8090a63bdc9bdab89f041afe734e63120"
RUNTIME = "474fccbc3dabfa056ff2cf42cb2f278a7a5ea683"
UPSTREAM = "https://raw.githubusercontent.com/alfaizusman/megabonk-ios/"
CORE_FILES = ["AndroidNativeInput.cs", "AndroidTouchControls.cs", "PlayerInput.cs", "MainMenu.cs", "UiManager.cs", "SaveManager.cs", "PlayerRenderer.cs"]
RUNTIME_FILES = ["apply_runtime_patch.py", "test_runtime_patch.py", "IosSkinMods.cs", "IosSkinPicker.mm"]
EXTRA_CORE = ["OpenBonkExternalAnimator.cs","OpenBonkLuaWeaponData.cs","WeaponData.cs","Assets/Scripts/Inventory__Items__Pickups/Weapons/Attacks/WeaponAttack.cs","OpenBonkExternalCharacterData.cs","AndroidLuaMods.cs","AndroidContentMods.cs","OpenBonkLuaWeaponSession.cs","OpenBonkLuaItemSession.cs","Assets/Scripts/Actors/Player/MyPlayer.cs"]


def fetch(ref, relative, local):
    if local is not None:
        return (local / ref / relative).read_bytes()
    # Every URL is an exact, pinned source-code file in the user's source repo.
    assert relative.endswith((".cs", ".py", ".mm"))
    req = urllib.request.Request(UPSTREAM + ref + "/" + relative, headers={"User-Agent":"Megabonk-iOS-source-check/1"})
    with urllib.request.urlopen(req, timeout=45) as response:
        raw = response.read(2 * 1024 * 1024 + 1)
    if not raw or len(raw) > 2 * 1024 * 1024:
        raise RuntimeError("Invalid source file size")
    return raw

def run(*args, cwd=None, env=None):
    subprocess.run([str(a) for a in args], cwd=cwd, env=env, check=True)

def prep_touch(workflow, root):
    # Execute the exact previously tested touch-input step from the selected
    # workflow, on a small source-only fixture. ProjectSettings is a stub.
    marker = '      - name: Restore iOS touch input and add device diagnostics\n        run: |\n'
    source = workflow.read_text()
    assert source.count(marker) == 2
    body = source.split(marker, 1)[1].split("\n      - name:", 1)[0]
    body = textwrap.dedent(body)
    assert "python3 - work/workspace/Assets/Scripts <<'PYEOF'" in body and body.rstrip().endswith("PYEOF")
    run("bash", "-c", body, cwd=root)
    touch = root / "work/workspace/Assets/Scripts/Assembly-CSharp/AndroidTouchControls.cs"
    text=touch.read_text()
    # Only two controller polish substitutions affect this file before HUD patch.
    # Verify the source workflow still contains these exact pre-existing anchors.
    old="        bool shouldShow = enabled && canPlay;"
    new="""        bool hideForController = IosNativeInput.Connected &&
                                  SaveManager.Instance?.config?.cfControlSettings?.auto_hide_touch == 1;
        bool shouldShow = enabled && canPlay && !hideForController;"""
    old2="if (enabled && inRun) stick.TrackWhileHidden();"
    new2="if (enabled && inRun && !hideForController) stick.TrackWhileHidden();"
    for previous, next_value in [(old,new),(old2,new2)]:
        assert previous in source and next_value.splitlines()[-1].strip() in source
        assert text.count(previous)==1
        text=text.replace(previous,next_value)
    touch.write_text(text)

def duo(workflow, assets):
    """Apply the optional iPhone Duo overlay to the exact prepared sources."""
    source = workflow.read_text()
    # The preflight and Mac jobs must generate the same resolution helper.
    copies = [re.sub(r"(?m)^ {10}", "", part.split("\n          '''\n", 1)[0]) + "\n"
              for part in source.split("video_code = '''")[1:]]
    assert len(copies) == 2 and copies[0] == copies[1]
    (assets / "Scripts/IosMobileVideo.cs").write_text(copies[0])
    run(sys.executable, "-B", HERE / "duo/apply_duo.py", assets)
    again = subprocess.run([sys.executable, "-B", str(HERE / "duo/apply_duo.py"), str(assets)], capture_output=True)
    assert again.returncode != 0, "Duo overlay must refuse to apply twice"
    from tree_sitter import Language, Parser
    import tree_sitter_c_sharp
    parser = Parser(Language(tree_sitter_c_sharp.language()))
    for name in ["IosMobileVideo.cs", "IosDuoScreen.cs", "AndroidTouchControls.cs"]:
        path = next(assets.rglob(name))
        if parser.parse(path.read_bytes()).root_node.has_error:
            raise RuntimeError("C# Duo syntax error: " + name)
    print("IOS_DUO_PINNED_SOURCE_OK", flush=True)


def syntax(assets):
    from tree_sitter import Language, Parser
    import tree_sitter_c_sharp, tree_sitter_objc
    parser=Parser(Language(tree_sitter_c_sharp.language()))
    names=["UiManager.cs","AndroidTouchControls.cs","IosSafeArea.cs","IosSafeAreaEditorCheck.cs","MainMenu.cs","PlayerRenderer.cs","IosLeaderboard.cs","IosLeaderboardPanel.cs","IosLeaderboardConfig.cs","SaveManager.cs","IosProgressBackup.cs"]
    for name in names:
        files=list(assets.rglob(name))
        assert len(files)==1, name
        if parser.parse(files[0].read_bytes()).root_node.has_error:
            raise RuntimeError("C# syntax error: "+name)
    parser=Parser(Language(tree_sitter_objc.language()))
    # Normalize the SDK's NS_ENUM macro and C linkage, which aren't part of
    # this parser's Objective-C grammar. Actual SDK compilation is still separate.
    data=(assets/"Plugins/iOS/IosSkinPicker.mm").read_bytes().replace(b'extern "C" ',b'')
    data=re.sub(rb'typedef NS_ENUM\(NSInteger,\s*(\w+)\)\s*\{([^}]+)\};',rb'typedef enum {\2} \1;',data)
    if parser.parse(data).root_node.has_error:
        raise RuntimeError("Native source syntax error")
    print("IOS_FEATURE_SYNTAX_OK: eleven C# sources and native launcher",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("workflow", type=Path)
    p.add_argument("--source-cache", type=Path, help="Optional exact pinned local source fixture (no network)")
    p.add_argument("--keep", type=Path, help="Copy the prepared sources here for inspection")
    a=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="megabonk-source-only-") as tmp:
        root=Path(tmp); workspace=root/"work/workspace"; assets=workspace/"Assets"
        scripts=assets/"Scripts/Assembly-CSharp"; scripts.mkdir(parents=True)
        settings=workspace/"ProjectSettings"; settings.mkdir()
        (settings/"ProjectSettings.asset").write_text("  activeInputHandler: 0\n")
        for name in CORE_FILES:
            (scripts/name).write_bytes(fetch(CORE,"unity/OpenBonk/Assets/Scripts/Assembly-CSharp/"+name,a.source_cache))
        for name in EXTRA_CORE:
            path=scripts/name; path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(fetch(CORE,"unity/OpenBonk/Assets/Scripts/Assembly-CSharp/"+name,a.source_cache))
        runtime=root/"runtime"; runtime.mkdir()
        for name in RUNTIME_FILES:
            (runtime/name).write_bytes(fetch(RUNTIME,"tools/ios-skin-proof/runtime/"+name,a.source_cache))
        prep_touch(a.workflow.resolve(),root)
        run(sys.executable,"-B",runtime/"test_runtime_patch.py",scripts/"PlayerRenderer.cs","-v")
        run(sys.executable,"-B",runtime/"apply_runtime_patch.py",scripts,"--assets",assets)
        env=dict(os.environ, LEADERBOARD_API_URL="https://megabonk-ios-leaderboard.example.workers.dev")
        run(sys.executable,"-B",HERE/"apply_features.py",assets,env=env)
        syntax(assets)
        run(sys.executable,"-B",HERE/"mod-expansion"/"apply_mods.py",assets)
        syntax(assets)
        from tree_sitter import Language, Parser
        import tree_sitter_c_sharp
        parser=Parser(Language(tree_sitter_c_sharp.language()))
        for name in EXTRA_CORE+["IosModPackages.cs","IosJiggleRig.cs","IosSkinMods.cs","IosProjectileVisuals.cs"]:
            files=list(assets.rglob(Path(name).name));assert len(files)==1,name
            if parser.parse(files[0].read_bytes()).root_node.has_error:raise RuntimeError("C# expansion syntax error: "+name)
        print("IOS_PINNED_SOURCE_MOD_EXPANSION_OK (source-only; no game data)",flush=True)
        duo(a.workflow.resolve(),assets)
        if a.keep: shutil.copytree(assets,a.keep)

if __name__=="__main__":main()
