#!/usr/bin/env bash
# Lab 4 - Automated EDA with Semantic Kernel (macOS / Linux):  bash run_lab4.sh
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
PY=.venv/bin/python
while true; do
  echo
  echo "  1. Demo (3 datasets + error-handling tests)   2. Own CSV file   3. Functions one by one"
  echo "  4. Manual vs chain   5. Plugins and chains   6. API (Lab 3 + Lab 4)   7. Tests"
  echo "  8. Full EDA with AI summary (Ollama)   9. Exit"
  read -r -p "Choose 1-9: " c
  case "$c" in
    1) $PY main.py demo || true ;;
    2) read -r -p "Path to your CSV file: " f; $PY main.py run "$f" || true ;;
    3) read -r -p "Dataset [students_messy]: " d; $PY main.py steps "${d:-students_messy}" || true ;;
    4) $PY main.py compare students_messy || true ;;
    5) $PY main.py functions; $PY main.py chains ;;
    6) $PY main.py api || true ;;
    7) $PY -m pytest -v || true ;;
    8) read -r -p "Dataset [penguins]: " d; $PY main.py run "${d:-penguins}" --ai || true ;;
    9) exit 0 ;;
  esac
done
