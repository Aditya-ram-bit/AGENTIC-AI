#!/usr/bin/env bash
# Student Performance Agent - LCA Activity 2 launcher (macOS / Linux)
# Run: ./run_lca2.sh   or directly ./run_lca2.sh 2   (1 tests, 2 scenarios, 3 chat, 4 SK, 5 models)
cd "$(dirname "$0")" || exit 1
PY=$(command -v python3 || command -v python)
[ -z "$PY" ] && { echo "[ERROR] Python 3.11+ is required"; exit 1; }
[ -x .venv/bin/python ] || "$PY" -m venv .venv || { echo "[ERROR] Could not create .venv"; exit 1; }
echo "Installing required packages..."
.venv/bin/python -m pip install --quiet --disable-pip-version-check openai python-dotenv markdown pytest pandas \
  || { echo "[ERROR] Package installation failed."; exit 1; }
.venv/bin/python -m pip install --quiet --disable-pip-version-check semantic-kernel \
  || echo "[WARNING] semantic-kernel could not be installed - options 1-3 still work."

run_choice() {
  case "$1" in
    1) .venv/bin/python -m pytest -v ;;
    2) .venv/bin/python run_tests.py && { [ -f results/agent_test_report.html ] && echo "Report: results/agent_test_report.html"; } ;;
    3) .venv/bin/python student_agent.py ;;
    4) read -r -p "Marks (Enter = sample): " m; .venv/bin/python sk_integration.py "${m:-Python: 85, Statistics: 65, Machine Learning: 90}" ;;
    5) .venv/bin/python student_agent.py --list-models ;;
    *) echo "Unknown option: $1" ;;
  esac
}
if [ -n "$1" ]; then run_choice "$1"; exit $?; fi
while true; do
  printf '\n  1. Offline tests\n  2. Activity 5 tests + report\n  3. Chat with the agent\n  4. Semantic Kernel report\n  5. List models\n  6. Exit\n'
  read -r -p "Choose 1-6: " c
  [ "$c" = "6" ] && break
  run_choice "$c"
done
