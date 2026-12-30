#!/usr/bin/env python3
from pathlib import Path
import ast,subprocess,sys
root=Path(__file__).resolve().parent
for directory in ("hud","launcher","leaderboard"):
    for file in (root/directory).glob("*.py"):
        ast.parse(file.read_text(),filename=str(file))
for command,cwd in [
    ([sys.executable,"-B","-m","unittest","-v","test_apply_features","test_deploy_backend"],root),
    ([sys.executable,"-B","test_client_patch.py","-v"],root/"leaderboard"),
]:
    subprocess.run(command,cwd=cwd,check=True)
print("IOS_FEATURE_SOURCE_TESTS_OK")
