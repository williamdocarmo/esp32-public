#!/usr/bin/env python3
"""Stage a panel copy with an authenticated, read-only flash recovery API."""
from pathlib import Path
import argparse
import secrets
import shutil

p = argparse.ArgumentParser()
p.add_argument("directory", type=Path)
args = p.parse_args()
root = Path(__file__).resolve().parent.parent
stage = args.directory / "recovery-source" / "painel-residente"
if stage.exists():
    raise SystemExit("Recovery source already exists")
shutil.copytree(root / "painel-residente", stage, ignore=shutil.ignore_patterns(".git"))
key = secrets.token_hex(32)
keyfile = args.directory / "api-key"
with keyfile.open("x") as f:
    keyfile.chmod(0o600)
    f.write(key + "\n")
(stage / "backup_key.h").write_text('#pragma once\n#define BACKUP_KEY "' + key + '"\n')
shutil.copy(root / "project-tools" / "backup_api.h", stage / "backup_api.h")
ino = stage / "painel-residente.ino"
source = ino.read_text()
assert source.count("void setup() {") == source.count("void loop() {") == 1
source = source.replace("void setup() {", '#include "backup_api.h"\n\nvoid setup() {', 1)
source = source.replace("  bool up = netBegin();", "  bool up = netBegin();\n  backupBegin();", 1)
source = source.replace("void loop() {", "void loop() {\n  backupTick();", 1)
ino.write_text(source)
print(stage)
