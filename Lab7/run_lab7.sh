#!/usr/bin/env bash
# Lab 7 launcher for macOS / Linux (Windows: double-click run_lab7.bat)
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv && .venv/bin/python -m pip install --upgrade pip && .venv/bin/python -m pip install -r requirements.txt || exit 1
fi
while true; do
  echo
  echo " 1) scenarios a b c  2) all a-f  3) one scenario  4) compact a b c  5) tree images  6) tests  7) exit"
  read -r -p " Choose 1-7: " c
  case "$c" in
    1) .venv/bin/python lab7_behavior_tree.py ;;
    2) .venv/bin/python lab7_behavior_tree.py all ;;
    3) read -r -p " Scenario letter (a-f): " s; .venv/bin/python lab7_behavior_tree.py "$s" ;;
    4) .venv/bin/python lab7_behavior_tree.py --no-tree ;;
    5) .venv/bin/python lab7_behavior_tree.py --image ;;
    6) .venv/bin/python -m pytest -v ;;
    7) exit 0 ;;
  esac
done
