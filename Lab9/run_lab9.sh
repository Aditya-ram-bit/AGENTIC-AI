#!/usr/bin/env bash
# Lab 9 launcher for macOS / Linux (Windows: double-click run_lab9.bat)
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv && .venv/bin/python -m pip install --upgrade pip && .venv/bin/python -m pip install -r requirements.txt || exit 1
fi
[ -f .env ] || { cp .env.example .env; echo "Put your Gemini key in Lab9/.env, then run again."; exit 0; }
[ -f docs/nep_2020_booklet.pdf ] || .venv/bin/python get_docs.py
while true; do
  echo
  echo " 1) build  2) ask  3) chat  4) evaluate  5) experiments  6) offline tests  7) exit"
  read -r -p " Choose 1-7: " c
  case "$c" in
    1) .venv/bin/python lab9_rag.py build ;;
    2) read -r -p " Question: " q; .venv/bin/python lab9_rag.py ask "$q" ;;
    3) .venv/bin/python lab9_rag.py chat ;;
    4) .venv/bin/python lab9_rag.py evaluate ;;
    5) .venv/bin/python lab9_rag.py experiments ;;
    6) .venv/bin/python -m pytest -v ;;
    7) exit 0 ;;
  esac
done
