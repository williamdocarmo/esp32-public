#!/bin/sh
# Installed on the agent server; ignore inherited Python module search paths.
exec /root/.hermes/profiles/agent/tools/gadget-tts/bin/python -I -m edge_tts "$@"
