# Lab 4 – Learning Reflection

**Student:** Aditya Ram · **Registration number:** 24215202 · **Application:** Automated exploratory data analysis (EDA)

> ✏️ These answers describe what really happened while building and testing this project.
> Read them, rewrite them in your own words, and add what you noticed in your own runs.

## 1. Why did you select this particular application?

Exploratory data analysis is the first step of every data science project, and I repeat it by hand for every new
dataset: check the types, count the missing values, fix the mistakes, calculate statistics and look for
relationships. It is a natural **chain**: each step needs the result of the step before it (you cannot clean before
you know what is wrong, and you cannot trust statistics before cleaning). That makes it a good fit for function
chaining, and the result is useful outside this lab, because the same chain works on any CSV file. I could also
connect it to Lab 3 by analysing the MovieLens movie catalogue and adding the EDA service to the Lab 3 API.

## 2. What is the role of Semantic Kernel in your application?

Semantic Kernel is the **engine that holds and runs the functions**:

* The six classes in `plugins/` are registered in a `Kernel` as **plugins**; every method with `@kernel_function`
  becomes a function the kernel knows by name, with a description and typed parameters (`Annotated[...]`).
* The service wrapper never calls the Python methods directly: it calls `kernel.invoke(plugin_name, function_name,
  arguments)`. So the functions can be listed, described and run in a uniform way (`main.py functions` reads them
  from the kernel).
* A **function-invocation filter** (`kernel.add_filter(FilterTypes.FUNCTION_INVOCATION, ...)`) runs around every
  call, so I record the time and status of every function without changing the functions.
* The same kernel can also hold a **semantic function** (a prompt + an LLM): the optional `AIAnalyst.write_summary`
  step uses a local Ollama model. Native and AI functions are run in exactly the same way.

## 3. What functions did you develop, and how are they connected?

| # | Function | Receives | Returns |
|---|----------|----------|---------|
| 1 | `DataLoader.load_dataset` | a file path or dataset name | the raw DataFrame |
| 2 | `DataProfiler.profile_dataset` | the raw DataFrame | a profile: column types, missing values, problems, quality score |
| 3 | `DataCleaner.clean_dataset` | the raw DataFrame + the profile | the cleaned DataFrame, a cleaning log, column types |
| 4 | `StatisticsAnalyzer.compute_statistics` | the cleaned DataFrame + column types | summaries, correlations, ANOVA group comparisons |
| 5 | `InsightGenerator.generate_insights` | profile + cleaning result + statistics | ranked insights and recommendations |
| 6 | `ReportBuilder.build_report` | all of the above | charts, report.md, report.html |

They are connected in `chains.py`: every step says where each input comes from and what its output is called.
For example step 4 takes `data` from `cleaned.data` and `column_types` from `cleaned.column_types`. The profile is
used twice: by the cleaner (what to fix) and by the insight generator (what was wrong before cleaning).

## 4. How does the service wrapper manage function execution?

`EDAServiceWrapper` creates the kernel, registers the plugins and the filter, and offers two ways to run things:

* `run_function(plugin, function, **arguments)` runs **one** function through `kernel.invoke`. It first checks that
  the plugin and function exist, and turns Semantic Kernel's `KernelInvokeException` back into the real reason
  (e.g. *"'empty.csv' is empty (0 bytes)"*).
* `run_chain(chain, source, ...)` runs **all steps in order**. It keeps a *context* dictionary: before a step it
  collects the inputs from the context (and refuses to run if an input was never produced), after the step it
  stores the output under its name, prints one line (inputs, output summary, time) and saves the result as a CSV or
  JSON file. If a step fails, the chain stops there, marks the run as `failed` with the step and the reason, and keeps
  everything that was already done. Optional steps (the AI summary) are skipped instead, so the report is still made.
  At the end it writes `chain_trace.md` and `trace.json`.

## 5. How does function chaining improve data processing and automation?

* **One call instead of six.** `python main.py compare` showed that the manual version needs six calls with every
  output passed by hand, while the chain is one call, with **identical results** (5/5 checks) and the same speed.
* **Correct order every time.** The order (validity rules → outliers → fill missing values) is written once. When I
  wired the steps by hand it was easy to pass the raw data instead of the cleaned data to the statistics.
* **Reuse.** The same six functions build four chains (`full_eda`, `clean_data`, `quick_stats`, `full_eda_ai`).
  A new workflow is a new list of steps, not new code.
* **Transparency.** Every intermediate result is saved, so I can see exactly what each function produced and where
  a problem started.
* **Robustness and scale.** Errors are caught at the step where they happen, and the same chain ran unchanged on
  344 penguins, 154 messy student records, 9,742 movies and nine edge-case files.

## 6. What challenges did you encounter, and how did you resolve them?

| Challenge | How I resolved it |
|-----------|-------------------|
| Semantic Kernel crashed when a parameter was typed `pd.DataFrame`: it tries to build a JSON schema for every parameter. | Typed DataFrame parameters as `Any` (with a description). The real DataFrame still passes between the functions. |
| For my own CSV files the cleaning step failed: *"valid_ranges is expected to be parsed to dict but is not"*. SK could not convert `None` into a `dict`. | The wrapper passes `{}` ("no rules") instead of `None`. A regression test keeps it fixed. |
| SK wraps every error in `KernelInvokeException`, so the user only saw *"Error occurred while invoking function"*. | The wrapper reads the original error (`__cause__`) and shows its message. |
| `student_id` was typed as text, because the 4 duplicate rows made some IDs repeat. | An ID-named column that is at least 90 % unique is an identifier; repeated IDs are reported as a separate problem. |
| An impossible mark (120) and an unusual but possible value (70 study hours) are different things. | Two separate steps: **validity rules** (domain knowledge, set to missing) and **IQR outliers** (statistics, only flagged by default). |
| A text-only file got the recommendation "ready for modelling". | A rule for data with no numeric or categorical columns, plus a test. |
| Years were printed as "1,999". | Thousands separators only from 10,000. |
| Some "insights" are statistically true but meaningless: in the Lab 3 movies, *n_genres differs by main_genre* (eta² = 0.36), only because MovieLens lists genres alphabetically, so the "main" genre is just the first one alphabetically. Also, 12 % of movies are IQR "outliers" in `num_ratings` because the distribution is very skewed, not because of errors. | I kept these in the report and explained them. Automated EDA finds patterns, but a person still has to judge them. |
| Saved outputs contained absolute paths of the computer they were made on. | Paths inside the lab folder are saved as relative paths. |

## 7. How would you extend your application to solve a more complex data science problem?

* **Add a modelling chain:** `load → profile → clean → feature engineering (encoding, scaling, log transforms that the
  insights recommend) → train/test split → train a model → evaluate → explain`, reusing the first three functions.
  The penguins data could predict body mass from flipper length (r = 0.87), the student data could predict marks.
* **Let an AI agent plan the chain:** give the plugin descriptions to an LLM with automatic function calling, so it
  chooses which functions to run for a question like *"is my data ready for regression?"*.
* **More analysis functions:** time-series checks for date columns, text statistics for free-text columns, chi-square
  tests between categorical columns, multicollinearity (VIF), automatic detection of the target column.
* **Configurable chains:** load chain definitions from a YAML file, run independent steps in parallel, and cache
  results so a changed option only re-runs the steps after it.
* **Scale:** process large files in chunks or with Polars/Dask, and run the API in Docker with a job queue.
