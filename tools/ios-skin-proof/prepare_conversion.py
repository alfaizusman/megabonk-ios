#!/usr/bin/env python3
"""Prepare a disposable, locally recovered Unity project for a soloSkin rebuild."""
import argparse
import json
import pathlib
import shutil
import zipfile
from inspect_skin import inspect, asset_refs, normalized

def prepare(archive, project, output, manifest=None):
    archive, project, output = map(pathlib.Path, (archive, project, output))
    project = project.resolve(strict=True)
    output = output.resolve()
    if not (project/"ProjectSettings/ProjectVersion.txt").is_file():
        raise ValueError("Expected an AssetRipper recovered Unity project")
    if output.exists():
        raise ValueError("Output must be a new directory")
    if output.is_relative_to(project):
        raise ValueError("Output must be separate from the Unity project")
    report=inspect(archive)
    candidates=[r for r in report["records"] if r["kind"]=="soloSkin" and r.get("all_references_resolved")]
    if manifest is not None: candidates=[r for r in candidates if r["manifest"]==manifest]
    if len(candidates)!=1:
        raise ValueError("Choose exactly one validated soloSkin manifest (--manifest)")
    r=candidates[0]
    with zipfile.ZipFile(archive) as z:
        skin=json.loads(z.read(r["manifest"]))["soloSkin"]
    refs=asset_refs(skin)
    by_rel={}
    for f in (project/"Assets").rglob("*"):
        if f.is_file():
            name=f.relative_to(project).as_posix()
            key=name.casefold()
            if key in by_rel: raise ValueError("Ambiguous recovered path: "+name)
            by_rel[key]=name
    address=[normalized(p).lower() for p,_ in refs]
    actual=[by_rel.get(p.casefold()) for p,_ in refs]
    if any(p is None for p in actual):
        raise ValueError("AssetRipper did not preserve expected asset paths: "+str([p for (p,_),v in zip(refs,actual) if v is None]))
    bundle_name=pathlib.PurePosixPath(r["bundle"]).name.lower()
    if not bundle_name.isascii() or not all(c.isalnum() or c in "-_." for c in bundle_name):
        raise ValueError("Unsupported bundle basename")
    plan={"bundleName":bundle_name,"outputDirectory":str(output),"paths":actual,
        "addresses":address,"prefab":actual[0],"icon":actual[1],"materials":actual[2:],"fallbackShader":True}
    editor=project/"Assets/Editor"
    editor.mkdir(exist_ok=True)
    target=editor/"BuildSkinBundle.cs"
    if target.exists() or (project/"skin-conversion-plan.json").exists():
        raise ValueError("Conversion already prepared")
    shader=project/"Assets/GeneratedSkinShaders/SkinPreview.shader"
    if shader.exists(): raise ValueError("Conversion shader already exists")
    shader.parent.mkdir(exist_ok=True)
    shutil.copyfile(pathlib.Path(__file__).with_name("SkinPreview.shader"),shader)
    shutil.copyfile(pathlib.Path(__file__).with_name("BuildSkinBundle.cs"),target)
    (project/"skin-conversion-plan.json").write_text(json.dumps(plan,indent=2)+"\n")
    return plan

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=pathlib.Path)
    p.add_argument("project",type=pathlib.Path)
    p.add_argument("output",type=pathlib.Path)
    p.add_argument("--manifest")
    a=p.parse_args()
    print(json.dumps(prepare(a.archive,a.project,a.output,a.manifest),indent=2))
if __name__=="__main__":main()
