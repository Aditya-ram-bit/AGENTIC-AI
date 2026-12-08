# Lab 5: AutoGen Multi-Agent System with Group Chat: Media Forensics & Deepfake Investigation Squad

| | |
|---|---|
| **Student name** | **Aditya Ram** |
| **Registration number** | **24215202** |
| **Class / course** | 6BDA · BDA403-6N Agentic AI · B.Sc. Data Science, CHRIST (Deemed to be University), Delhi NCR |
| **Lab** | Lab 5: Building an AutoGen Multi-Agent System with Group Chat Collaboration |
| **Application** | **Media Forensics & Deepfake Investigation Squad** (own idea, based on the "Data Analysis System" pattern) |
| **Framework** | Microsoft **AutoGen** 0.7 (`autogen-agentchat`, `autogen-ext[openai]`) |
| **LLM service** | **Free**: Groq free tier (default), or Gemini free tier, or a **local** model with Ollama |
| **Agents** | 5: Case Coordinator, Media Forensic Analyst, Provenance & OSINT Investigator, Verification Reviewer, Lead Investigator |

---

## 1. Problem statement

Fake and misleading media spread faster than people can check them: an old flood photo re-shared as "today",
a shark pasted onto a highway, an AI-generated "building collapse", a cloned CEO voice asking for an urgent
payment. Checking one item properly needs several skills: examining the file itself, tracing where it came from,
questioning the conclusion, and writing a clear verdict. One chatbot doing all of this tends to guess.

This lab builds a **team of AI agents**, each with one role, that work together in an **AutoGen group chat** like
a newsroom verification desk. The agents never guess facts: they call **real Python forensic tools** (metadata,
error level analysis, reverse image search, evidence scoring) and reason about the measured results. A skeptical
reviewer can send work back for refinement before the lead investigator writes the final, consolidated report.

## 2. Objectives

1. Install and configure AutoGen with a **free** LLM service (Groq / Gemini) or a local model (Ollama).
2. Create **5 agents** with distinct personas, responsibilities, system instructions and tools.
3. Connect them in a **group chat** (`SelectorGroupChat`) with clear speaker rules and a feedback loop.
4. Stop the conversation with **termination conditions** and **maximum limits** (keyword, message count, timeout).
5. Produce **one consolidated response** (the case report) from the collaboration.
6. Handle errors: invalid input, tool errors, API errors (bad key, rate limit, unavailable model).
7. Test 5+ scenarios, record the **actual** messages and evaluate the communication between agents.

## 3. The squad: agents, personas and responsibilities

Full system instructions: **[AGENT_PERSONAS.md](AGENT_PERSONAS.md)** (generated from [`squad.py`](squad.py)).

| # | Agent (`name`) | Persona | Responsibility | Tools |
|---|---|---|---|---|
| 1 | Case Coordinator (`case_coordinator`) | Desk editor who takes the request | Checks the request is complete, loads the case file, briefs the team; if evidence is missing it asks for it and closes the case | `get_case_file`, `list_cases` |
| 2 | Media Forensic Analyst (`forensic_analyst`) | Lab technician: "the file itself, not the story" | Examines the media: metadata, error level analysis, audio deepfake detector report | `extract_metadata`, `error_level_analysis`, `analyze_audio_video` |
| 3 | Provenance & OSINT Investigator (`provenance_investigator`) | Open-source researcher | Where did it come from? Earlier copies, dates, the posting account, the context | `reverse_image_search`, `get_case_file` |
| 4 | Verification Reviewer (`verification_reviewer`) | The squad's skeptic | Compares the team's findings with an independent evidence score; replies **APPROVED** or **REVISE: <agent> - <request>** | `compute_evidence_score` |
| 5 | Lead Investigator (`lead_investigator`) | Report writer | Writes the final consolidated report (verdict, confidence, evidence, actions, public note) and ends with **CASE CLOSED** | none |

## 4. Architecture

![Architecture](architecture/architecture.png)

```mermaid
sequenceDiagram
    actor U as User
    participant C as Case Coordinator
    participant F as Forensic Analyst
    participant P as Provenance Investigator
    participant R as Verification Reviewer
    participant L as Lead Investigator
    U->>C: "Investigate case_002"
    C->>C: get_case_file()
    C->>F: brief: claim, media, what to check
    F->>F: extract_metadata(), error_level_analysis()
    F->>P: findings with numbers
    P->>P: reverse_image_search()
    P->>R: timeline and origin
    R->>R: compute_evidence_score()
    alt something missing
        R->>F: REVISE: forensic_analyst - ...
        F->>R: refined answer
    end
    R->>L: APPROVED + score + verdict
    L->>U: CASE REPORT ... CASE CLOSED
```

## 5. How the group chat works

* **Team type:** AutoGen `SelectorGroupChat`. All agents share one conversation: each sees the messages of the others
  (tool calls and raw tool results stay inside the agent that made them, which saves tokens).
* **Who speaks next:** `select_next_speaker()` in [`squad.py`](squad.py), plain Python rules, so the order is
  predictable and no extra LLM call is spent on choosing:
  coordinator → forensic analyst → provenance investigator → reviewer → (**REVISE** → the named analyst → reviewer,
  at most 2 times) → lead investigator. If the coordinator closes the case (missing information), the chat ends.
* **Tool use:** each agent is an `AssistantAgent` with its own tools, `reflect_on_tool_use=True` (it explains the
  tool results in its own message) and `max_tool_iterations=3`.
* **Termination (whichever comes first):**
  `TextMentionTermination("CASE CLOSED", sources=[lead, coordinator])` | `MaxMessageTermination(16)` |
  `TimeoutTermination(300 s)`. This prevents endless loops and unnecessary API use.
* **Consolidated response:** the lead investigator's report. If a limit stops the chat first, the program still
  builds an **AUTO-SUMMARY** from the agents' messages and the independent evidence score, so the user always gets an answer.
* **Strict review mode** (`--strict`, used in test T3): the reviewer must ask for at least one improvement in its
  first review, to demonstrate feedback and refinement.

## 6. Evidence and forensic tools (real measurements)

The 4 sample cases in [`data/cases/`](data/cases/) are **synthetic** (drawn with Pillow by
[`data/make_evidence.py`](data/make_evidence.py)) and all names are **fictional**, but they contain **real forensic
traces** that the tools really measure. [`data/archive/`](data/archive/) plays the role of a reverse-image-search index.

| Case | Claim | What the tools measure | Tool verdict |
|------|-------|------------------------|--------------|
| `case_001` | "Harbourcity flooded TODAY" | EXIF says Canon, taken 2015-12-02; 95.3% match with a 2015 newspaper archive photo; ELA even | AUTHENTIC MEDIA, MISLEADING CONTEXT (55/100) |
| `case_002` | "Shark on the highway after the cyclone" | Saved by Photoshop 25.0; **ELA hotspot 14.9×** in the lower-middle (the pasted shark); 83.6% match with a 2019 stock photo without the shark | MANIPULATED / EDITED (100/100) |
| `case_003` | "Building collapsed this morning" | PNG contains **Stable Diffusion generation parameters** (prompt, sampler, seed, SDXL); no camera data | AI-GENERATED (55/100) |
| `case_004` | CEO voice note: "transfer 48 lakh, urgent, confidential" | Detector: synthetic speech 0.91 (simulated values supplied with the case); pressure phrases; CEO was on a flight | SYNTHETIC VOICE (DEEPFAKE AUDIO) (55/100) |

Tools ([`forensic_tools.py`](forensic_tools.py)); every tool returns JSON and returns `{"error": ...}` instead of crashing:

| Tool | Technique |
|------|-----------|
| `extract_metadata` | EXIF (camera, capture date, software) and PNG text chunks; red flags compared with the claimed date |
| `error_level_analysis` | **ELA**: re-save the JPEG at quality 90, compare pixel by pixel in a 16×16 grid; an area 4× above the median = different compression history (pasted/edited). Saves an ELA map. |
| `reverse_image_search` | **Perceptual hash** (dHash, 256 bits) against the archive: ≥ 93% = near-identical copy, 80–93% = same scene with changes |
| `analyze_audio_video` | The detector report and transcript of audio/video evidence + pressure phrases |
| `compute_evidence_score` | Rule-based score (0–100), verdict and confidence computed by **Python from the raw tool outputs**, not from what the LLM wrote |

![ELA maps](screenshots/03_ela_maps_case_002_vs_case_001.png)

Measurements of all cases: [`outputs/evidence_measurements.md`](outputs/evidence_measurements.md).
You can also investigate **your own image** (`--image photo.jpg --claim "..."`).

## 7. Error handling

| Situation | What happens |
|-----------|--------------|
| Empty request, request over 2,000 characters, unknown case id (`case_099`) | Rejected **before any API call** (0 tokens), with the list of real cases |
| Request with no case or evidence ("Is this video fake?") | The coordinator asks for what is missing and closes: `NEED MORE INFORMATION. CASE CLOSED` |
| A tool gets a wrong case id or a broken/missing file | The tool returns `{"error": ...}`; the agent reports it; the chat continues |
| PNG image in ELA | Skipped with a reason (ELA only works on JPEG) |
| No API key | Clear setup message (where to get a free key, or use Ollama) |
| Invalid key (401), rate limit (429), model not available, no connection | One clear sentence; the run ends as `failed` with an AUTO-SUMMARY; the log is still saved |
| Free-tier limits | Calls are spaced (2.5 s on Groq), retried up to 4 times, tool output is compact JSON, 20 s between test scenarios |
| Model writes `<think>...</think>` reasoning | Removed before other agents see it |
| Endless discussion | Max 2 review rounds, `MaxMessageTermination(16)`, `TimeoutTermination(300 s)` |

## 8. Installation, configuration and execution

**Requirements:** Python 3.10+, internet, and a **free** API key (or Ollama).

### Configuration: the API key (never in the code, never on GitHub)
1. Get a free Groq key: https://console.groq.com/keys (or a free Gemini key: https://aistudio.google.com/apikey).
2. Copy `.env.example` to `.env` and paste the key: `GROQ_API_KEY=gsk_...` (Gemini: `GEMINI_API_KEY=...` and
   `LLM_PROVIDER=gemini`). `.env` is in `.gitignore`, so it is never uploaded.
3. Optional: choose a model with `GROQ_MODEL=...`. Without it, the program picks the first available of
   `qwen/qwen3.8-27b`, `openai/gpt-oss-120b`, `openai/gpt-oss-20b` (`python investigate.py --list-models` shows yours).
4. No key at all: install [Ollama](https://ollama.com), run `ollama pull qwen2.5`, and set `LLM_PROVIDER=ollama`.
5. Google Colab: add the key as a Colab Secret named `GROQ_API_KEY` (Notebook access on); `llm_config.py` reads it.

### Easiest (Windows): double-click [`run_lab5.bat`](run_lab5.bat)
It creates `.venv`, installs [`requirements.txt`](requirements.txt), opens `.env` in Notepad the first time, then shows:
```
  1. Investigate a case             (live group chat of the 5 agents)
  2. Investigate your own image     (drag a .jpg or .png into this window)
  3. Run ALL test scenarios T1-T6   (live, about 10-20 minutes, writes outputs\test_report.md)
  4. Run ONE test scenario          (e.g. T3)
  5. Offline tests                  (no key needed)
  6. Forensic tool results          (no key needed)
  7. Show the models of your key
  8. Exit
```
(macOS/Linux: `bash run_lab5.sh`.)

### Manual
```bash
cd LAB_5-AUTOGEN-DEEPFAKE-INVESTIGATION-SQUAD
python -m venv .venv
.venv\Scripts\activate                       # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python investigate.py case_002               # one investigation, live group chat
python investigate.py --image my.jpg --claim "Photo of today's rally"
python run_tests.py                          # all test scenarios -> outputs/test_report.md + outputs/logs/
python -m pytest -v                          # 30 offline tests (no key)
python investigate.py --evidence             # tool measurements only (no key)
```

## 9. Testing

### Test scenarios (live LLM) ([`run_tests.py`](run_tests.py))

| Test | Scenario (lab requirement) | Request | Expected |
|------|----------------------------|---------|----------|
| T1 | Simple task requiring agent collaboration | case_001: "is this flood photo from today?" | all 5 agents speak; AUTHENTIC MEDIA, MISLEADING CONTEXT |
| T2 | Complex task, multiple interactions | case_002: newsroom wants to air the shark photo; what was edited and where? | several tools per agent; MANIPULATED / EDITED |
| T3 | Feedback and response refinement | case_003 in strict review | reviewer sends REVISE, the analyst refines, then APPROVED; AI-GENERATED |
| T4a/b/c | Invalid or incomplete input | empty request / "Is this video fake?" / case_099 | rejected without API calls / coordinator asks for evidence / rejected with real case list |
| T5 | Termination and final response generation | case_004 with `max_messages=4` | `MaxMessageTermination` stops it; an AUTO-SUMMARY is still produced |
| T6 | Extra: full audio deepfake case | case_004, normal limits | `CASE CLOSED`; SYNTHETIC VOICE; "verify by phone, do not pay" |

**Actual results:** ✏️ *run `run_lab5.bat` → option 3 on your laptop. It writes
[`outputs/test_report.md`](outputs/) (table + final responses) and every group-chat log to [`outputs/logs/`](outputs/logs/).
Then this section gets the real numbers and observations.*

### Offline tests: 30/30 passed ([`outputs/offline_test_results.txt`](outputs/offline_test_results.txt))
[`tests/test_tools.py`](tests/test_tools.py) checks every tool on real files (verdicts, ELA locates the pasted shark,
reverse search dates, error handling, your own image). [`tests/test_squad.py`](tests/test_squad.py) runs the **real
AutoGen team and real tools** with scripted model replies (AutoGen's `ReplayChatCompletionClient`): 5-agent
collaboration, the REVISE loop, speaker rules, the coordinator closing an incomplete request, input rejection,
the message limit with AUTO-SUMMARY, tool errors, API errors (401, 429 from a fake server), `<think>` removal, keys.

## 10. Group chat logs and screenshots

* **Logs:** every run saves `outputs/logs/<name>.md` (readable: who spoke, tool calls, tool results, tokens, final
  response) and `.json`. The test runner names them `T1_case_001.md`, `T2_case_002.md`, ...
* **Screenshots:**

| # | Shows |
|---|-------|
| [01](screenshots/01_forensic_tool_results_all_cases.png) | forensic tool results for all 4 cases (no LLM) |
| [02](screenshots/02_offline_tests_30_passed.png) | 30 offline tests passed |
| [03](screenshots/03_ela_maps_case_002_vs_case_001.png) | ELA maps: the pasted shark vs an unedited photo |
| ✏️ 04+ | live group chat in the terminal (option 1), test report (option 3), a log file: add from your laptop |

## 11. Beyond the minimum requirements

| Required | Done |
|----------|------|
| ≥ 3 agents | **5** agents with distinct personas, instructions and **separate tool sets** |
| group chat | `SelectorGroupChat` with **rule-based speaker selection** and a **reviewer feedback loop** (REVISE → refine → APPROVED) |
| termination + max limits | keyword **and** message limit **and** timeout, max 2 review rounds, AUTO-SUMMARY fallback |
| consolidated response | fixed report format: verdict, confidence + score, evidence by agent, unknowns, actions, public note |
| basic error handling | validation before API calls, tool errors as data, clear API error messages, paced calls and retries |
| 5 test scenarios | **8** (T1–T6, with T4 a/b/c), automatic checks, logs + report; plus **30 offline tests** |
| — | **real forensic tools** (EXIF, ELA with heat maps, perceptual hashing) so agents reason on measurements, not guesses |
| — | an independent **Python evidence score** to catch LLM mistakes (lesson from LCA 2, where the LLM changed −5 to 5) |
| — | investigate **your own image**; Groq, Gemini **or local Ollama**; one-click launcher |

## 12. Ethics and limitations

* The sample media is synthetic and the people and organisations are fictional; no real person is accused of anything.
* The tools are simplified teaching versions: real investigations also use frame-level video analysis, trained
  deepfake detectors, C2PA content credentials and human experts. ELA and metadata **suggest**, they do not prove.
* The audio detector values in case_004 are **simulated** (supplied with the case), not computed from a real recording.
* A verdict from AI agents should be reviewed by a person before it is published or used against anyone.

## 13. Repository structure

```
LAB_5-AUTOGEN-DEEPFAKE-INVESTIGATION-SQUAD/
├── squad.py              # the 5 agents, personas, group chat, speaker rules, termination, run + logs
├── forensic_tools.py     # tools the agents call (metadata, ELA, reverse search, audio, evidence score)
├── llm_config.py         # free LLM configuration (Groq / Gemini / OpenAI / Ollama), key handling, pacing
├── investigate.py        # command-line app (case, request, own image, lists, evidence, personas)
├── run_tests.py          # live test scenarios T1-T6 -> outputs/test_report.md + outputs/logs/
├── AGENT_PERSONAS.md     # personas and system instructions of every agent
├── architecture/         # architecture.svg / .png
├── data/                 # cases (evidence + case.json), archive (reverse-search index), generator
├── outputs/              # evidence measurements, ELA maps, test report, conversation logs
├── screenshots/          # output screenshots
├── tests/                # 30 offline tests (scripted replies, fake server)
├── reflection.md         # reflective learning answers
├── requirements.txt  .env.example  .gitignore  pytest.ini
└── run_lab5.bat / run_lab5.sh
```

## 14. Faculty access and feedback

The faculty (preety@christuniversity.in) is to be added as a collaborator of the AGENTIC-AI repository by the
student. Feedback will be recorded here with the commit that addresses it.

| Date | Feedback | Change made | Commit |
|------|----------|-------------|--------|
| | | | |

---
*AI-assisted learning was used, as the lab permits. I can explain every part of this implementation.*
