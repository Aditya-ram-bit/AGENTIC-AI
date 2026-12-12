#!/usr/bin/env bash
# Lab 6 launcher for macOS / Linux (Windows: double-click run_lab6.bat)
cd "$(dirname "$0")" || exit 1
PY=""
for v in python3.12 python3.11 python3.13 python3.10 python3; do
  if command -v "$v" >/dev/null && "$v" -c 'import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)'; then PY="$v"; break; fi
done
[ -z "$PY" ] && { echo "CrewAI needs Python 3.10 to 3.13."; exit 1; }
if [ ! -x .venv/bin/python ]; then
  echo "First run: creating .venv and installing CrewAI (3-5 minutes)..."
  "$PY" -m venv .venv && .venv/bin/python -m pip install --upgrade pip && .venv/bin/python -m pip install -r requirements.txt || exit 1
fi
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env - put your Groq key after GROQ_API_KEY= and run again."; exit 0
fi
while true; do
  echo
  echo " 1) both processes  2) sequential  3) hierarchical  4) report + ZIP"
  echo " 5) offline tests   6) design table 7) Groq models   8) exit"
  read -r -p " Choose 1-8: " c
  case "$c" in
    1) .venv/bin/python lab6_crew.py ;;
    2) .venv/bin/python lab6_crew.py sequential ;;
    3) .venv/bin/python lab6_crew.py hierarchical ;;
    4) .venv/bin/python make_report.py ;;
    5) .venv/bin/python -m pytest -v ;;
    6) .venv/bin/python lab6_crew.py --design ;;
    7) .venv/bin/python lab6_crew.py --list-models ;;
    8) exit 0 ;;
  esac
done
