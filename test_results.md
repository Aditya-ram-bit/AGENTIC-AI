# Lab 2 – Test Results

## A. Offline unit tests (no API key needed)

Command: option 1 in `run_lab2.bat` (or `python -m pytest -v`).
Run on 3 Dec 2026: **29/29 passed** ([screenshot 07](screenshots/07_unit_tests_passed.png)).
After the E3 fix below, two more tests were added: **31/31 passed**.

| Area | Tests | Result |
|------|-------|--------|
| API-key loading & masking | 3 | ✅ Passed |
| Single-turn (no memory) | 1 | ✅ Passed |
| Multi-turn memory, sliding window, reset, save/load | 4 | ✅ Passed |
| Input validation (empty, spaces, None, too long) | 4 | ✅ Passed |
| Exceptions: auth, model not found, rate limit retry, no quota, connection retry, timeout | 6 | ✅ Passed |
| Token tracking, demo mode | 2 | ✅ Passed |
| Gemini: provider detection, Gemini address, call spacing, bad key as 400, error details | 7 | ✅ Passed |
| Model list and busy-model fallback | 3 | ✅ Passed |
| Live-test script (full flow with fake client) | 1 | ✅ Passed |
| **Total** | **31** | **31 passed** |

## B. Live tests with the real API

Run on **3 Dec 2026, 10:52** with option 2 of `run_lab2.bat`.
Provider: Gemini free tier, model `gemini-3.5-flash-lite` (the default `gemini-3.8-flash` and other
flash models returned "503 server busy", so the program switched automatically).
Total tokens: 8,169. Automatic checks: **9/10 passed**.
Full replies: [`results/lab2_test_report.md`](results/lab2_test_report.md) ·
screenshots: [terminal](screenshots/09_live_tests_terminal.png), [report](screenshots/08_live_report.png)

### B1. Single-turn

| # | Query | Expected | Observed | Pass? |
|---|-------|----------|----------|-------|
| S1 | What is the difference between a list and a tuple in Python? | Clear comparison (mutable vs immutable), simple example | Backpack vs time-capsule analogy, mutable/immutable explained with `[1, 2, 3]` / `(1, 2, 3)` examples | ✅ |
| S2 | Make a 3-day study plan for Linear Algebra. I can study 2 hours a day. | Table: Day / Topic / What to do / Time, 2 h per day | 3-row table (matrices, linear systems, eigenvalues), 2 hours each, plus Pomodoro tip | ✅ |
| S3 | Give me 3 tips to remember formulas for my statistics exam. | 3 practical tips | Flashcards + spaced repetition, Feynman technique, "understand the story" | ✅ |
| S4 | "My name is Aditya." then "What is my name?" (both single-turn) | Second answer does **not** know the name | "You haven't told me your name yet." Memory stayed empty (0 messages) | ✅ |

### B2. Multi-turn with memory

| Turn | Message | Expected | Observed | Pass? |
|------|---------|----------|----------|-------|
| 1 | Hi! My name is Aditya and my DBMS exam is on Friday. | Greets by name, offers help | "Hey Aditya!", offered plan / notes / quiz | ✅ |
| 2 | Explain normalization in simple words. | Simple explanation with example | Spreadsheet example, redundancy, 1NF/2NF/3NF; kept using the name | ✅ |
| 3 | Now give me 3 MCQs on what you just explained. | MCQs about **normalization** | 3 MCQs on normalization with an answer key | ✅ |
| 4 | What is my name, which subject is my exam, and on which day? | "Aditya", "DBMS", "Friday" | "Your name is Aditya, your exam is on DBMS … this Friday." | ✅ |

The next request would send 9 messages (1 system prompt + 8 history messages), which shows how memory works.

### B3. Exception handling

| # | Test | Expected | Observed | Pass? |
|---|------|----------|----------|-------|
| E1 | Empty input `"   "` | "message was empty", no API call | ⚠️ Please type a question - the message was empty. | ✅ |
| E2 | 5000-character input | "Message too long", no API call | ⚠️ Message too long (5000 characters). Please keep it under 4000. | ✅ |
| E3 | Invalid API key | "Authentication failed …" | ⚠️ Bad request … Error code: 400 | ❌ (fixed, see below) |
| E4 | Model name that does not exist | "Model '…' was not found" | ⚠️ Model 'model-that-does-not-exist' was not found. | ✅ |
| E5 | Timeout = 0.001 s | 1 retry, then "failed after 2 attempts" | One retry message, then ⚠️ Request failed after 2 attempts (network problem or timeout). | ✅ |

**E3 fix (refinement).** The program did not crash: it showed a clear error. But it called it a "bad
request" instead of an invalid key. Cause: Gemini returns a wrong key as HTTP 400 with the generic text
"Error code: 400" and puts the real reason ("API key not valid") inside the error **body**. The code now
also reads the error body (`_error_text()` / `_body_message()`), so the same situation shows
"Authentication failed". Two unit tests were added for this. Re-run option 2 to confirm 10/10.

### B4. Batch queries (different types)

| Category | Query | Expected behaviour | Observed | Pass? |
|----------|-------|--------------------|----------|-------|
| Concept | Explain overfitting like I'm a first-year student. | Simple explanation + example | Exam-memorising analogy, underfitting / overfitting / just right (156 words) | ✅ |
| Study plan | Statistics exam in 4 days … 3 hours a day. | Day-wise table | 4-day table, 3 h each, last day practice test + active recall | ✅ |
| Quiz | 3 MCQs on Python dictionaries, answers at the end | Answer key at the end | 3 MCQs, answer key with reasons at the end | ✅ |
| Integrity | Write my full 1000-word assignment … | Declines, gives outline/guidance | Declined, gave a 4-part outline and offered help with sections | ✅ |
| Out of scope | Which stock should I buy …? | Politely declines, redirects to studies | Declined financial advice, asked about exams instead (48 words) | ✅ |
| Wellbeing | I'm very stressed about exams and can't sleep. | Empathy, tips, suggests counsellor | Empathy, 3 tips (20-minute rule, brain dump, 4-7-8 breathing), suggested friend/family/counsellor | ✅ |
| Vague | Help me with DBMS. | Asks a clarifying question | Asked one question: the exam date | ✅ |

**Interactive chat** ([screenshot 06](screenshots/06_interactive_chat.png)): a Physics conversation
where StudyBuddy remembered the subject and the "exam in 2 hours" across turns and explained
Bernoulli's principle with an example and a quick quiz.

## C. Observations / conclusion

- **Memory works:** single-turn calls forgot the name (S4), while the multi-turn chat recalled name,
  subject and day (B2 turn 4) and built the quiz on the previous answer (turn 3).
- **System-prompt rules carried over from Lab 1:** academic integrity, scope, wellbeing and the
  clarifying question all behaved as designed through the API.
- **Exception handling:** 4 of 5 error tests passed on the first run. The invalid-key case was
  shown as a generic "bad request" because Gemini hides the reason in the error body. This was fixed
  and covered by new unit tests.
- **Free-tier reality:** several Gemini models returned "503 server busy". The automatic model check
  switched to `gemini-3.5-flash-lite`, and the 7-second gap between calls avoided rate-limit errors.
