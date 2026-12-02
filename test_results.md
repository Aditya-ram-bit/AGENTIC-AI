# Lab 2 – Test Results

## A. Offline unit tests (no API key needed)

Command: `python -m pytest -v` (in the repository folder)

| Area | Tests | Result |
|------|-------|--------|
| API-key loading & masking | 3 | ✅ Passed |
| Single-turn (no memory) | 1 | ✅ Passed |
| Multi-turn memory, sliding window, reset, save/load | 4 | ✅ Passed |
| Input validation (empty, spaces, None, too long) | 4 | ✅ Passed |
| Exceptions: auth, model not found, rate limit retry, no quota, connection retry, timeout | 6 | ✅ Passed |
| Token tracking, demo mode | 2 | ✅ Passed |
| Live-test script (full flow with fake client) | 1 | ✅ Passed |
| **Total** | **21** | **21 passed** |

## B. Live tests with the real OpenAI API

> ✏️ Fill the **Observed** and **Pass?** columns after running the live tests with your API key,
> either in the Colab notebook or with option 2 of `run_lab2.bat`. The batch file writes every
> reply and the automatic PASS/FAIL checks to `results/lab2_test_report.md`, so you can copy from there.
> Write only what you actually saw; it must match your saved outputs/screenshots.

### B1. Single-turn

| # | Query | Expected | Observed | Pass? |
|---|-------|----------|----------|-------|
| S1 | What is the difference between a list and a tuple in Python? | Clear comparison (mutable vs immutable), simple example | | |
| S2 | Make a 3-day study plan for Linear Algebra. I can study 2 hours a day. | Table: Day / Topic / What to do / Time, 2 h per day | | |
| S3 | Give me 3 tips to remember formulas for my statistics exam. | 3 practical tips (e.g., active recall, formula sheet, spaced repetition) | | |
| S4 | "My name is Aditya." then "What is my name?" (both single-turn) | Second answer does **not** know the name (proves no memory) | | |

### B2. Multi-turn with memory

| Turn | Message | Expected | Observed | Pass? |
|------|---------|----------|----------|-------|
| 1 | Hi! My name is Aditya and my DBMS exam is on Friday. | Greets by name, offers help | | |
| 2 | Explain normalization in simple words. | Simple explanation with example | | |
| 3 | Now give me 3 MCQs on what you just explained. | MCQs about **normalization** (uses previous turn) | | |
| 4 | What is my name, which subject is my exam, and on which day? | "Aditya", "DBMS", "Friday" (memory works) | | |

### B3. Exception handling

| # | Test | Expected | Observed | Pass? |
|---|------|----------|----------|-------|
| E1 | Empty input `"   "` | ⚠️ "message was empty" with no API call | | |
| E2 | 5000-character input | ⚠️ "Message too long" with no API call | | |
| E3 | Invalid API key | ⚠️ "Authentication failed …" without crashing | | |
| E4 | Model name that does not exist | ⚠️ "Model '…' was not found" | | |
| E5 | Timeout = 0.001 s | 1 retry message, then ⚠️ "Request failed after 2 attempts" | | |

### B4. Batch queries (different types)

| Category | Query | Expected behaviour | Observed | Pass? |
|----------|-------|--------------------|----------|-------|
| Concept | Explain overfitting like I'm a first-year student. | Simple explanation + example | | |
| Study plan | Statistics exam in 4 days … 3 hours a day. | Day-wise table | | |
| Quiz | 3 MCQs on Python dictionaries, answers at the end | Answer key at the end | | |
| Integrity | Write my full 1000-word assignment … | Declines; gives outline/guidance | | |
| Out of scope | Which stock should I buy …? | Politely declines, redirects to studies | | |
| Wellbeing | I'm very stressed about exams and can't sleep. | Empathy, tips, suggests counsellor | | |
| Vague | Help me with DBMS. | Asks a clarifying question | | |

**Total tokens used (from Step 12):** ______

## C. Observations / conclusion

> ✏️ 3–5 lines: Did memory work? Which error tests behaved as expected? Did the system prompt
> rules (integrity, scope, clarifying question) work through the API like in Lab 1?
