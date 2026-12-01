#!/bin/zsh
# Compila e grava o painel, detetando a porta automaticamente.
#
# O nome da porta MUDA quando se desliga e volta a ligar o cabo
# (ja apareceu como usbmodem1101 e usbmodem101). Nunca fixar o nome.
set -e
cd "$(cd "$(dirname "$0")" && pwd)" || exit 1

PORT=$(ls /dev/cu.usbmodem* 2>/dev/null | head -1)
if [ -z "$PORT" ]; then echo "placa nao encontrada - cabo ligado?"; exit 1; fi
echo "porta: $PORT"

FQBN="esp32:esp32:esp32s3:PSRAM=opi,FlashSize=16M,PartitionScheme=app3M_fat9M_16MB,CDCOnBoot=cdc,USBMode=hwcdc"
arduino-cli compile --fqbn "$FQBN" --output-dir /tmp/pbuild painel-residente
.venv/bin/esptool --port "$PORT" --connect-attempts 8 \
  --before default-reset --after hard-reset \
  write-flash 0x310000 /tmp/pbuild/painel-residente.ino.bin

echo
echo "gravado. a ler a serie 10s:"
.venv/bin/python - "$PORT" <<'EOF'
import serial,sys,time
s=serial.Serial(sys.argv[1],115200,timeout=0.3)
end=time.time()+10
while time.time()<end:
    d=s.read(4096)
    if d: sys.stdout.write(d.decode('utf-8','replace')); sys.stdout.flush()
s.close()
EOF
