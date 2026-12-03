# Lab 2 Screenshots

Save the screenshots here with these exact names so the links in the Lab 2 README work.
**Make sure no screenshot shows your full API key** (the masked form `sk-pr...9f3a` is fine).

| File name | What it must show |
|-----------|-------------------|
| `01_api_key_loaded.png` | Colab Secrets panel with `GEMINI_API_KEY` (value hidden) + Step 7 output "API key loaded securely …, Provider: gemini" |
| `02_single_turn.png` | Step 8 outputs, including the "What is my name?" test |
| `03_multi_turn_memory.png` | Step 9 outputs, especially Turn 4 recalling name/subject/day |
| `04_exception_tests.png` | Step 10 outputs (all 5 error tests) |
| `05_batch_results_table.png` | Step 11 results table |
| `06_interactive_chat.png` | Step 13 live chat with 2–3 questions |
| `07_unit_tests_passed.png` | Option 1 of `run_lab2.bat` (or `python -m pytest -v`) showing all tests passed |
| `08_live_report.png` | Live test report, run 2: 10/10 checks, exception table |
| `08_live_report_run1.png` | Live test report, run 1: 9/10, before the E3 fix |
| `09_live_tests_terminal.png` | The terminal during option 2: model check, then A–D sections with PASS/FAIL |
| `05b_batch_replies.png` | Colab Step 11: replies of the batch queries |
| `10_colab_interactive_chat.png` | Colab Step 13: interactive chat that remembers name, exam and earlier topics |

To run the unit tests in Colab: upload `studybuddy_chat.py` and the `tests` folder, then run
`!python -m pytest -v`.
