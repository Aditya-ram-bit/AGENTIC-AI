#!/usr/bin/env bash
# ======================================================================
#  StudyBuddy - Lab 1 automated GPT test runner (macOS / Linux)
#  Run:  ./run_lab1_tests.sh            (first time: chmod +x run_lab1_tests.sh)
#  Extra options are passed through:  ./run_lab1_tests.sh --no-judge
# ======================================================================
cd "$(dirname "$0")" || exit 1

echo "=================================================="
echo "  StudyBuddy - Lab 1 automated GPT test runner"
echo "=================================================="

# 1. Find Python
PY=$(command -v python3 || command -v python)
if [ -z "$PY" ]; then
  echo "[ERROR] Python 3.10+ is required: https://www.python.org/downloads/"
  exit 1
fi

# 2. Private virtual environment (first run only)
if [ ! -x .venv/bin/python ]; then
  echo "Creating virtual environment .venv ..."
  "$PY" -m venv .venv || { echo "[ERROR] Could not create .venv"; exit 1; }
fi

# 3. Install packages
echo "Installing required packages..."
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt \
  || { echo "[ERROR] Package installation failed. Check your internet connection."; exit 1; }

# 4. Run the test prompts
echo
.venv/bin/python run_gpt_tests.py "$@"
RC=$?

# 5. Open the report (exit code 1 = the run did not start)
if [ "$RC" -ne 1 ] && [ -f results/latest_report.html ]; then
  (command -v open >/dev/null && open results/latest_report.html) \
    || (command -v xdg-open >/dev/null && xdg-open results/latest_report.html >/dev/null 2>&1) \
    || echo "Report: results/latest_report.html"
fi
exit "$RC"
