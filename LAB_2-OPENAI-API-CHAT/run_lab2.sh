#!/usr/bin/env bash
# ======================================================================
#  StudyBuddy - Lab 2 launcher (macOS / Linux)
#  Run:  ./run_lab2.sh        (first time: chmod +x run_lab2.sh)
#  Or directly:  ./run_lab2.sh 1   (1 = unit tests, 2 = live tests, 3 = chat, 4 = models)
# ======================================================================
cd "$(dirname "$0")" || exit 1

echo "=================================================="
echo "  StudyBuddy - Lab 2: OpenAI Chat Completions API"
echo "=================================================="

PY=$(command -v python3 || command -v python)
[ -z "$PY" ] && { echo "[ERROR] Python 3.10+ is required: https://www.python.org/downloads/"; exit 1; }

if [ ! -x .venv/bin/python ]; then
  echo "Creating virtual environment .venv ..."
  "$PY" -m venv .venv || { echo "[ERROR] Could not create .venv"; exit 1; }
fi
echo "Installing required packages..."
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt \
  || { echo "[ERROR] Package installation failed. Check your internet connection."; exit 1; }

open_report() {
  local f=results/lab2_test_report.html
  [ -f "$f" ] || return
  (command -v open >/dev/null && open "$f") \
    || (command -v xdg-open >/dev/null && xdg-open "$f" >/dev/null 2>&1) \
    || echo "Report: $f"
}

run_choice() {
  case "$1" in
    1) .venv/bin/python -m pytest -v ;;
    2) .venv/bin/python run_live_tests.py && open_report ;;
    3) .venv/bin/python studybuddy_chat.py ;;
    4) .venv/bin/python studybuddy_chat.py --list-models ;;
    *) echo "Unknown option: $1" ;;
  esac
}

if [ -n "$1" ]; then run_choice "$1"; exit $?; fi

while true; do
  echo
  echo "  1. Run unit tests            - no API key needed"
  echo "  2. Run live tests + report   - needs an API key - free Gemini key is fine"
  echo "  3. Chat with StudyBuddy"
  echo "  4. List the models your API key can use"
  echo "  5. Exit"
  read -r -p "Choose 1, 2, 3, 4 or 5: " c
  [ "$c" = "5" ] && break
  run_choice "$c"
done
