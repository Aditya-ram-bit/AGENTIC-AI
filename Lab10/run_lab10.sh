#!/usr/bin/env bash
# Lab 10 launcher for macOS / Linux (Windows: double-click run_lab10.bat)
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv && .venv/bin/python -m pip install --upgrade pip && .venv/bin/python -m pip install -r requirements.txt || exit 1
fi
[ -f .env ] || { cp .env.example .env; echo "Put your Gemini key in Lab10/.env, then run again."; exit 0; }
cmds=(show run check human judge compare report)
while true; do
  echo
  echo " 1) show prompts 2) run 75 3) checks 4) score yourself 5) judge 6) compare 7) report 8) tests 9) exit"
  read -r -p " Choose 1-9: " c
  case "$c" in
    [1-7]) .venv/bin/python lab10_prompts.py "${cmds[$((c-1))]}" ;;
    8) .venv/bin/python -m pytest -v ;;
    9) exit 0 ;;
  esac
done
