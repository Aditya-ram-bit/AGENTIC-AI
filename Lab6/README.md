# Lab 6: CrewAI Role-Based Agents with Task Coordination: Placement Preparation Crew

| | |
|---|---|
| **Student** | **Aditya Ram** · Reg. no. **24215202** · 6BDA |
| **Course** | BDA403-6N Agentic AI · Unit 3 · CHRIST (Deemed to be University), Delhi NCR |
| **Scenario** | Riya, a final-year student (Python, SQL and Excel basics), wants a Data Analyst job. The crew reads a Data Analyst job description and prepares a 2-week placement plan for her. |
| **Framework** | CrewAI 1.15 (`crewai[litellm]`) |
| **LLM** | **Free Groq API** (`llama-3.3-70b-versatile`) instead of a local Ollama model: no 2 GB download, much faster, works on any laptop. Ollama (`llama3.2`, the lab sheet's setup) and Gemini still work with one line in `.env`. |
| **Code** | [`lab6_crew.py`](lab6_crew.py) (the crew) · [`llm_setup.py`](llm_setup.py) (the LLM) · [`make_report.py`](make_report.py) (report + ZIP) |

## 1. Objective

Build a role-based multi-agent crew in CrewAI, coordinate its tasks with the **sequential** and the
**hierarchical** process, and monitor the agents' work with CrewAI's observability features.

## 2. Agent and task design

| Agent | Role | Goal | Task (expected output) | Context received |
|---|---|---|---|---|
| a) Job Market Analyst | Recruiter who screens entry-level Data Analyst applications | Find the 5 skills that matter most for getting hired | `extract_top_skills`: numbered list of exactly 5 skills, why each matters, evidence from the job post | none: reads `{job_post}` |
| b) Skill Gap Advisor | Placement-cell career counsellor, honest but encouraging | Compare the skills with Riya's profile and rank her gaps | `find_skill_gaps`: table Priority / Skill / What Riya can do now / Gap to close + 2-line summary | **output of task a** (`context=[skills_task]`) + `{profile}` |
| c) Study Plan Coach | Trainer who prepares freshers for placement drives | Turn the gaps into a realistic day-by-day 2-week plan | `make_two_week_plan`: table Day 1–14 (focus, what to learn, practice, free resource, hours), mini project, final checklist → **`outputs/riya_plan.md`** | **output of task b** (`context=[gap_task]`) + `{profile}` |
| Placement Officer (manager, hierarchical only) | Head of the placement cell, never does the specialists' work | Give each task to the right specialist, check the result | receives every task and delegates it | each task's context + the coworkers' answers |

All three specialists: `allow_delegation=False`, `verbose=True`, their own `llm`. The manager:
`allow_delegation=True`, `max_iter=8`. Full text of every role, goal and backstory: [`lab6_crew.py`](lab6_crew.py);
generated table: [`outputs/design_table.md`](outputs/design_table.md) (`python lab6_crew.py --design`).

## 3. Architecture

![Architecture](architecture/architecture.png)

**Coordination (Task 2).** `{job_post}` and `{profile}` in the task descriptions are filled by
`crew.kickoff(inputs={"job_post": ..., "profile": ...})` from [`data/job_post.txt`](data/job_post.txt) (a
fictional BrightCart Retail job) and [`data/riya_profile.txt`](data/riya_profile.txt). `context=[...]` adds the
output of the listed task to the next agent's prompt (checked in the tests: the Study Plan Coach sees the
advisor's table and *not* the analyst's list, because only the gap task is in its context).

**Sequential (Task 3).** `Process.sequential`: task a → b → c in order, each by its own agent: 3 LLM calls.

**Hierarchical (Task 4).** `Process.hierarchical` with `manager_agent=placement_officer`. The tasks are the same,
but **no agent is fixed**, so the Placement Officer must decide who does each one. It uses CrewAI's
`delegate_work_to_coworker` tool, waits for the answer and reviews it. If an agent were fixed on a task,
CrewAI would let the manager delegate only to that agent, and there would be no real decision to observe.
The plan of this run is saved to `outputs/riya_plan_hierarchical.md` for the comparison.

## 4. Observability (Task 5): all three options, plus extras

| Feature | Where | What it shows |
|---|---|---|
| `output_log_file="outputs/crew_log.txt"` | `Crew(...)` | every task start/finish with time, agent and output; a header line per run |
| `step_callback` | `step_callback()` | each tool step; in the hierarchical run: `manager delegated work -> Skill Gap Advisor: ...` |
| `task_callback` | `task_callback()` | which agent finished which task, how long it took and how long the answer is |
| `crew.usage_metrics` | printed after kickoff | tokens and requests of the whole crew |
| extra: tokens per agent | `run_crew()` | LLM calls and tokens of every agent, from each agent's own LLM object |
| extra: run summary | `outputs/run_<process>.json` | status, duration, usage, tasks, delegations, events |
| extra: banner | `banner()` | user name, computer and time at the top of each run, for the screenshots |

## 5. How to run it

**Steps for you (Windows):**
1. Double-click [`run_lab6.bat`](run_lab6.bat). The first time it creates `.venv` and installs CrewAI (3–5 min),
   then opens `.env` in Notepad: paste your Groq key after `GROQ_API_KEY=` (the same key as LCA 2 / Lab 5, or a
   new free one from https://console.groq.com/keys), save and close.
2. Option **1** runs both processes (about 2–5 minutes). Take screenshots while it runs: the banner (your user
   name and time), the agents working, the `STEP manager delegated work ->` lines, the comparison table.
3. Save the screenshots in `screenshots/` (for example `01_sequential_start.png`, `02_sequential_plan.png`,
   `03_hierarchical_delegation.png`, `04_comparison.png`).
4. Option **4** writes `my_comparison.txt` (a draft from your real numbers), `Lab6_Report.pdf` and
   **`24215202_AdityaRam_Lab6.zip`**. Rewrite `my_comparison.txt` in your own words, run option 4 again, upload the ZIP.

**Manual (any OS):**
```bash
cd Lab6
python -m venv .venv
.venv\Scripts\activate              # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env              # then paste the Groq key into .env
python lab6_crew.py                 # sequential, then hierarchical
python make_report.py               # comparison + report PDF + submission ZIP
python -m pytest -v                 # 21 offline tests (no key)
```
Other options: `python lab6_crew.py sequential`, `... hierarchical`, `--design`, `--list-models`.
Local model as in the lab sheet: install Ollama, `ollama pull llama3.2`, put `LLM_PROVIDER=ollama` in `.env`.

## 6. Results

✏️ *Filled in from your own run (option 1 + option 4). The numbers below come from `outputs/comparison.md`.*

| | Sequential | Hierarchical |
|---|---|---|
| Time | ✏️ | ✏️ |
| LLM calls / tokens | ✏️ | ✏️ |
| Delegations seen | 0 | ✏️ |
| Final plan | [`outputs/riya_plan.md`](outputs/) | [`outputs/riya_plan_hierarchical.md`](outputs/) |

**Comparison (150–200 words):** ✏️ *from `my_comparison.txt` after your run.*

**Screenshots:** ✏️ *your runs* · offline: [tests](screenshots/offline_tests_21_passed.png), [design table](screenshots/offline_design_table.png)

## 7. Problems found while building (part of the learning)

| Problem | Fix |
|---|---|
| `output_log_file` crashed when the `outputs/` folder did not exist yet | the program creates the folder first |
| CrewAI silently rewrites an absolute `output_file` path into a relative one | relative paths, and the program works in its own folder |
| `crew.usage_metrics` showed 3× the real tokens: it adds up the LLM object of every agent, and all agents shared one | every agent gets its own LLM object (`new_llm()`) |
| In the hierarchical run CrewAI counts the manager twice in `usage_metrics` | an exact count per agent is printed and saved next to it |
| `step_callback` only fires after tool steps, and the crew's callback is not given to the manager | the manager gets the callback directly; `task_callback` reports every finished task |
| With a task's agent fixed, the manager can only delegate to that agent | hierarchical tasks have no fixed agent |
| Free tier: requests and tokens per minute | `max_rpm=20`, automatic retries (`num_retries=5`), 30 s pause between runs, `max_tokens=3000` |

## 8. Testing (no key needed)

21 offline tests ([`tests/`](tests/), [`outputs/offline_test_results.txt`](outputs/offline_test_results.txt)) run the
**real CrewAI crews** against a small fake Groq server ([`tests/fake_llm.py`](tests/fake_llm.py)): agent and task
definitions, context chaining (checked inside the prompts), `{job_post}` filling, the plan file, the log file,
both callbacks, usage metrics, 3 delegations in the hierarchical run, the comparison, the PDF report, the ZIP
(without `.env`), a missing / invalid key, rate-limit messages, and the Ollama / Gemini settings.

## 9. Beyond the minimum

- All three observability options plus tokens per agent, run summaries and a username/time banner.
- The hierarchical run really lets the manager choose the worker (no fixed agents), and every delegation is recorded.
- An automatic comparison (time, calls, tokens, delegations, plan checks: 14 days, mini project, checklist).
- `make_report.py` builds the 3–5 page report PDF and the `RollNo_Name_Lab6.zip` from your own run.
- Free cloud LLM with automatic model choice, plus Gemini and Ollama; one-click launcher; 21 offline tests.

## 10. Rubric

| Task | Marks | Where |
|---|---|---|
| 1. Agents with role, goal, backstory | 2 | `create_agents()`, section 2 |
| 2. Tasks with expected_output and context chaining | 2 | `create_tasks()`, section 3 |
| 3. Sequential crew with output file | 2 | `run_crew("sequential")`, `outputs/riya_plan.md` |
| 4. Hierarchical crew with manager | 2 | `create_manager()`, `run_crew("hierarchical")` |
| 5. Observability and comparison | 2 | section 4, `outputs/crew_log.txt`, `my_comparison.txt` |

## 11. Files

```
Lab6/
├── lab6_crew.py            # agents, tasks, both processes, callbacks, log file, usage metrics
├── llm_setup.py            # Groq (default) / Gemini / Ollama, key from .env
├── make_report.py          # comparison draft, Lab6_Report.pdf, 24215202_AdityaRam_Lab6.zip
├── data/                   # job_post.txt, riya_profile.txt (the kickoff inputs)
├── outputs/                # riya_plan.md, riya_plan_hierarchical.md, crew_log.txt, run_*.json, comparison.md
├── screenshots/            # your run screenshots (+ offline_* screenshots)
├── architecture/           # architecture.svg / .png
├── tests/                  # 21 offline tests + fake Groq server
├── requirements.txt  .env.example  .gitignore  pytest.ini
└── run_lab6.bat / run_lab6.sh
```

---
*AI tools were used for help, as the lab allows. I can explain every line of the code.*
