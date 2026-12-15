#!/usr/bin/env bash
# SmartEye setup for Linux (Ubuntu/Debian tested). Run:  ./setup_linux.sh
# Checks everything and installs what is missing. Safe to run again at any time.
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3 is not installed."
    if command -v apt >/dev/null 2>&1; then
        read -r -p "Install it now with apt (needs your password)? [Y/n] " a
        if [[ -z "$a" || "$a" =~ ^[Yy] ]]; then
            sudo apt update && sudo apt install -y python3 python3-venv python3-pip
        fi
    fi
    command -v python3 >/dev/null 2>&1 || { echo "Install Python 3.9+ and run this again."; exit 1; }
fi

python3 setup_env.py "$@"
status=$?
echo
read -r -p "Press Enter to close..." _
exit $status
