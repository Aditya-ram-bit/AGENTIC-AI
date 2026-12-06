# Lab 4 – Outputs (intermediate and final workflow results)

Every chain run writes one folder. Each step saves its output with its step number, so you can follow
the data from one function to the next:

| File | Written after step | Contents |
|------|--------------------|----------|
| `01_raw_data_preview.csv` | 1 `DataLoader.load_dataset` | first 20 rows of the raw data |
| `02_profile.json` | 2 `DataProfiler.profile_dataset` | column types, missing values, problems, quality score |
| `03_cleaned.csv` + `03_cleaned.json` | 3 `DataCleaner.clean_dataset` | the cleaned dataset + cleaning log, outliers, column types |
| `04_statistics.json` | 4 `StatisticsAnalyzer.compute_statistics` | summaries, correlations, ANOVA group comparisons |
| `05_insights.json` | 5 `InsightGenerator.generate_insights` | headline, insights, recommendations |
| `06_report.json`, **`report.html`**, `report.md`, `charts/` | 6 `ReportBuilder.build_report` | **the final report** (open `report.html` in a browser) |
| `chain_trace.md`, `trace.json` | the service wrapper | every step: inputs, output, status, time |

## Folders

| Folder | Created by | What it shows |
|--------|-----------|---------------|
| [`penguins/full_eda/`](penguins/full_eda/report.html) | `python main.py demo` | full chain on real data (Palmer Penguins) |
| [`students_messy/full_eda/`](students_messy/full_eda/report.html) | `python main.py demo` | full chain on messy data: the cleaning step at work |
| [`lab3_movies/full_eda/`](lab3_movies/full_eda/report.html) | `python main.py demo` | **connection to Lab 3**: EDA of the MovieLens catalogue |
| `students_messy/clean_data/`, `penguins/quick_stats/` | `python main.py demo` | shorter chains that reuse the same functions |
| [`error_handling/`](error_handling/) | `python main.py demo` | missing, incorrect and unexpected inputs (failed runs keep their trace) |
| [`demo_summary.md`](demo_summary.md) | `python main.py demo` | one table with every demo run |
| [`step_by_step/students_messy/`](step_by_step/students_messy/report.html) | `python main.py steps students_messy` | functions executed one by one |
| [`comparison/`](comparison/) | `python main.py compare ...` | manual execution vs function chain ([students_messy](comparison/comparison_students_messy.md), [penguins](comparison/comparison_penguins.md)) |
| [`console/`](console/) | the commands above | what each command printed (intermediate results on screen) |
| [`test_results.txt`](test_results.txt) | `python -m pytest -v` | 64 tests |

Runs started from the API (`outputs/api_runs/`) or on your own files (`outputs/my_runs/`) are not uploaded to GitHub.
