#!/usr/bin/env bash
# Lab 5 - Deepfake Investigation Squad (macOS / Linux):  bash run_lab5.sh
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
[ -f .env ] || { cp .env.example .env; echo "Put your free Groq key in .env (https://console.groq.com/keys), then run again."; exit 0; }
PY=.venv/bin/python
while true; do
  echo; echo "  1. Investigate a case  2. Your own image  3. All test scenarios  4. One scenario"
  echo "  5. Offline tests  6. Forensic tool results  7. Models of your key  8. Exit"
  read -r -p "Choose 1-8: " c
  case "$c" in
    1) $PY investigate.py || true ;;
    2) read -r -p "Image path: " i; read -r -p "Claim: " cl; $PY investigate.py --image "$i" --claim "$cl" || true ;;
    3) $PY run_tests.py || true ;;
    4) read -r -p "Test id (T1..T6): " t; $PY run_tests.py "$t" || true ;;
    5) $PY -m pytest -v || true ;;
    6) $PY investigate.py --evidence ;;
    7) $PY investigate.py --list-models || true ;;
    8) exit 0 ;;
  esac
done
