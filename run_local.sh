#!/usr/bin/env bash
# Local run — no keys, no credits. Writes ./output/notebook/
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi
.venv/bin/python main.py --mode local --inbox samples/inbox --out output
echo "---"
ls -R output/notebook
