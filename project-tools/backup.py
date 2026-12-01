#!/usr/bin/env python3
"""Read the recovery API twice, verify immutable regions and retain provenance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import urllib.request


def main():
    p = argparse.ArgumentParser()
    p.add_argument("host")
    p.add_argument("directory", type=Path)
    p.add_argument("--restore-original", action="store_true")
    args = p.parse_args()
    key = (args.directory / "api-key").read_text().strip()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(path, data=None):
        req = urllib.request.Request(f"http://{args.host}:8088{path}", data=data,
                                     headers={"X-Backup-Key": key})
        with opener.open(req, timeout=45) as response:
            return response.read()

    info = json.loads(request("/info"))
    if args.restore_original:
        saved = json.loads((args.directory / "manifest.json").read_text())
        if not saved.get("verified") or info != saved["device"]:
            raise SystemExit("Backup not verified or device changed; refusing restart")
        sha = info["previous_image_sha256"]
        print(request(f"/restore-original?sha256={sha}", b"").decode())
        return
    if info["flash_size"] != 0x1000000 or info["previous_size"] != 0x300000:
        raise SystemExit("Unexpected partition layout; inspect before continuing")
    if {info["previous_offset"], info["running_offset"]} != {0x10000, 0x310000}:
        raise SystemExit("Unexpected OTA slots; inspect device")
    manifest = {"device": info, "verified": False,
                "scope": "Post-recovery-OTA flash; previous application preserved. OTA metadata and recovery slot changed.",
                "files": {}}
    for turn in (1, 2):
        target = args.directory / f"flash-pass{turn}.bin"
        if target.exists():
            raise SystemExit(f"Refusing to overwrite {target}")
        with target.open("xb") as f:
            os.chmod(target, 0o600)
            for offset in range(0, info["flash_size"], 65536):
                block = request(f"/flash?offset={offset}&size=65536")
                if len(block) != 65536:
                    raise SystemExit(f"Short read at {offset:#x}")
                f.write(block)
                if offset % 0x100000 == 0:
                    print(f"pass {turn}: {offset // 0x100000}/16 MiB", flush=True)
    a = (args.directory / "flash-pass1.bin").read_bytes()
    b = (args.directory / "flash-pass2.bin").read_bytes()
    # NVS can change during normal runtime; require identical bytes there too.
    if a != b:
        raise SystemExit("Flash changed between reads; neither image marked verified")
    regions = {"bootloader.bin": (0, 0x8000), "partitions.bin": (0x8000, 0x1000),
               "nvs.bin": (0x9000, 0x5000), "otadata-after-backup.bin": (0xe000, 0x2000),
               "painel-original-app.bin": (info["previous_offset"], info["previous_size"])}
    for name, (offset, size) in regions.items():
        target = args.directory / name
        with target.open("xb") as f:
            os.chmod(target, 0o600)
            f.write(a[offset:offset + size])
    for target in sorted(args.directory.iterdir()):
        if target.is_file() and target.name not in ("api-key", "manifest.json"):
            manifest["files"][target.name] = {
                "bytes": target.stat().st_size,
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
    manifest["verified"] = True
    (args.directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Verified: two identical flash reads; previous application and NVS saved.")


if __name__ == "__main__":
    main()
