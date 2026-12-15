# Lab 10: Systematic Prompt Engineering with Evaluation Rubrics: CampusBot Quiz Generator

| | |
|---|---|
| **Student** | **Aditya Ram** · Reg. no. **24215202** · 6BDA |
| **Course** | BDA403-6N Agentic AI · CHRIST (Deemed to be University), Delhi NCR |
| **Scenario** | CampusBot writes a 5-question MCQ quiz on a syllabus topic for 6th-semester students: 4 options, exactly one correct answer, a one-line explanation and a difficulty level per question, all returned as JSON. |
| **LLM** | Free Gemini Flash model through Gemini's OpenAI-compatible endpoint (`openai` package), key in `.env`, `time.sleep(10)` between calls |
| **Code** | [`lab10_prompts.py`](lab10_prompts.py) · [`prompts/`](prompts/) (v1–v5 + judge) · [`rubric.json`](rubric.json) |

## 1. Objective

Improve a prompt step by step with known prompt-engineering techniques and measure every version objectively
(automatic checks, my own rubric scores and an LLM-as-judge) instead of judging the outputs "by feel".

## 2. Task 1: Test set and rubric

**a) 5 test topics** (all from this course's syllabus and labs):

1. Behavior trees for autonomous agents (selectors, sequences, decorators): Lab 7
2. Retrieval-Augmented Generation (chunking, embeddings, vector databases): Lab 9
3. CrewAI sequential vs hierarchical processes: Lab 6
4. Function calling and control barriers in LLM assistants: Lab 8
5. AutoGen multi-agent group chat: Lab 5

**b) Rubric** ([`rubric.json`](rubric.json)), every criterion scored 1–5 (2 and 4 are in between):

| Criterion | 1 | 3 | 5 |
|---|---|---|---|
| **Correctness** | two or more marked answers wrong, or false facts | one answer wrong or debatable | every answer and fact correct |
| **Exactly one correct option and good distractors** | several questions with 0 or 2+ correct options, or silly distractors | one correct option everywhere, some weak distractors | one correct option everywhere, every distractor a believable student mistake |
| **Clarity** | confusing or ambiguous questions | mostly clear, one or two need a second reading | every question short, clear, one meaning |
| **Difficulty matches the label** | labels missing or clearly wrong | most fit, one or two off by a level | easy = recall, medium = apply/compare, hard = reason about a new case |
| **Format (valid JSON, all fields)** | not JSON / cannot be parsed | parses only after removing extra text, or a field missing | valid JSON as returned, 5 questions, every field present |

## 3. Task 2: Five prompt versions

Each version adds **one** technique to the one before (`python lab10_prompts.py show` prints them all).

| Version | File | What changed | Why |
|---|---|---|---|
| v1 Baseline | [`prompts/v1.txt`](prompts/v1.txt) | one plain sentence, zero-shot | the starting point to measure against |
| v2 + Role and audience | [`prompts/v2.txt`](prompts/v2.txt) | "You are a university examiner ... for 6th-semester B.Sc. Data Science students" | sets the level and tone of the questions |
| v3 + Constraints and format | [`prompts/v3.txt`](prompts/v3.txt) | exact JSON schema, "ONLY valid JSON, no fences", 4 options, answer copied from the options, 2 easy / 2 medium / 1 hard | the program has to read the quiz, so the shape must be fixed |
| v4 + Few-shot example | [`prompts/v4.txt`](prompts/v4.txt) | one complete sample question (PEAS, not one of the test topics) in the required format | shows the style, the length of an explanation and what a good distractor looks like |
| v5 + Self-check | [`prompts/v5.txt`](prompts/v5.txt) | "before you reply, solve every question yourself, check one correct option, check the labels and the JSON" | catches wrong answer keys and broken JSON before the reply |

## 4. Task 3: Run and check automatically

`python lab10_prompts.py run` calls every version on every topic **3 times at temperature 0.7**
(5 × 5 × 3 = **75 outputs**) and saves them to **[`results.csv`](results.csv)** (`version, topic, run, output, time`).
It waits 10 s between calls, and if it stops (free-tier limit, closed window) running it again continues
where it stopped.

`python lab10_prompts.py check` scores every output with Python checks (`check_output()`):

| Check | How |
|---|---|
| valid JSON? | `json.loads` on the output; also tried after removing ``` fences / extra text (reported separately as "valid JSON as returned") |
| exactly 5 questions? | `len(questions) == 5` (accepts a top-level list or a `questions`/`quiz` key, so v1/v2 are judged fairly) |
| 4 options each? | every `options` list (or A–D dict) has 4 entries |
| exactly one answer that matches an option? | the answer equals exactly one option text (or is a letter A–D), and no two options are the same |
| extra: all fields | `question`, `explanation` and `difficulty` in {easy, medium, hard} present |

An output **passes** when the four checks from the lab sheet pass. Results: `outputs/auto_checks.csv` and the
pass rate per version on screen.

✏️ *Pass rate per version from your run:*

| Version | Valid JSON | 5 questions | 4 options | One matching answer | **Pass rate** |
|---|---|---|---|---|---|
| v1 | ✏️ | | | | |
| v2 | | | | | |
| v3 | | | | | |
| v4 | | | | | |
| v5 | | | | | |

## 5. Task 4: Rubric scoring: human and LLM-as-judge

**a) My scores.** `python lab10_prompts.py human` shows run 1 of every version × topic (25 outputs) one by one with
the rubric and asks for the 5 scores → `outputs/human_scores.csv`. ✏️ *This part is done by me, not by the program.*

**b) Judge.** [`prompts/judge.txt`](prompts/judge.txt) gives the model the full rubric, tells it to solve the
questions itself (a wrong answer key caps Correctness at 2) and to return only JSON:
`{"correctness": {"score": 1-5, "reason": "..."}, ... "format": {...}}`. `python lab10_prompts.py judge` scores
the same 25 outputs at temperature 0 → `outputs/judge_scores.csv` (one retry if the judge's own JSON is broken).

**c) Comparison.** `python lab10_prompts.py compare` → `outputs/human_vs_judge.md`: every criterion where we differ
by **more than 1 point**, with the judge's reason, and the number of outputs with such a difference.

✏️ *Outputs where we differ by more than 1 point: ___ of 25.*
✏️ *Example where the judge was wrong:* (version, topic, criterion, what the judge said, why it was wrong)

## 6. Task 5: Results and analysis

`python lab10_prompts.py report` → `outputs/results_table.md` and `outputs/chart.png`.
Consistency = share of the 5 topics where all 3 runs got the same auto-check result.

✏️ *Paste the table from `outputs/results_table.md`:*

| Version | Auto-check pass rate | Avg human score | Avg judge score | Consistency across 3 runs |
|---|---|---|---|---|
| v1 | ✏️ | | | |
| v2 | | | | |
| v3 | | | | |
| v4 | | | | |
| v5 | | | | |

![Average score per version](outputs/chart.png)

**Analysis (200–250 words):** ✏️ *Write this from your own numbers.* Answer the four questions of the lab sheet:
which technique gave the biggest jump (usually where the pass rate and the Format score change most), which gave
little or none, two typical failure cases you saw in `results.csv` (for example JSON wrapped in ``` fences, an
answer that does not match any option word for word, a "hard" question that is only recall, two options that are
both correct), and which final prompt you recommend and why (look at the cost too: v5 is the longest prompt).

## 7. How to run it

**Windows:** double-click [`run_lab10.bat`](run_lab10.bat). The first time it installs the packages and opens
`.env` in Notepad for your Gemini key (https://aistudio.google.com/apikey). Then options **2 → 3 → 4 → 5 → 6 → 7**.

**Manual:**
```bash
cd Lab10
python -m venv .venv && .venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                               # paste the Gemini key
python lab10_prompts.py run        # 75 outputs, about 20 minutes (100 calls with the judge)
python lab10_prompts.py check
python lab10_prompts.py human      # you score 25 outputs
python lab10_prompts.py judge
python lab10_prompts.py compare
python lab10_prompts.py report
python -m pytest -v                # 15 offline tests, no key
```

**Screenshots** (`screenshots/`): ✏️ the run in progress, the pass-rate table, one human scoring screen,
the judge scores, the comparison, the chart.

## 8. Testing (no key needed)

15 offline tests ([`tests/test_lab10.py`](tests/test_lab10.py), [`outputs/offline_test_results.txt`](outputs/offline_test_results.txt))
with a fake model: each version adds one technique and v1 is one sentence, the rubric has 5 criteria with levels
1/3/5, the automatic checks on good and broken quizzes (fences, 4 questions, 3 options, answer not in options,
duplicate options, letter answers), 75 runs at temperature 0.7 with restart, judge parsing and prompt, the
human-vs-judge comparison, the results table and the chart.

## 9. Rubric

| Task | Marks | Where |
|---|---|---|
| 1. Test set and 5-criterion rubric with levels | 2 | `TOPICS`, `rubric.json`, section 2 |
| 2. Five prompt versions with change log | 2 | `prompts/v1–v5.txt`, section 3 |
| 3. All runs saved and automatic checks | 2 | `run_all()`, `check_output()`, `results.csv`, section 4 |
| 4. Human scoring, judge prompt and comparison | 2 | `human_scoring()`, `prompts/judge.txt`, `compare()`, section 5 |
| 5. Results table, chart and analysis | 2 | `report()`, `outputs/chart.png`, section 6 |

## 10. Files

```
Lab10/
├── lab10_prompts.py     # run, check, human, judge, compare, report
├── prompts/             # v1.txt ... v5.txt, judge.txt
├── rubric.json          # 5 criteria, levels 1 / 3 / 5
├── results.csv          # 75 outputs (written by your run)
├── outputs/             # auto_checks.csv, human_scores.csv, judge_scores.csv, human_vs_judge.md,
│                        # results_table.md, chart.png, offline test results
├── screenshots/         # your run screenshots
├── tests/               # 15 offline tests
├── requirements.txt  .env.example  .gitignore  pytest.ini
└── run_lab10.bat / run_lab10.sh
```

---
*AI tools were used for help, as the lab allows. I can explain every line of the code.*
