#!/usr/bin/env bash
# Movie Recommendation API - Lab 3 launcher (macOS / Linux):  bash run_lab3.sh
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
while true; do
  echo
  echo "  1. Start the API (http://127.0.0.1:8000/docs, stop with Ctrl+C)"
  echo "  2. Run the tests"
  echo "  3. Sample requests and outputs"
  echo "  4. Evaluate the recommenders (about 2 minutes)"
  echo "  5. Export openapi.json"
  echo "  6. Exit"
  read -r -p "Choose 1-6: " c
  case "$c" in
    1) .venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000 || true ;;
    2) .venv/bin/python -m pytest -v || true ;;
    3) .venv/bin/python sample_requests.py ;;
    4) .venv/bin/python evaluate.py ;;
    5) .venv/bin/python export_openapi.py ;;
    6) exit 0 ;;
  esac
done
