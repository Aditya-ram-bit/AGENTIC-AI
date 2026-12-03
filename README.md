# Lab 2: OpenAI API Integration with Python for Chat Completions

**Course:** BDA403-6N – Agentic AI | **Programme:** B.Sc. Data Science
**Unit:** Introduction to AI Agents and Large Language Models
**Institution:** School of Sciences, CHRIST (Deemed to be University), Delhi NCR Campus
**Assistant:** 🎓 **StudyBuddy – Exam Prep Assistant** (the Lab 1 persona, now built in Python)

> **Previous lab:** StudyBuddy was first designed as a Custom GPT in
> [LAB_1-AGENTIC-AI](https://github.com/Aditya-ram-bit/LAB_1-AGENTIC-AI).

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Aditya-ram-bit/LAB_2-AGENTIC-AI/blob/main/Lab2_StudyBuddy_Chat_Completions.ipynb)

---

## 1. Objective

Implement an AI assistant in Python using the OpenAI **Chat Completions API**, with secure
API-key handling, single-turn and multi-turn conversations, conversational memory and
exception handling, then test and document it.

**API used:** the official `openai` Python library and the **Chat Completions API**
(`client.chat.completions.create`). It runs on **Google Gemini's free tier** by default, through
Gemini's OpenAI-compatible endpoint (`https://generativelanguage.googleapis.com/v1beta/openai/`), so
only the `base_url` and the key differ from OpenAI. An OpenAI key (`sk-...`) also works and switches to
OpenAI `gpt-4o-mini` automatically.

## 2. Folder structure

```
LAB_2-AGENTIC-AI/
├── README.md                                  ← this report
├── .gitignore                                 ← keeps .env / keys out of GitHub
├── run_lab2.bat                               ← ▶ double-click (Windows): menu for tests / live report / chat
├── run_lab2.sh                                ← same for macOS / Linux
├── run_live_tests.py                          ← runs all live tests and writes results/lab2_test_report.md
├── Lab2_StudyBuddy_Chat_Completions.ipynb     ← main Google Colab notebook (step by step)
├── studybuddy_chat.py                         ← same code as a reusable module + command-line app
├── requirements.txt                           ← Python packages
├── .env.example                               ← template for local environment variables (no real key)
├── test_results.md                            ← test queries, expected vs observed results
├── results/                                   ← live test report created by option 2 of the batch file
├── tests/
│   ├── test_studybuddy_chat.py                ← 30 offline unit tests (fake API client)
│   └── test_live_tests.py                     ← offline check of the live-test script
└── screenshots/
    └── README.md                              ← list of required screenshots
```

## 3. Architecture

```
            ┌──────────────────────────── StudyBuddyChat ─────────────────────────────┐
 user  ──►  │ validate input ─► ConversationMemory (system prompt + last N turns)     │
 question   │                         │                                                │
            │                         ▼                                                │
            │   _call_api():  client.chat.completions.create(model, messages, ...)    │──► OpenAI API
            │        │  success ─► save reply in memory ─► return reply               │◄── response
            │        │  temporary error ─► retry after 1 s, 2 s, 4 s                   │
            │        └─ permanent error ─► remove question from memory, friendly msg  │
            └──────────────────────────────────────────────────────────────────────────┘
```

**Message roles used by the Chat Completions API**

| Role | Purpose in StudyBuddy |
|------|-----------------------|
| `system` | Persona and rules (friendly tutor, formats, academic integrity, scope) |
| `user` | The student's question |
| `assistant` | Earlier replies, re-sent so the model "remembers" the conversation |

## 4. Implementation details

### 4.1 Secure API-key configuration
* **Free key:** <https://aistudio.google.com/apikey> → *Create API key* (Google sign-in, no card).
* **Google Colab Secrets:** 🔑 icon → *Add new secret* → name `GEMINI_API_KEY` (or `OPENAI_API_KEY`) →
  turn on *Notebook access*. The code reads it with `google.colab.userdata.get(...)`.
* **Local computer:** environment variable `GEMINI_API_KEY`, a `.env` file (copy `.env.example` → `.env`),
  or paste it when the program asks (hidden input).
* **Troubleshooting (Colab says DEMO MODE):** the secret name must be exactly `GEMINI_API_KEY`
  (`GOOGLE_API_KEY` also works), **Notebook access** must be ON, and Step 7 must be run again after
  changing the secret. Step 7 prints the exact reason and offers a hidden box to paste the key.
* `detect_provider()` chooses OpenAI for keys starting with `sk-` and Gemini otherwise;
  `create_client()` sets the matching `base_url`.
* The key is **never hard-coded**, is printed only in masked form (`sk-pr...9f3a`), and `.env` is listed in `.gitignore`.

### 4.2 Single-turn conversation: `ask_once()`
Sends only `[system, user]`. Every question is independent. The notebook shows that after
"My name is Aditya", a new single-turn call cannot answer "What is my name?".

### 4.3 Multi-turn conversation: `chat()`
Adds each question and answer to memory and sends the recent history every time, so
follow-ups like "Now give me 3 MCQs on what you just explained" work.

### 4.4 Conversational memory: `ConversationMemory`
* The API is **stateless**, so memory = storing messages + re-sending them.
* **Sliding window:** only the last `MAX_HISTORY_TURNS = 10` exchanges are sent. This saves
  tokens (cost) and stays within the context limit. The system prompt is always kept.
* `save()` / `load()` store a conversation as JSON. `reset()` clears it.

### 4.5 Exception handling
| Situation | Handling |
|-----------|----------|
| Empty or very long input | Rejected before calling the API |
| `AuthenticationError` (bad key) | Clear message, no retry |
| `NotFoundError` (wrong model) | Clear message, no retry |
| `BadRequestError` | Clear message, no retry |
| `BadRequestError` "API key not valid" (how Gemini reports a wrong key) | Same message as `AuthenticationError`, no retry |
| `RateLimitError` → `insufficient_quota` | "No credit left" message, no retry |
| `RateLimitError`, `APITimeoutError`, `APIConnectionError`, `InternalServerError` | Retry up to 3 times with exponential back-off (1 s, 2 s) |
| Any failed call in `chat()` | The unanswered question is removed from memory |
| `Ctrl+C` in the command-line app | Exits politely |

### 4.6 Configuration
`PROVIDER_SETTINGS`: Gemini `gemini-3.8-flash` (free; override with `GEMINI_MODEL`) or OpenAI `gpt-4o-mini` (override with `OPENAI_MODEL`), `TEMPERATURE = 0.5`,
`MAX_COMPLETION_TOKENS = 600`, `REQUEST_TIMEOUT = 30 s`. Total token usage is tracked in `bot.total_tokens`.

## 5. Execution procedure

### Option A: Google Colab (recommended)
1. Click the **Open in Colab** badge above, or in Colab choose *File → Open notebook → GitHub* and
   paste `https://github.com/Aditya-ram-bit/LAB_2-AGENTIC-AI`. Tick *Include private repos* if the repo is private.
2. Add the `GEMINI_API_KEY` secret (🔑 icon) and enable *Notebook access*.
3. *Runtime → Run all*. The last cell starts an interactive chat; type `exit` to stop.
4. *File → Save a copy in GitHub* (or *Download → .ipynb* and upload it here) so the notebook is saved **with outputs**.

### Option B: Batch file (Windows double-click)

Double-click **`run_lab2.bat`** (macOS/Linux: `./run_lab2.sh`). On the first run it creates a
private virtual environment and installs the packages, then shows a menu:

| Option | What it does | API key? |
|--------|--------------|----------|
| 1 | Runs all unit tests with `pytest` | No |
| 2 | Runs every live test (single-turn, multi-turn memory, 5 error tests, 7 queries), writes `results/lab2_test_report.md` + `.html` with automatic PASS/FAIL checks, and opens it in the browser | Yes |
| 3 | Starts the interactive StudyBuddy chat (`/help` for commands) | Yes (or demo mode) |
| 4 | Lists the chat models your key can use (marks the one in use) | Yes |

If no `GEMINI_API_KEY`/`OPENAI_API_KEY` is set, the program asks for it with **hidden input** and does not save it.
Optionally copy `.env.example` to `.env` and put the key there so you aren't asked each time.
A full live run makes about 25 API calls: **free** on Gemini's free tier, about 3–4 minutes because calls are
spaced 7 s apart to stay under the free per-minute limit (with OpenAI: well under 5 US cents).

### Option C: Local computer, manual commands
```bash
git clone https://github.com/Aditya-ram-bit/LAB_2-AGENTIC-AI.git
cd LAB_2-AGENTIC-AI
pip install -r requirements.txt
cp .env.example .env            # then put your real key inside .env (never commit it)
python studybuddy_chat.py       # interactive app: /help /history /reset /save /tokens /exit
python run_live_tests.py        # live tests + report (needs key)
python -m pytest -v             # run the 31 offline tests (no key needed)
```

> Without a key, the app starts in **DEMO MODE** so the program flow can be shown. Demo replies
> are clearly marked `[DEMO MODE]` and are **not** AI answers.

## 6. Testing and results

* **Unit tests (offline):** `tests/test_studybuddy_chat.py` uses a fake client to test memory,
  single- vs multi-turn behaviour, the sliding window, save/load, input validation, every error
  path, the Gemini provider and the busy-model fallback; `tests/test_live_tests.py` checks the
  live-test script. **Result: 31/31 passed** (29/29 on the 3 Dec run, before 2 tests were added for the E3 fix).
* **Live tests (real API), 3 Dec 2026:** Gemini free tier, `gemini-3.5-flash-lite`.
  Single-turn ✅, no-memory proof ✅, multi-turn memory (name, subject, day recalled) ✅, 7 batch queries ✅.
  Run 1 passed **9/10** automatic checks: the invalid-key test (E3) was reported as "bad request"
  because Gemini puts the reason inside the error body. After fixing that, **run 2 passed 10/10**.
  Latest replies: [`results/lab2_test_report.md`](results/lab2_test_report.md) · both runs and the summary:
  [`test_results.md`](test_results.md).
* **Google Colab:** key read from Colab Secrets (masked in the output), batch table and interactive
  chat with memory. See section B5 of [`test_results.md`](test_results.md).

![Lab 2 live test report – run 2, 10/10](screenshots/08_live_report.png)

## 7. Screenshots

See [`screenshots/README.md`](screenshots/README.md) for the full list.

**Batch file run (3 Dec 2026):**
[interactive chat](screenshots/06_interactive_chat.png) •
[unit tests 29/29](screenshots/07_unit_tests_passed.png) •
[live test report run 2, 10/10](screenshots/08_live_report.png) •
[live tests in the terminal](screenshots/09_live_tests_terminal.png)

**Batch file run, continued:**
[live test report run 1, 9/10](screenshots/08_live_report_run1.png)

**Google Colab run:**
[API key loaded from Colab Secrets](screenshots/01_api_key_loaded.png) •
[batch results table](screenshots/05_batch_results_table.png) •
[batch replies](screenshots/05b_batch_replies.png) •
[interactive chat with memory](screenshots/10_colab_interactive_chat.png)

## 8. Learning outcomes

1. Call an LLM from Python with `client.chat.completions.create()` using system/user/assistant roles.
2. Keep secrets safe with Colab Secrets, environment variables and `.gitignore`.
3. Understand that the API is stateless, and build memory by re-sending conversation history.
4. Control cost and context with a sliding window and token tracking.
5. Write robust code: input validation, specific exception handling, retry with exponential back-off.
6. Test an AI application with both offline unit tests and live queries, and document the results.

## 9. Viva preparation: quick answers

| Question | Answer |
|----------|--------|
| What does `chat.completions.create()` need? | `model` and a list of `messages` (each with `role` and `content`); optional `temperature`, `max_completion_tokens`. |
| Where is the reply? | `response.choices[0].message.content`; token counts are in `response.usage`. |
| How does memory work if the API is stateless? | We store all messages in a list and send the recent ones with every request. |
| Why a sliding window? | Every resent message costs tokens and the model has a context limit. |
| Single-turn vs multi-turn? | Single-turn sends only system + current question; multi-turn also sends previous turns. |
| Why Gemini if the lab says OpenAI API? | Gemini offers an OpenAI-compatible endpoint, so the same `openai` library and Chat Completions code work; only `base_url` and key change, and Gemini has a free tier. An OpenAI key works without code changes. |
| Why wait 7 s between calls? | Free tiers allow only a few requests per minute; spacing the calls avoids `RateLimitError`. |
| Why not put the key in the code? | Anyone who sees the code/GitHub could use your credit; GitHub also scans and revokes leaked keys. |
| Which errors are retried? Why? | Rate limit, timeout, connection and server errors are temporary, so a retry can succeed. Bad key or wrong model will fail every time. |
| What is exponential back-off? | Waiting longer after each failure (1 s, 2 s, 4 s) so the server isn't flooded. |
| What does temperature do? | Controls randomness: low = consistent answers, high = more creative answers. |
| Why remove the question from memory after an error? | So history doesn't contain a question without an answer, which could confuse the model on the next turn. |

## 10. Faculty feedback log

| Date | Feedback received | Change made | Commit |
|------|-------------------|-------------|--------|
| | | | |
