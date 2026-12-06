# Lab 4: Semantic Kernel Service Wrapper with Function Chains: Automated EDA

| | |
|---|---|
| **Student name** | **Aditya Ram** |
| **Registration number** | **24215202** |
| **Class / course** | 6BDA · BDA403-6N Agentic AI · B.Sc. Data Science, CHRIST (Deemed to be University), Delhi NCR |
| **Lab** | Lab 4: Building a Semantic Kernel Service Wrapper with Function Chains |
| **Application chosen** | **Automated exploratory data analysis (EDA)** |
| **Tools** | Python, Microsoft Semantic Kernel 1.47, pandas, SciPy, matplotlib, FastAPI (extension), pytest |
| **Cost** | Free: native Python functions, no API key. The optional AI step uses a free **local** model (Ollama). |
| **Connected to Lab 3?** | **Yes**: the EDA service is added to the Lab 3 FastAPI app, and the Lab 3 movie data is one of the datasets. See [section 9](#9-connection-to-lab-3-optional-extension). |

---

## 1. Problem statement

Every data science project starts with the same manual work: load the file, find out what each column really
contains, look for missing values, duplicates and wrong entries, clean them, calculate statistics, look for
relationships and write down what was found. Done by hand in a notebook, this is slow, easy to get wrong and
different every time.

This project automates it. Six reusable Python functions are registered as **Semantic Kernel plugins**, and a
**service wrapper** connects them into **function chains**: the output of each function becomes the input of
the next. One call turns any CSV file into a cleaned dataset, statistics, plain-language insights and an HTML
report with charts, and every intermediate result is saved.

## 2. Objectives

1. Initialise a Semantic Kernel instance in Python and register native functions as plugins with `@kernel_function`.
2. Build a service wrapper that registers the plugins and manages the execution of single functions and chains.
3. Implement function chains (the main chain has **6 sequential functions**) where each output feeds the next step.
4. Validate inputs and handle errors at every step, without crashing.
5. Display intermediate and final results, and save them to `outputs/`.
6. Test the workflow with different datasets and with missing, incorrect and unexpected inputs.
7. Compare manual execution with automated function-chain execution.

## 3. Datasets

Details and licences: [`data/README.md`](data/README.md). Any CSV, TSV or JSON table can also be used.

| Name | Rows × columns | Description |
|------|----------------|-------------|
| `penguins` | 344 × 7 | **Real public data** (Palmer Penguins, CC0): species, island, bill length/depth, flipper length, body mass, sex. 19 real missing values. |
| `students_messy` | 154 × 10 | **Synthetic** student records ([generator](data/make_students_messy.py), seed 42) with **deliberate problems**: 4 duplicates, missing values, `"absent"` in a marks column, impossible values (120, −5, 112 %), inconsistent labels (`CS`, `cs`, `Cs`), a constant column, an outlier. |
| `lab3_movies` | 9,742 × 7 | **From Lab 3**: one row per MovieLens movie (year, main genre, number of genres, number of ratings, average rating), built from the Lab 3 files. |
| [`data/test_inputs/`](data/test_inputs/) | 9 small files | Missing, incorrect and unexpected inputs: empty file, header only, one row, ragged rows, `.txt`, text only, all-missing column, numbers stored as text, semicolons. |

## 4. The functions (Semantic Kernel plugins)

Each class in [`plugins/`](plugins/) is one plugin; each method with `@kernel_function` is a reusable function.
All of them are **native Python** functions. Each validates its inputs and raises `EDAInputError` with a clear message.

| # | Plugin.function | Input | Output | What it does |
|---|-----------------|-------|--------|--------------|
| 1 | [`DataLoader.load_dataset`](plugins/data_loader.py) | `source`: built-in name or file path | `DataFrame` | Reads CSV/TSV/JSON, **detects the delimiter** (`,` `;` tab `|`) and the encoding, and rejects missing, empty, header-only, 1-row, ragged and unsupported files. |
| – | `DataLoader.list_datasets` | – | JSON | Lists the built-in datasets. |
| 2 | [`DataProfiler.profile_dataset`](plugins/data_profiler.py) | `data` (DataFrame) | `profile` (dict) | Infers the **real type** of every column (numeric, *numbers stored as text*, categorical, boolean, identifier, text, datetime, constant, empty), counts missing values and duplicates, finds **inconsistent labels**, and gives a **0–100 quality score**. |
| 3 | [`DataCleaner.clean_dataset`](plugins/data_cleaner.py) | `data`, `profile`, options | `cleaned` (dict with the cleaned DataFrame + log) | In this order: removes duplicates, drops empty/constant columns, converts numbers stored as text, unifies labels, blanks out values outside **validity rules** (e.g. marks 0–100), drops mostly-empty columns, detects **outliers (IQR rule)**, then fills missing values. Every action is logged. Options: `missing_strategy` (auto/median/mean/mode/drop), `outlier_action` (flag/cap/remove). |
| 4 | [`StatisticsAnalyzer.compute_statistics`](plugins/statistics_analyzer.py) | `cleaned.data`, `cleaned.column_types` | `statistics` | Numeric summaries with **skewness**, category frequencies, **Pearson correlations**, and **one-way ANOVA** group comparisons with effect size (eta²). |
| 5 | [`InsightGenerator.generate_insights`](plugins/insight_generator.py) | `profile`, `cleaned`, `statistics` | `insights` | Turns the numbers into plain-language findings ranked by importance, plus recommendations (e.g. log transform, multicollinearity, class imbalance). |
| 6 | [`ReportBuilder.build_report`](plugins/report_builder.py) | everything above + `output_dir` | `report` | Draws 5 charts (missing values, distributions, correlation heatmap, categories, group box plot) and writes `report.md` and a **self-contained `report.html`**. |
| (7) | [`AIAnalyst.write_summary`](plugins/ai_narrative.py) | `insights.text` | `ai_summary` | **Optional semantic function** (prompt + LLM): a local Ollama model writes a short summary. Skipped automatically if it is switched off or unavailable. |

## 5. Function chain architecture

```mermaid
flowchart LR
    S(["source<br/>(file or dataset name)"]) --> F1["1 DataLoader<br/>load_dataset"]
    F1 -- "raw_data<br/>(DataFrame)" --> F2["2 DataProfiler<br/>profile_dataset"]
    F2 -- "profile" --> F3["3 DataCleaner<br/>clean_dataset"]
    F1 -- "raw_data" --> F3
    F3 -- "cleaned.data<br/>cleaned.column_types" --> F4["4 StatisticsAnalyzer<br/>compute_statistics"]
    F4 -- "statistics" --> F5["5 InsightGenerator<br/>generate_insights"]
    F2 -- "profile" --> F5
    F3 -- "cleaned" --> F5
    F5 -- "insights" --> AI["(optional) AIAnalyst<br/>write_summary<br/>local LLM"]
    F5 -- "insights" --> F6["6 ReportBuilder<br/>build_report"]
    AI -. "ai_summary" .-> F6
    F6 --> R(["report.html<br/>report.md + charts"])
```

The chains are written as **data** in [`chains.py`](chains.py): each step names the function, where each input comes
from, and the name its output gets. For example the statistics step is
`Step("StatisticsAnalyzer", "compute_statistics", {"data": "cleaned.data", "column_types": "cleaned.column_types"}, "statistics")`.
The same functions are reused in four chains:

| Chain | Steps | Use |
|-------|-------|-----|
| `full_eda` | load → profile → clean → statistics → insights → report (**6**) | the complete automated EDA |
| `clean_data` | load → profile → clean (**3**) | preprocessing only; saves the cleaned CSV |
| `quick_stats` | load → profile → clean → statistics → insights (**5**) | results without charts (fast) |
| `full_eda_ai` | `full_eda` + optional AI summary (**7**) | with a local LLM (Ollama) |

## 6. The service wrapper ([`service_wrapper.py`](service_wrapper.py))

`EDAServiceWrapper` owns the kernel and is the only thing the rest of the program talks to:

| Responsibility | How |
|----------------|-----|
| **Initialise Semantic Kernel** | creates `Kernel()` and registers the 6 plugins with `kernel.add_plugin(...)` |
| **Run one function** | `await run_function("DataProfiler", "profile_dataset", data=df)` → `kernel.invoke(...)`; checks the plugin/function exists and turns Semantic Kernel's `KernelInvokeException` back into a clear message |
| **Run a chain** | `await run_chain("full_eda", "penguins")` executes the steps **in order through `kernel.invoke`**; after each step the output is stored in the chain **context** under its name, where the next steps read it |
| **Validate the flow** | a step cannot start if one of its inputs was not produced by an earlier step; unknown chains, plugins or functions are rejected |
| **Error handling** | a failing step stops the chain **without crashing**: status `failed`, the step and the reason are reported, and earlier results are kept. Optional steps (the AI summary) are skipped with a warning instead |
| **Trace every kernel call** | a **Semantic Kernel function-invocation filter** (`kernel.add_filter(FilterTypes.FUNCTION_INVOCATION, ...)`) records the time and result of every call |
| **Show and save intermediate results** | prints a line per step (inputs ← where from, output, time), and saves each output (`01_raw_data_preview.csv` … `06_report.json`) plus `chain_trace.md` and `trace.json` |
| **Discovery** | `list_functions()` reads the plugins, descriptions and parameters from the kernel; `list_chains()` lists the chains |
| **Optional AI** | `EDAServiceWrapper(enable_ai=True)` registers a local LLM service and the semantic function |

## 7. Installation and execution

**Requirements:** Python 3.10+ and internet only for the first `pip install`. Keep this folder next to
`LAB_3-FASTAPI-DATASCIENCE` (as in the repository) for the Lab 3 connection.

### Easiest (Windows): double-click [`run_lab4.bat`](run_lab4.bat)
It creates `.venv`, installs [`requirements.txt`](requirements.txt) (a few minutes the first time) and shows:
```
  1. Demo: full chain on the 3 sample datasets + error-handling tests
  2. Run the EDA chain on your own CSV file
  3. Run the functions one by one        (step by step)
  4. Compare manual execution vs the function chain
  5. Show the plugins, functions and chains
  6. Start the API (Lab 3 + Lab 4) and open Swagger UI  (stop with Ctrl+C)
  7. Run the tests
  8. Full EDA with an AI summary          (needs Ollama running, optional)
  9. Exit
```
(macOS/Linux: `bash run_lab4.sh`.) Open the reports (`outputs\...\report.html`) in a browser.

### Manual
```bash
cd LAB_4-SEMANTIC-KERNEL-FUNCTION-CHAINS
python -m venv .venv
.venv\Scripts\activate                  # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python main.py demo                     # chain on 3 datasets + error-handling tests
python main.py run my_data.csv          # your own file  (--chain clean_data, --missing median, --outliers cap, --ai)
python main.py steps students_messy     # functions one by one, every intermediate result printed
python main.py compare students_messy   # manual execution vs function chain
python main.py functions                # plugins registered in the kernel
python main.py chains                   # the chains and their steps
python main.py api                      # Lab 3 + Lab 4 API -> http://127.0.0.1:8000/docs
python -m pytest -v                     # 64 tests
```

### Optional: AI summary with a local model (free)
Install [Ollama](https://ollama.com), run `ollama pull llama3.2` once and keep Ollama running, then use menu option
8 or `python main.py run penguins --ai`. Another OpenAI-compatible server can be used with the environment
variables `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY`. Without a model, the step is skipped and everything else works.

## 8. Sample inputs and outputs

All from real runs (full results in [`outputs/`](outputs/README.md), console output in [`outputs/console/`](outputs/console/)).

**Input:** `python main.py run penguins` → intermediate results printed by the wrapper:
```
[1/6] DataLoader.load_dataset  <- source=source
      -> raw_data: DataFrame 344 rows x 7 columns [species, island, bill_length_mm, ...]  (0.004 s)
[2/6] DataProfiler.profile_dataset  <- data=raw_data
      -> profile: 344 rows x 7 columns (4 numeric, 3 categorical); 19 missing cells, 0 duplicates, 0 problems; quality 98/100
[3/6] DataCleaner.clean_dataset  <- data=raw_data, profile=profile, missing_strategy=..., outlier_action=..., valid_ranges=...
      -> cleaned: 344 -> 344 rows, 7 -> 7 columns, missing 19 -> 0; 5 cleaning actions
[4/6] StatisticsAnalyzer.compute_statistics  <- data=cleaned.data, column_types=cleaned.column_types
      -> statistics: 4 numeric and 3 categorical columns analysed; 2 strong correlations; 9 large group differences
[5/6] InsightGenerator.generate_insights  <- profile=profile, cleaning=cleaned, statistics=statistics
      -> insights: 14 insights (6 high importance), 1 recommendation
[6/6] ReportBuilder.build_report  <- profile=profile, cleaning=cleaned, statistics=statistics, insights=insights, ...
      -> report: report.md + report.html with 5 charts in outputs/penguins/full_eda
Chain 'full_eda' COMPLETED in 0.71 s
```
**Final output (insights):** very strong correlation between flipper length and body mass (r = 0.87); flipper length
differs strongly by species (eta² = 0.77, p < 0.001; Gentoo 217 mm, Chinstrap 196 mm, Adelie 190 mm).
→ [report](outputs/penguins/full_eda/report.md)

**Messy data (`students_messy`):** quality **80/100**; 154 → 150 rows, 10 → 9 columns, 13 → 0 missing values in
**14 cleaning actions**: 4 duplicates removed, `batch` (constant) dropped, 5 × `"absent"` converted, 11 labels unified
(`cs`, `CS `, `Cs` → `CS`), the impossible values 120, −5 and 112 set to missing and then filled with the median.
Findings: marks are strongly correlated with each other (r = 0.71–0.77) and with attendance (r = 0.64–0.66);
`study_hours_week` is right-skewed (skew 5.05). → [report](outputs/students_messy/full_eda/report.md)

**Lab 3 movies:** no strong correlation between the numeric columns (strongest r = 0.19); `num_ratings` is extremely
skewed (skew 5.25; 12 % IQR "outliers" are popular movies, not errors); the average rating differs by main genre
(Film-Noir 3.86 highest). → [report](outputs/lab3_movies/full_eda/report.md)

**Missing, incorrect and unexpected inputs** ([demo summary](outputs/demo_summary.md)):

| Input | Result |
|-------|--------|
| `empty.csv`, `header_only.csv`, `one_row.csv` | stopped at step 1: *"is empty (0 bytes)"*, *"has column names but no data rows"*, *"at least 2 rows are needed"* |
| `ragged_rows.csv` | stopped at step 1: *"could not be read as a table (Expected 3 fields in line 3, saw 5)"* |
| `notes.txt`, a missing file | stopped at step 1: *"not a supported file type"*, *"File not found … built-in datasets: …"* |
| `missing_strategy="guess"`, `outlier_action="delete"` | steps 1–2 ran, stopped at step 3 with the allowed values |
| `text_only.csv` | completed: *"no numeric or categorical columns … looks like free text"* |
| `numbers_as_text.csv`, `semicolon_separated.csv` | completed: `"unknown"` converted to missing; `;` delimiter detected |

## 9. Connection to Lab 3 (optional extension)

[`api.py`](api.py) imports the **Lab 3 FastAPI app** from `../LAB_3-FASTAPI-DATASCIENCE` **without changing any Lab 3
file** and adds a new **"Automated EDA (Lab 4)"** section to it. One server now offers both the movie recommendations
of Lab 3 and the EDA service of Lab 4 (`python main.py api` → http://127.0.0.1:8000/docs). If Lab 3 is missing, a
standalone EDA API starts instead.

| Endpoint | What it does |
|----------|--------------|
| `POST /eda/run` | runs a chain on a built-in dataset; `"dataset": "lab3_movies"` = EDA of the **Lab 3 movie catalogue** |
| `POST /eda/upload` | runs a chain on an uploaded CSV file (max 20 MB) |
| `GET /eda/profile/{dataset}` | two **individual** function calls (`load_dataset` → `profile_dataset`) |
| `GET /eda/runs/{run_id}` · `/report` | trace of a run · the HTML report in the browser |
| `GET /eda/functions`, `/eda/chains`, `/eda` | discovery: functions from the kernel, chains, overview |

Errors use the same JSON format as Lab 3 (400 bad file or failed step, with every step listed; 404 unknown run; 422 invalid values).

## 10. Testing results

* **64 automated tests, 64 passed** ([`outputs/test_results.txt`](outputs/test_results.txt)):
  * [`test_plugins.py`](tests/test_plugins.py) (32): every function **on its own**, with valid, missing, incorrect and unexpected inputs;
  * [`test_wrapper.py`](tests/test_wrapper.py) (23): kernel registration, single functions through the kernel, every chain,
    **the output of each step is the input of the next**, saved outputs, stopping at the failed step, the AI step with a
    **fake local LLM** and with Ollama not running, manual = chain;
  * [`test_api.py`](tests/test_api.py) (9): Lab 3 and Lab 4 in one app, run, upload, bad files, invalid requests.
* **Manual vs automated** ([comparison](outputs/comparison/comparison_students_messy.md)): identical profile, cleaned data,
  cleaning log, statistics and insights (5/5 checks) with practically the same time (0.72 s vs 0.70 s). The chain needs
  1 call instead of 6 hand-wired calls, and it also gives saved intermediate results, a trace and error handling.
* Bugs found by testing and fixed: Semantic Kernel cannot build a schema for `pd.DataFrame` parameters (so DataFrames
  are typed `Any`); SK could not convert `valid_ranges=None` into a `dict` for users' own files (now `{}`, with a
  regression test); a duplicated ID column was typed as text; a text-only file was called "ready for modelling".

## 11. Screenshots

| # | Shows |
|---|-------|
| [01](screenshots/01_plugins_and_functions.png) · [02](screenshots/02_function_chains.png) | plugins/functions read from the kernel · the chains |
| [03](screenshots/03_chain_penguins.png) · [04](screenshots/04_chain_students_messy_cleaning.png) · [05](screenshots/05_chain_lab3_movies.png) | full chain with intermediate and final results on the 3 datasets |
| [06](screenshots/06_error_handling.png) | missing, incorrect and unexpected inputs |
| [07](screenshots/07_functions_one_by_one_part1.png) · [08](screenshots/08_functions_one_by_one_part2.png) | functions executed individually, outputs passed by hand, SK filter log |
| [09](screenshots/09_manual_vs_chain.png) | manual execution vs function chain |
| [10](screenshots/10_tests_64_passed.png) | 64 tests passed |
| [11](screenshots/11_report_penguins.png) · [12](screenshots/12_report_students_messy.png) · [13](screenshots/13_report_lab3_movies.png) · [14](screenshots/14_report_charts.png) | final HTML reports and charts |
| [15](screenshots/15_swagger_lab3_plus_lab4.png) | Swagger UI: Lab 3 endpoints + the new Lab 4 section |
| [16](screenshots/16_swagger_eda_run_lab3_movies.png) · [17](screenshots/17_swagger_upload_own_csv.png) · [18](screenshots/18_swagger_upload_bad_file_400.png) · [19](screenshots/19_api_report_in_browser.png) | EDA of the Lab 3 movies through the API, upload, bad upload (400), report in the browser |

Taken from a development run of this code. ✏️ *Add screenshots from your own laptop as `20_...png`.*

## 12. What this project does beyond the minimum requirements

| Minimum required | Done in this project |
|------------------|----------------------|
| ≥ 3 native functions | **6 plugins** (7 native functions) + 1 optional semantic function |
| 1 chain of 3 functions | **4 chains**; the main one has **6** steps; chains are defined as data and reuse the same functions |
| service wrapper | wrapper with single-function and chain execution, flow validation, **SK invocation filter**, trace files, optional steps |
| basic validation | validation in every function + the wrapper; **11 bad or unusual inputs** demonstrated, clear messages |
| display results | printed per step **and saved** (CSV/JSON per step, trace, Markdown + HTML report with 5 charts) |
| test with different inputs | 3 datasets (real, messy synthetic, Lab 3) + 9 edge-case files + **64 automated tests** |
| — | smart type inference (numbers stored as text, IDs, booleans), quality score, label unification, validity rules, IQR outliers, ANOVA + eta² |
| — | **manual vs chain comparison** with an equality check |
| — | **Lab 3 integration** (optional in the lab): EDA endpoints in the Lab 3 API, Lab 3 data analysed, file upload |
| — | **optional local LLM** (Ollama) step, tested offline with a fake server, skipped gracefully when unavailable |
| — | one-click launcher with a menu (`run_lab4.bat`) |

## 13. Learning outcomes

* **Semantic Kernel basics:** a `Kernel` holds plugins (classes) and functions (`@kernel_function` methods with
  `Annotated` descriptions); `kernel.invoke` runs them by name with `KernelArguments`; the same kernel can mix
  native functions and semantic (LLM) functions; **filters** wrap every invocation.
* **Service wrapper design:** one class hides the kernel and gives a simple, safe interface (run a function, run a chain,
  list what is available), so the CLI, the tests and the API all reuse it.
* **Function chaining:** each step's output is stored by name and becomes the next step's input; defining chains as data
  makes new workflows possible without new code.
* **Automated EDA:** profiling before cleaning, why order matters (validity rules before filling missing values,
  outliers before filling), the difference between an *impossible* value and an *outlier*, and that statistically
  significant is not the same as meaningful (see the reflection).
* **Robustness:** validating inputs at every step, failing early with clear messages, and testing edge cases on purpose.

## 14. Repository structure

```
LAB_4-SEMANTIC-KERNEL-FUNCTION-CHAINS/
├── main.py                 # main application: demo, run, steps, compare, functions, chains, api
├── service_wrapper.py      # Semantic Kernel service wrapper (EDAServiceWrapper)
├── chains.py               # the function chains, defined as data
├── plugins/                # reusable functions = Semantic Kernel plugins
│   ├── data_loader.py   data_profiler.py   data_cleaner.py
│   ├── statistics_analyzer.py   insight_generator.py   report_builder.py
│   ├── ai_narrative.py     # optional semantic function (local LLM)
│   └── common.py           # shared helpers, EDAInputError
├── api.py                  # optional extension: EDA endpoints added to the Lab 3 FastAPI app
├── requirements.txt   README.md   reflection.md   .gitignore   pytest.ini
├── data/                   # penguins.csv, students_messy.csv (+ generator), test_inputs/, README.md
├── outputs/                # intermediate and final workflow results (see outputs/README.md)
├── screenshots/            # execution and testing screenshots
├── tests/                  # 64 pytest tests (+ fake local LLM server)
└── run_lab4.bat / run_lab4.sh
```

## 15. Development history (commits)

1. Project setup: Semantic Kernel instance, requirements, .gitignore
2. Datasets: Palmer Penguins, synthetic messy student data with its generator, edge-case test inputs
3. Six reusable native functions as Semantic Kernel plugins with input validation
4. Service wrapper with declarative function chains and the command-line application
5. Optional extension: EDA endpoints in the Lab 3 FastAPI app + optional local-LLM step
6. 64 tests: individual functions, chains and data flow, bad inputs, AI step, API
7. Intermediate and final workflow results
8. Screenshots, README, reflection and launchers

## 16. Rubric mapping

| Criterion | Weight | Where |
|-----------|--------|-------|
| Problem identification and creativity | 10 % | §1, §3 (real + deliberately messy + Lab 3 data), §12 |
| Semantic Kernel implementation | 20 % | `plugins/` (`@kernel_function`), `Kernel`, `add_plugin`, `kernel.invoke`, invocation **filter**, optional semantic function |
| Service wrapper design and functionality | 20 % | [`service_wrapper.py`](service_wrapper.py), §6 |
| Function chain implementation and data flow | 20 % | [`chains.py`](chains.py), §5, saved step outputs in `outputs/`, data-flow test |
| Testing and error handling | 10 % | §8 table, §10: 64 tests |
| GitHub repository and documentation | 10 % | required structure (§14), commits (§15), this README |
| Demonstration and learning reflection | 10 % | [`reflection.md`](reflection.md), `run_lab4.bat` |

---
*AI-assisted learning was used, as the lab permits. I can explain every part of this implementation.*
