#!/usr/bin/env bash
# Shared by start-mac.command and start-linux.sh.
cd "$(dirname "$0")/.." || exit 1

stop() {
  echo
  echo "$1"
  exit 1
}

system="$(uname -s)"
newest=99
# On older Intel Macs, PyTorch only supports Python up to 3.12.
if [ "$system" = "Darwin" ] && [ "$(uname -m)" = "x86_64" ]; then newest=12; fi

works() {
  "$1" -c "import sys; sys.exit(not (3, 9) <= sys.version_info[:2] <= (3, $newest))" >/dev/null 2>&1
}

python=".venv/bin/python"
if ! works "$python"; then
  python=""
  for name in python3 python3.13 python3.12 python3.11 python3.10 python3.9; do
    if works "$name"; then python="$name"; break; fi
  done
  if [ -z "$python" ]; then
    if [ "$newest" = 12 ]; then
      stop "You need Python 3.12. Get it from https://www.python.org/downloads/macos/ then run this again."
    elif [ "$system" = "Darwin" ]; then
      stop "You need Python. Get it from https://www.python.org/downloads/ then run this again."
    fi
    stop "You need Python 3.9 or newer. On Ubuntu: sudo apt install python3 python3-venv"
  fi
  echo "Setting up a private folder for the demo (.venv)..."
  "$python" -m venv --clear .venv || stop "Setup failed. On Ubuntu, run this first: sudo apt install python3-venv"
  python=".venv/bin/python"
fi

if ! "$python" -c "import torch, certifi, learning_viewer" >/dev/null 2>&1; then
  echo "Installing what the demo needs. This happens once and can take a few minutes..."
  "$python" -m pip install --quiet --upgrade pip &&
    "$python" -m pip install -e ".[demo]" ||
    stop "Installing failed. Check your internet connection and free disk space, then run this again."
fi

exec "$python" examples/handwritten_numbers.py "$@"
