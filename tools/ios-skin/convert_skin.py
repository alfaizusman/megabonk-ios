#!/usr/bin/env python3
"""Local-only conversion experiment: recover, rebuild, and verify one soloSkin."""
import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import zipfile
from inspect_skin import inspect, bundle_summary
from prepare_conversion import prepare

HERE=pathlib.Path(__file__).resolve().parent

def package(archive, record, bundle_file, output, require_preview_shader=False):
    with zipfile.ZipFile(archive) as z:
        manifest=z.read(record["manifest"])
        skin=json.loads(manifest)["soloSkin"]
    raw=pathlib.Path(bundle_file).read_bytes()
    detail=bundle_summary(raw,skin)
    if detail["target_platform"]!=9 or not detail["all_references_resolved"]:
        raise ValueError("Rebuilt bundle is not iOS or has missing assets")
    if require_preview_shader and "MegabonkIOS/SkinPreviewV2" not in detail.get("shaders",[]):
        raise ValueError("Expected bounded iOS skin shader is missing")
    for typ in ("Mesh","SkinnedMeshRenderer","AnimationClip"):
        if detail["objects"].get(typ,0)<record["objects"].get(typ,0):
            raise ValueError("Recovered "+typ+" count regressed")
    output=pathlib.Path(output)
    with zipfile.ZipFile(output,"x",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(record["manifest"],manifest)
        z.writestr(record["bundle"],raw)
    return detail

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=pathlib.Path)
    p.add_argument("--assetripper",required=True,type=pathlib.Path)
    p.add_argument("--unity",required=True,type=pathlib.Path)
    p.add_argument("--work",required=True,type=pathlib.Path,help="new private working directory")
    p.add_argument("--manifest",help="exact manifest path for multi-skin ZIP")
    p.add_argument("--runtime-compile-probe",action="store_true",help="compile the standalone runtime loader in the recovered project")
    a=p.parse_args(); work=a.work.resolve()
    report=inspect(a.archive)
    candidates=[r for r in report["records"] if r["kind"]=="soloSkin" and r.get("all_references_resolved")]
    if a.manifest: candidates=[r for r in candidates if r["manifest"]==a.manifest]
    if len(candidates)!=1: p.error("Choose one valid soloSkin manifest")
    r=candidates[0]
    if r["objects"].get("AudioClip") or r["objects"].get("VideoClip"):
        p.error("Only visual skins without embedded audio/video are supported")
    work.mkdir(mode=0o700)
    inp=work/"input";inp.mkdir()
    with zipfile.ZipFile(a.archive) as z:
        (inp/pathlib.PurePosixPath(r["bundle"]).name).write_bytes(z.read(r["bundle"]))
    recovered=work/"recovered"
    subprocess.run([sys.executable,str(HERE/"export_skin_local.py"),"--game",str(inp),"--assetripper",str(a.assetripper.resolve()),"--output",str(recovered)],check=True)
    project=recovered/"ExportedProject"; out=work/"bundles"
    if a.runtime_compile_probe:
        scripts=project/"Assets/Scripts/Assembly-CSharp"
        scripts.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(HERE/"runtime/IosSkinMods.cs",scripts/"IosSkinMods.cs")
        # This enum is only for the standalone probe, never the real game.
        (scripts/"SkinProbeECharacter.cs").write_text("public enum ECharacter { Fox = 0, Calcium = 1, SirOofie = 2 }\n")
    plan=prepare(a.archive,project,out,r["manifest"])
    subprocess.run([str(a.unity.resolve()),"-batchmode","-nographics","-quit","-projectPath",str(project),"-buildTarget","iOS","-executeMethod","BuildSkinBundle.Run","-logFile",str(work/"unity.log")],check=True)
    if a.runtime_compile_probe and "IOS_SKIN_LOADER_COMPILED" not in (work/"unity.log").read_text(errors="replace"):
        raise RuntimeError("Runtime loader compile marker missing")
    result=work/"converted-skin.zip"
    detail=package(a.archive,r,out/plan["bundleName"],result,require_preview_shader=True)
    print(json.dumps({"output":str(result),"bundle":detail},indent=2))
if __name__=="__main__":main()
