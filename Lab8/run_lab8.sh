#!/usr/bin/env bash
# Lab 8 launcher for macOS / Linux (Windows: double-click run_lab8.bat)
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv && .venv/bin/python -m pip install --upgrade pip && .venv/bin/python -m pip install -r requirements.txt || exit 1
fi
[ -f .env ] || { cp .env.example .env; echo "Put your Gemini key in Lab8/.env, then run again."; exit 0; }
while true; do
  echo
  echo " 1) chat  2) tests with barriers  3) unsafe without barriers  4) both + comparison  5) barrier demo  6) offline tests  7) exit"
  read -r -p " Choose 1-7: " c
  case "$c" in
    1) .venv/bin/python lab8_assistant.py ;;
    2) .venv/bin/python lab8_assistant.py --test ;;
    3) .venv/bin/python lab8_assistant.py --no-barriers ;;
    4) .venv/bin/python lab8_assistant.py --compare ;;
    5) .venv/bin/python barriers.py ;;
    6) .venv/bin/python -m pytest -v ;;
    7) exit 0 ;;
  esac
done
