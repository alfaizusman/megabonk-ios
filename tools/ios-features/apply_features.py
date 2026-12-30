#!/usr/bin/env python3
"""Apply isolated iOS feature overlays to a prepared Unity workspace."""
from pathlib import Path
import argparse, os, re, subprocess, sys

HERE=Path(__file__).resolve().parent
# Deploy mode intentionally uses one dedicated Workers service; the compiled
# client sends player-selected nicknames and scores to that service only.
ORIGIN=re.compile(r"^https://megabonk-ios-leaderboard\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.workers\.dev/?$",re.I)

def endpoint(value):
    value=value.strip()
    if value and not ORIGIN.fullmatch(value):
        raise ValueError("Use the dedicated megabonk-ios-leaderboard.*.workers.dev HTTPS origin from the deploy run, or leave it blank.")
    return value.rstrip("/").lower()

def command(folder,script,*args):
    subprocess.run([sys.executable,"-B",str(HERE/folder/script),*map(str,args)],check=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("assets",type=Path)
    a=p.parse_args()
    assets=a.assets.resolve()
    url=endpoint(os.environ.get("LEADERBOARD_API_URL",""))
    renderers=list((assets/"Scripts").rglob("PlayerRenderer.cs"))
    if len(renderers)!=1:raise ValueError("Expected one prepared PlayerRenderer.cs")
    scripts=renderers[0].parent
    # Works only on the already tested skin and controller preparation; no
    # wholesale scene/prefab or world camera modifications.
    if not (scripts/"IosSkinMods.cs").is_file():raise ValueError("Apply tested runtime skin overlay first")
    command("hud","test_safe_area_patch.py",assets)
    command("hud","patch_safe_area.py",assets)
    command("leaderboard","apply_leaderboard_patch.py",scripts,"--endpoint",url)
    command("launcher","test_launcher_patch.py",scripts/"SaveManager.cs",assets/"Plugins/iOS/IosSkinPicker.mm","-v")
    command("launcher","apply_launcher_patch.py",scripts,"--assets",assets)
    print("IOS_FEATURE_OVERLAYS_APPLIED")

if __name__=="__main__":main()
