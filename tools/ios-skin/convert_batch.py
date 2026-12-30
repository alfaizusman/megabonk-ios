#!/usr/bin/env python3
"""Convert compatible direct skins and independent visual models from a supplied mod ZIP."""
import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from inspect_skin import inspect
from visual_extract import stage, BLOCKED, MAX_MODEL_BYTES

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

CHARACTERS = ("Fox","Calcium","SirOofie","Cl4nk","Megachad","Ogre","Robinette","Athena","Birdo","Bush","Bandit","Monke","Noelle","TonyMcZoom","Amog","Spaceman","Ninja","Vlad","Dicehead","SirChadwell","Roberto")

def character_id(value):
    value=str(value)
    if value in CHARACTERS:return CHARACTERS.index(value)
    if value.isdecimal() and 0<=int(value)<len(CHARACTERS):return int(value)
    raise argparse.ArgumentTypeError("Choose a vanilla character name or ID 0-20")

def describe(selected,skipped):
    return {"compatible":[{"manifest":x["source_manifest"],"skin":x["skin"],"kind":x["kind"],
        "character":x["record"]["character"],"target":x["record"]["target"]} for x in selected],"skipped":skipped}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=pathlib.Path)
    p.add_argument("--manifest",default="",help="One exact .custom.json path; blank discovers compatible manifests in every folder")
    p.add_argument("--model-target",default="SirOofie",type=character_id,help="Vanilla character for extracted full-character visuals. Regular soloSkin targets are unchanged.")
    p.add_argument("--plan-only",action="store_true")
    p.add_argument("--assetripper",type=pathlib.Path)
    p.add_argument("--unity",type=pathlib.Path)
    p.add_argument("--work",type=pathlib.Path,help="new local work directory for converted ZIPs")
    a=p.parse_args()
    archive=a.archive.resolve(strict=True)
    if a.plan_only:
        with tempfile.TemporaryDirectory(prefix="skin-plan-") as tmp:
            selected,skipped=stage(archive,tmp,a.manifest,a.model_target)
            print(json.dumps(describe(selected,skipped),indent=2))
        return
    if not all((a.assetripper,a.unity,a.work)):
        p.error("--assetripper, --unity and --work are required to convert")
    work=a.work.resolve();work.mkdir(mode=0o700)
    normalized=work/"normalized";normalized.mkdir()
    output=work/"output";output.mkdir()
    selected,skipped=stage(archive,normalized,a.manifest,a.model_target)
    print(json.dumps(describe(selected,skipped),indent=2),flush=True)
    reports=[]
    for i,x in enumerate(selected,1):
        r=x["record"]
        local=work/f"variant-{i:02d}"
        try:
            # Preserve the proven converter; it sees only a regular soloSkin
            # package (original visual skin or verified isolated visual model).
            subprocess.run([sys.executable,str(HERE/"convert_skin.py"),str(x["archive"]),"--assetripper",str(a.assetripper.resolve()),"--unity",str(a.unity.resolve()),"--work",str(local),"--manifest",r["manifest"]],check=True)
            source=local/"converted-skin.zip"
            report=inspect(source)
            check=report["records"][0]
            if len(report["records"])!=1 or check.get("target_platform")!=9 or not check.get("all_references_resolved") or SHADER not in check.get("shaders",[]):
                raise RuntimeError("Converted ZIP failed iOS shader/reference check")
            if x["kind"]!="soloSkin" and BLOCKED.intersection(check.get("objects",{})):
                raise RuntimeError("Extracted visual-only model contains an unsupported object")
            with zipfile.ZipFile(source) as z:
                if source.stat().st_size>MAX_MODEL_BYTES or z.getinfo(check["bundle"]).file_size>MAX_MODEL_BYTES:
                    raise RuntimeError("Converted skin exceeds the existing iOS importer 64 MiB limit")
            dest=output/output_name(r,i)
            shutil.copyfile(source,dest)
            report["source_manifest"]=x["source_manifest"];report["kind"]=x["kind"];report["artifact"]=dest.name
            reports.append(report)
        except (subprocess.CalledProcessError,ValueError,RuntimeError,OSError) as ex:
            skipped.append({"manifest":x["source_manifest"],"skin":x["skin"],"reason":"Conversion failed: "+str(ex)[:200]})
            print(f"SKIN_VARIANT_SKIPPED: {x['skin']}",flush=True)
    (output/"conversion-report.json").write_text(json.dumps({"converted":reports,"skipped":skipped},indent=2)+"\n")
    if not reports:raise RuntimeError("No skin variants rebuilt successfully; inspect conversion report and Unity logs")
    print(f"SKIN_BATCH_CONVERSION_PASSED: {len(reports)} iOS ZIP(s); {len(skipped)} skipped")
if __name__=="__main__":main()
