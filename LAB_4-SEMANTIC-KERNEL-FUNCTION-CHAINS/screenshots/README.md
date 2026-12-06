# Lab 4 – Screenshots

Application execution and testing screenshots (development run of this code; API server on port 8766).

| File | Shows |
|------|-------|
| `01_plugins_and_functions.png` | `python main.py functions`: plugins, functions and parameters read from the kernel |
| `02_function_chains.png` | `python main.py chains`: the 4 chains, each step's inputs and output |
| `03_chain_penguins.png` | full chain on the penguins data: intermediate result of every step + final insights |
| `04_chain_students_messy_cleaning.png` | full chain on the messy student data: the cleaning step at work |
| `05_chain_lab3_movies.png` | full chain on the **Lab 3** movie catalogue |
| `06_error_handling.png` | missing, incorrect and unexpected inputs: each stops at the right step with a clear message |
| `07_functions_one_by_one_part1.png`, `08_..._part2.png` | `python main.py steps`: each function executed individually, outputs passed by hand; SK filter log |
| `09_manual_vs_chain.png` | `python main.py compare`: identical results, differences in effort and features |
| `10_tests_64_passed.png` | `python -m pytest -v`: 64 tests passed |
| `11_report_penguins.png`, `12_report_students_messy.png`, `13_report_lab3_movies.png` | the final HTML reports |
| `14_report_charts.png` | charts in the report (missing values, distributions, correlations, categories, group box plot) |
| `15_swagger_lab3_plus_lab4.png` | Swagger UI of the combined API: Lab 3 sections + "Automated EDA (Lab 4)" |
| `16_swagger_eda_run_lab3_movies.png` | `POST /eda/run` with `lab3_movies`: the chain through the API (200) |
| `17_swagger_upload_own_csv.png` | `POST /eda/upload` with a CSV file (200) |
| `18_swagger_upload_bad_file_400.png` | uploading a `.txt` file: 400 with a clear message |
| `19_api_report_in_browser.png` | `GET /eda/runs/{run_id}/report`: the report served by the API |

✏️ Add screenshots from your own laptop (e.g. `20_my_laptop_demo.png`).
