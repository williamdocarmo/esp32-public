#!/bin/zsh
# Atualiza o painel na app1 através do Hermes, preservando as duas imagens.
set -eu
cd "$(cd "$(dirname "$0")" && pwd)" || exit 1
HOST="${1:-painel-residente.local}"
echo "Seleciona Hermes no menu da placa antes de instalar o painel."
.venv/bin/python projetos.py atualizar-painel --host "$HOST"
