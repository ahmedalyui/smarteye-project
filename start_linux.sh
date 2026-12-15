#!/usr/bin/env bash
# SmartEye menu for Linux. Run:  ./start_linux.sh
cd "$(dirname "$0")" || exit 1
PY="laptop/.venv/bin/python"
if [ ! -x "$PY" ]; then
    echo "SmartEye is not installed yet - starting the setup first."
    ./setup_linux.sh || exit 1
fi
"$PY" launcher.py
