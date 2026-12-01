#!/bin/sh
set -eu
ESP32_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
LIB="$ESP32_ROOT/hermes-gadget-sdk/build/host/core/libhg_core.a"
if [ ! -f "$LIB" ]; then
  echo "Compila primeiro: PATH=\"\$PWD/.venv/bin:\$PATH\" .venv/bin/hermes-gadget build-sim --test"
  exit 1
fi
c++ -std=c++17 -I "$ESP32_ROOT/hermes-gadget-sdk/firmware/core/include" \
  "$ESP32_ROOT/project-tools/hud-preview.cpp" "$LIB" -o /tmp/fnk-hud-preview
/tmp/fnk-hud-preview
for state in off on muted search; do
  sips -s format png "/tmp/fnk-hud-$state.ppm" --out "/tmp/fnk-hud-$state.png" >/dev/null
done
echo "Previews: /tmp/fnk-hud-{off,on,muted,search}.png"
