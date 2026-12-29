#!/usr/bin/env python3
"""Convert compatible skin-only variants from a user-supplied archive."""
import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
from inspect_skin import inspect

HERE = pathlib.Path(__file__).resolve().parent
SHADER = "MegabonkIOS/SkinPreviewV2"
MAX_VARIANTS = 8

def select(report, manifest=""):
    records = report["records"]
    if manifest:
        records = [r for r in records if r.get("manifest") == manifest]
        if len(records) != 1:
            raise ValueError("Unknown manifest; inspect the ZIP to see exact paths")
    selected = [r for r in records if r.get("kind") == "soloSkin"]
    if not selected:
        raise ValueError("No soloSkin package: full custom characters are not supported")
    if len(selected) > MAX_VARIANTS:
        raise ValueError("Too many variants; choose one exact manifest")
    for r in selected:
        if not r.get("all_references_resolved"):
            raise ValueError("Unresolved skin references: " + r["manifest"])
        if r.get("target_platform") not in (19, 5, 9):
            raise ValueError("Unsupported bundle target: " + str(r.get("target")))
        classes = r.get("objects") or {}
        if classes.get("AudioClip") or classes.get("VideoClip"):
            raise ValueError("Skin converter accepts visual assets only, with no embedded audio or video")
    return selected

def output_name(record, index):
    stem = pathlib.PurePosixPath(record["manifest"]).name.removesuffix(".custom.json")
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip(".-")[:80] or "skin"
    return f"{index:02d}-{stem}-iOS.zip"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=pathlib.Path)
    p.add_argument("--manifest",default="",help="one exact .custom.json archive path; blank converts all soloSkin variants")
    p.add_argument("--plan-only",action="store_true")
    p.add_argument("--assetripper",type=pathlib.Path)
    p.add_argument("--unity",type=pathlib.Path)
    p.add_argument("--work",type=pathlib.Path,help="new local work directory for converted ZIPs")
    a=p.parse_args()
    archive=a.archive.resolve(strict=True)
    selected=select(inspect(archive),a.manifest)
    if a.plan_only:
        print(json.dumps([{"manifest":r["manifest"],"character":r["character"],"target":r["target"]} for r in selected],indent=2))
        return
    if not all((a.assetripper,a.unity,a.work)):
        p.error("--assetripper, --unity and --work are required to convert")
    work=a.work.resolve();work.mkdir(mode=0o700)
    output=work/"output";output.mkdir()
    reports=[]
    for i,r in enumerate(selected,1):
        local=work/f"variant-{i:02d}"
        subprocess.run([sys.executable,str(HERE/"convert_skin.py"),str(archive),"--assetripper",str(a.assetripper.resolve()),"--unity",str(a.unity.resolve()),"--work",str(local),"--manifest",r["manifest"]],check=True)
        target=output/output_name(r,i)
        shutil.copyfile(local/"converted-skin.zip",target)
        report=inspect(target)
        check=report["records"][0]
        if len(report["records"])!=1 or check.get("target_platform")!=9 or not check.get("all_references_resolved") or SHADER not in check.get("shaders",[]):
            raise RuntimeError("Converted ZIP failed iOS shader/reference check")
        reports.append(report)
    (output/"conversion-report.json").write_text(json.dumps(reports,indent=2)+"\n")
    print(f"SKIN_BATCH_CONVERSION_PASSED: {len(reports)} iOS ZIP(s)")
if __name__=="__main__":main()
