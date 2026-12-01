#!/bin/zsh
# Fica a tentar gravar pela USB ate conseguir, detetando a porta a cada volta.
#
# Porque existe: com o firmware a correr, o esptool nao consegue entrar em
# modo de gravacao (a app segura a USB-Serial/JTAG). E preciso:
#    manter BOOT premido -> premir e soltar RESET -> soltar BOOT
# Este script apanha essa janela sozinho.
#
# IMPORTANTE: o nome da porta MUDA quando se liga e desliga o cabo
# (ja apareceu como usbmodem1101 e usbmodem101). Nunca fixar o nome.
cd "$(cd "$(dirname "$0")" && pwd)" || exit 1
BIN=/tmp/pbuild/painel-residente.ino.bin
[ -f "$BIN" ] || { echo "binario ausente: $BIN  (corre o compile primeiro)"; exit 1; }

echo "A espera. Faz: BOOT premido -> RESET -> soltar BOOT"
for i in $(seq 1 100); do
  PORT=$(ls /dev/cu.usbmodem* 2>/dev/null | head -1)
  if [ -n "$PORT" ] && .venv/bin/esptool --port "$PORT" --baud 460800 \
       --connect-attempts 2 --before no-reset --after hard-reset \
       write-flash 0x310000 "$BIN" >/tmp/gravar.log 2>&1; then
    echo "GRAVADO na tentativa $i (porta $PORT)"
    grep -E "Wrote|Hash of data" /tmp/gravar.log
    exit 0
  fi
  sleep 3
done
echo "nao consegui em 100 tentativas - ver /tmp/gravar.log"
exit 1
