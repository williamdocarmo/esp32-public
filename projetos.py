#!/usr/bin/env python3
"""Switch the FNK0104S between its preserved panel and Hermes over Wi-Fi."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent
BACKUP = ROOT / "backups/20261106-131014-painel"
FIRMWARE = ROOT / "firmwares/hermes-fnk0104s.bin"


def ota(image, host):
    secrets = (ROOT / "painel-residente/secrets.h").read_text()
    password = re.search(r'^#define\s+OTA_PASSWORD\s+"([^"]+)"', secrets, re.M).group(1)
    script = next((Path.home() / "Library/Arduino15/packages/esp32").rglob("espota.py"))
    result = subprocess.run([sys.executable, str(script), "-i", host, "-p", "3232",
                             "--auth=" + password, "-f", str(image), "-r"], capture_output=True, text=True)
    lines = (result.stdout + result.stderr).replace(password, "[REDACTED]").replace("\r", "\n").splitlines()
    progress = [line for line in lines if line.startswith("Uploading:")]
    if progress:
        print(progress[-1])
    print("\n".join(line for line in lines if not line.startswith("Uploading:"))[-2000:])
    if result.returncode:
        raise SystemExit(result.returncode)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project", choices=["painel", "hermes", "menu", "tailscale", "som", "controles", "apagar", "acordar", "atualizar-hermes", "atualizar-painel", "status", "diag", "say", "ponte", "ligar", "desligar", "interromper", "mutar", "ativar-mic", "cortar"])
    p.add_argument("text", nargs="?")
    p.add_argument("--host", default="192.168.4.103")
    args = p.parse_args()
    if args.project == "ponte":
        raise SystemExit(subprocess.call(["ssh", "-N", "-o", "ExitOnForwardFailure=yes",
            "-o", "ServerAliveInterval=30", "-L", "192.168.4.38:8765:100.100.100.1:8765", "usuario@100.100.100.1"]))
    manifest = json.loads((BACKUP / "manifest.json").read_text())
    original = BACKUP / "painel-original-app.bin"
    if not manifest.get("verified") or hashlib.sha256(original.read_bytes()).hexdigest() != manifest["files"][original.name]["sha256"]:
        raise SystemExit("Original panel backup is not verified")
    if args.project == "atualizar-hermes":
        meta = json.loads(FIRMWARE.with_suffix(".json").read_text())
        if hashlib.sha256(FIRMWARE.read_bytes()).hexdigest() != meta["sha256"]:
            raise SystemExit("Hermes image hash mismatch")
        ota(FIRMWARE, args.host)
        return
    key = (BACKUP / "api-key").read_text().strip()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def request(path, data=None):
        req = urllib.request.Request(f"http://{args.host}:8088{path}", data=data,
                                     headers={"X-Backup-Key": key})
        with opener.open(req, timeout=120) as response:
            return response.read().decode()
    if args.project == "tailscale":
        secret_file = ROOT / ".secrets/tailscale-auth-key"
        if not secret_file.exists():
            raise SystemExit("Falta .secrets/tailscale-auth-key (auth key de uso unico).")
        secret_file.chmod(0o600)
        auth_key = secret_file.read_text().strip()
        if not re.fullmatch(r"tskey-auth-[A-Za-z0-9_-]+", auth_key):
            raise SystemExit("Formato da auth key invalido; valor omitido.")
        status = request("/console", b"status")
        if '"boot_menu":true' in status:
            raise SystemExit("Escolha Hermes antes de provisionar a Tailscale.")
        for command in ("set ts_key " + auth_key, "set server ws://100.100.100.1:8765/gadget", "set tailnet on"):
            reply = request("/console", command.encode())
            if not reply.startswith("@ok"):
                raise SystemExit("Falha ao configurar Tailscale; detalhes privados omitidos.")
        print("Tailscale configurada; verificar diag antes de remover a ponte SSH.")
        return
    if args.project == "atualizar-painel":
        image = ROOT / "firmwares/painel-dualboot.bin"
        meta = json.loads(image.with_suffix(".json").read_text())
        if hashlib.sha256(image.read_bytes()).hexdigest() != meta["sha256"]:
            raise SystemExit("Panel image hash mismatch")
        print(request("/install-panel", image.read_bytes()))
        return
    if args.project in {"hermes", "menu", "status", "som", "controles", "apagar", "acordar"}:
        try:
            info = json.loads(request("/info"))
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
        else:
            if info.get("project") != "Painel":
                raise SystemExit("Unknown device project")
            if args.project == "status": print(json.dumps(info)); return
            if args.project == "som": print(request("/sound-test", b"")); return
            if args.project == "controles": print(request("/controls", b"")); return
            if args.project in {"apagar", "acordar"}:
                print(request("/screen?state=" + ("off" if args.project == "apagar" else "on"), b"")); return
            print(request("/hermes" if args.project == "hermes" else "/boot-choice?project=menu", b""))
            return
    command = {"ligar":"call on", "desligar":"call off", "interromper":"call interrupt",
               "mutar":"mic-mute on", "ativar-mic":"mic-mute off", "cortar":"cut",
               "hermes":"project hermes", "menu":"project menu", "som":"sound-test", "controles":"settings", "apagar":"screen off", "acordar":"screen on"}.get(args.project,args.project)
    data = b"" if args.project == "painel" else ("say " + args.text if args.project == "say" and args.text else command).encode()
    if args.project == "say" and not args.text:
        p.error("say requires message text")
    path = "/panel" if args.project == "painel" else "/console"
    req = urllib.request.Request(f"http://{args.host}:8088{path}", data=data,
                headers={"X-Backup-Key": (BACKUP / "api-key").read_text().strip()})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=20) as response:
        print(response.read().decode())


if __name__ == "__main__":
    main()
