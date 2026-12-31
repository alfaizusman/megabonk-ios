#!/usr/bin/env python3
"""Retarget already converted, validated visual-only ZIP outputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import zipfile

from convert_batch import CHARACTERS, character_id

MAX_ZIP = 64 * 1024 * 1024
MAX_MANIFEST = 128 * 1024
GAMEPLAY_KINDS = {"experimental-content", "ready-content", "ready-lua"}


def unique_json(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError("Duplicate JSON member")
            result[k] = v
        return result
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError("Nonfinite JSON number")))


def valid_target(target):
    if type(target) is not int or not 0 <= target < len(CHARACTERS):
        raise ValueError("Invalid vanilla character target")
    return target


def safe_entry(info):
    parts = info.orig_filename.split("/")
    return (not info.is_dir() and "\\" not in info.orig_filename
            and all(p and p not in (".", "..") and ":" not in p
                    and not any(ord(c) < 32 or ord(c) == 127 for c in p) for p in parts)
            and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
            and not info.flag_bits & 1
            and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED))


def retarget_zip(path, target):
    """Change eCharacter only; prove the original iOS bundle bytes are unchanged."""
    valid_target(target)
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_ZIP:
        raise ValueError("Invalid converted skin ZIP")
    with zipfile.ZipFile(path) as src:
        infos = src.infolist()
        if len(infos) != 2 or not all(safe_entry(i) for i in infos):
            raise ValueError("Expected an isolated converted skin manifest and bundle")
        manifests = [i for i in infos if i.filename.endswith(".custom.json")]
        if len(manifests) != 1:
            raise ValueError("Expected exactly one .custom.json manifest")
        mp = manifests[0]
        bundle = next(i for i in infos if i is not mp)
        if (mp.filename.removesuffix(".custom.json").casefold() != bundle.filename.casefold()
                or mp.file_size > MAX_MANIFEST or not 0 < bundle.file_size <= MAX_ZIP
                or mp.file_size + bundle.file_size > MAX_ZIP + MAX_MANIFEST):
            raise ValueError("Invalid converted skin package layout")
        original_manifest = unique_json(src.read(mp))
        if not isinstance(original_manifest, dict) or not isinstance(original_manifest.get("soloSkin"), dict):
            raise ValueError("Only visual-only skins can be retargeted")
        skin = original_manifest["soloSkin"]
        original = valid_target(skin.get("eCharacter"))
        raw = src.read(bundle)  # bounded size and CRC checked by zipfile
        if original == target:
            return original
        skin["eCharacter"] = target
        new_manifest = json.dumps(original_manifest, ensure_ascii=True, indent=2).encode("utf-8")
        if len(new_manifest) > MAX_MANIFEST:
            raise ValueError("Updated skin metadata exceeds importer limit")
        # Close the input before replacing the archive, including on Windows.
    with tempfile.TemporaryDirectory(prefix=".retarget-", dir=path.parent) as td:
        temp = Path(td)/"skin.zip"
        with zipfile.ZipFile(temp, "x", compression=zipfile.ZIP_DEFLATED) as dst:
            dst.writestr(mp.filename, new_manifest)
            dst.writestr(bundle.filename, raw)
        if temp.stat().st_size > MAX_ZIP:
            raise ValueError("Retargeted ZIP exceeds importer size limit")
        with zipfile.ZipFile(temp) as check:
            if check.testzip() is not None or unique_json(check.read(mp.filename)) != original_manifest:
                raise ValueError("Retargeted archive metadata failed validation")
            if hashlib.sha256(check.read(bundle.filename)).digest() != hashlib.sha256(raw).digest():
                raise ValueError("Retargeted bundle changed unexpectedly")
        os.replace(temp, path)
    return original


def retarget_outputs(output, target):
    """Use the successful converter report as the allowlist; skip gameplay ZIPs."""
    valid_target(target)
    output = Path(output)
    report_path = output/"conversion-report.json"
    report = unique_json(report_path.read_bytes())
    rows = report["converted"]
    if not isinstance(rows, list):
        raise ValueError("Invalid conversion report")
    targets = []
    seen = set()
    for row in rows:
        filename = row["artifact"]
        if (not isinstance(filename, str) or not filename.endswith(".zip")
                or filename != Path(filename).name or "\\" in filename or filename in seen):
            raise ValueError("Invalid or duplicate converter artifact name")
        seen.add(filename)
        if row.get("kind") in GAMEPLAY_KINDS:
            continue
        original = retarget_zip(output/filename, target)
        row["originalSkinTarget"] = CHARACTERS[original]
        row["skinTarget"] = CHARACTERS[target]
        row["skinTargetOverridden"] = original != target
        for record in row.get("records", []):
            if record.get("kind") == "soloSkin":
                record["character"] = target
        targets.append({"artifact": filename, "original": CHARACTERS[original],
                        "target": CHARACTERS[target], "changed": original != target})
    report["skinTargetOverride"] = CHARACTERS[target]
    temp = report_path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(report, indent=2, ensure_ascii=True)+"\n")
    os.replace(temp, report_path)
    return targets


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path, help="converter output directory")
    p.add_argument("--target", required=True, type=character_id)
    a = p.parse_args()
    print(json.dumps({"skin_targets": retarget_outputs(a.output, a.target)}, indent=2))


if __name__ == "__main__":
    main()
