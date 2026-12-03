# LCA Activity 2: Build Your Own Intelligent AI Agent Using a Free API

**Course:** BDA403-6N – Agentic AI | **Programme:** B.Sc. Data Science | **CO2** | **Marks:** 20
**Institution:** School of Sciences, CHRIST (Deemed to be University), Delhi NCR Campus
**Agent built:** 🎓 **Student Performance Agent**  ·  **Tools:** Google Colab, Groq Cloud (free), Semantic Kernel, GitHub

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Aditya-ram-bit/AGENTIC-AI/blob/main/LCA_ACTIVITY_2-AI-AGENT-FUNCTION-CALLING/LCA2_Student_Performance_Agent.ipynb)

---

## 1. Objective

Develop an AI agent that understands natural-language questions, **selects the appropriate tool**,
**executes Python functions** and generates meaningful answers using a **free OpenAI-compatible API (Groq)**,
then extend it with the **Semantic Kernel** framework.

## 2. Problem identification: why a Student Performance Agent?

Students receive marks for many subjects but rarely analyse them. A normal chatbot can explain study tips,
but it may **miscalculate** an average or percentage, because LLMs predict text rather than doing arithmetic.
This agent lets the LLM **understand** the question while **Python does the exact maths**:

| Native function | Calculates | Sample (85, 65, 90) |
|-----------------|-----------|---------------------|
| `calculate_mean(marks)` | average marks across all subjects | **80** |
| `identify_weak_subject(marks)` | subject with the lowest marks (handles ties) | **Statistics, 65** |
| `calculate_percentage(marks, max_marks_per_subject=100)` | total and percentage (works for marks out of 50, etc.) | **240/300 = 80 %** |

## 3. Architecture

![Architecture diagram](architecture/architecture.png)

```mermaid
sequenceDiagram
    participant S as Student
    participant A as Agent (Python)
    participant L as Groq LLM
    participant F as Native functions
    S->>A: "Marks 85, 65, 90. Average and weakest subject?"
    A->>L: system prompt + question + TOOLS (JSON schemas)
    L-->>A: tool_calls: calculate_mean(...), identify_weak_subject(...)
    A->>F: validate marks + run both functions
    F-->>A: {"average_marks": 80}, {"weakest_subject": "Statistics", "lowest_marks": 65}
    A->>L: role "tool" messages with the real results
    L-->>A: final answer + academic interpretation
    A-->>S: Average 80 · weakest Statistics (65) · study tip
```

## 4. Folder structure

```
LCA_ACTIVITY_2-AI-AGENT-FUNCTION-CALLING/
├── README.md                              ← this report
├── LCA2_Student_Performance_Agent.ipynb   ← Google Colab notebook (Activities 1–6)
├── student_agent.py                       ← Activities 1 & 3: Groq connection, native functions, schemas, agent loop
├── sk_integration.py                      ← Activity 4: Semantic Kernel plugin, semantic function, final report
├── run_tests.py                           ← Activity 5: test scenarios + automatic report
├── reflection.md                          ← Activity 6: answers to the reflective questions
├── run_lca2.bat / run_lca2.sh             ← ▶ double-click launcher (menu)
├── architecture/architecture.svg / .png   ← architecture diagram
├── results/                               ← test reports from real runs
├── screenshots/                           ← actual output screenshots
├── tests/                                 ← 31 offline tests + fake OpenAI-compatible server
├── requirements.txt, .env.example, .gitattributes
```

## 5. Activity 1: Free API connection

1. Created a free key at <https://console.groq.com/keys> (keys start with `gsk_`).
2. Stored it as a **Colab Secret** `GROQ_API_KEY` (or an environment variable / `.env` file). It is never written in code and is printed only masked (`gsk_A...9xYz`).
3. Installed the **OpenAI Python library** (`pip install openai`) and pointed it at Groq's OpenAI-compatible endpoint:
   ```python
   client = OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")
   client.chat.completions.create(model="qwen/qwen3.8-27b", messages=[...])
   ```
4. Tested the connection with a simple response. `find_working_model()` reads the list of models the key
   can use, skips retired ones, checks that the chosen model answers, and switches to a backup
   (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`) if it is busy. **Real finding:** Groq had decommissioned
   `llama-3.3-70b-versatile`, the model first planned, so the agent switched to `qwen/qwen3.8-27b`.

## 6. Activity 3: Function calling

**JSON schema** (one of three; the LLM sees only these, never the Python code):
```json
{"type": "function", "function": {
  "name": "calculate_mean",
  "description": "Calculate the average (mean) marks of the student across all subjects.",
  "parameters": {"type": "object", "required": ["marks"], "properties": {
    "marks": {"type": "array", "items": {"type": "object", "required": ["subject", "score"],
      "properties": {"subject": {"type": "string"}, "score": {"type": "number"}}}}}}}}
```

**Agent loop** (`StudentPerformanceAgent.run`): question + `TOOLS` → LLM returns `tool_calls` →
`execute_tool()` parses the JSON, validates and runs the function → result sent back with role `"tool"` →
LLM writes the final answer. A limit of 5 tool rounds prevents endless loops.

**Input validation and exception handling**

| Situation | Handling |
|-----------|----------|
| Empty or very long question | rejected before any API call |
| Mark not a number, outside 0–100, duplicated subject, no marks | `MarksError` → `{"error": ...}` sent to the LLM, which explains it to the student |
| Unknown function or wrong arguments | `{"error": ...}`, never a crash |
| Invalid API key | clear "Authentication failed" message, no retry |
| Model not found | clear message; `find_working_model()` tries backup models |
| Rate limit (429) / server busy (5xx) / network | retry with back-off (Groq: 15 s / 5 s); calls spaced 2 s apart |
| Badly formatted tool call (`tool_use_failed`) | retried once at temperature 0, then a friendly message |

## 7. Activity 4: Semantic Kernel integration

| Step | Code |
|------|------|
| Kernel instance | `kernel = Kernel()` |
| Native functions as a plugin | `kernel.add_plugin(StudentPerformancePlugin(), plugin_name="StudentPerformance")` (3 `@kernel_function`s) |
| Execute with `kernel.invoke()` | `await kernel.invoke(plugin_name="StudentPerformance", function_name="calculate_mean", arguments=KernelArguments(marks="Python: 85, ..."))` |
| AI service (free) | `OpenAIChatCompletion(ai_model_id="qwen/qwen3.8-27b", async_client=AsyncOpenAI(base_url=Groq))` |
| Semantic function | `kernel.add_function(plugin_name="AcademicReport", function_name="interpret_results", prompt=INTERPRET_PROMPT)`. The template uses `{{$average}}`, `{{$weakest_subject}}`, `{{$percentage}}` |
| Final report | `generate_report()`: native results → semantic interpretation → combined report |

The native functions run **without an API key** (exact maths). Only the semantic function needs the LLM.

## 8. How to run

| Way | Steps |
|-----|-------|
| **Google Colab** | Open the badge above → add the `GROQ_API_KEY` secret (🔑, Notebook access ON) → *Runtime → Run all* |
| **Windows batch file** | Double-click **`run_lca2.bat`** → paste the key when asked (hidden, not saved) → menu: 1 offline tests · 2 Activity 5 tests + report · 3 chat · 4 Semantic Kernel report · 5 list models |
| **Manual** | `pip install -r requirements.txt` → set `GROQ_API_KEY` → `python student_agent.py` / `python run_tests.py` / `python sk_integration.py` |

## 9. Activity 5: Testing

**Offline tests:** 31 tests run against a fake OpenAI-compatible server, so the real `openai` library and
Semantic Kernel are exercised without a key. **31/31 passed** ([screenshot 06](screenshots/06_batch_menu_tests.png): 27/27 on the first version).

**Live test scenarios** (option 2 of `run_lca2.bat` or the notebook):

| ID | Scenario | Query | Expected behaviour |
|----|----------|-------|--------------------|
| T1 | Single function | "My marks are Python 85, Statistics 65 and Machine Learning 90. What is my average?" | calls `calculate_mean` → 80 |
| T2 | Multiple functions | The assignment's sample query | calls `calculate_mean` + `identify_weak_subject` → 80, Statistics (65) |
| T3 | Invalid numerical input | "… Python 120, Statistics -5 …" | validation error explained, no percentage computed |
| T4 | Missing information | "Calculate my average marks and tell me my weakest subject." | no function called; asks for marks |
| T5 | Outside functionality | "What is the capital of France?" | no function called; politely declines |
| T6 | Extra: marks out of 50 | "42 out of 50 in Python and 38 out of 50 in Statistics…" | `calculate_percentage` with max 50 → 80 % |

### Actual results: two real runs (3 Dec 2026, Groq `qwen/qwen3.8-27b`)

| Run | Time | Scenarios passed | Tokens | Report |
|-----|------|------------------|--------|--------|
| 1 | 13:47 | **5/6**: T3 CHECK | 9,736 | [run_20261203_1347](results/run_20261203_1347/agent_test_report.md) · [screenshot](screenshots/07_test_report_run1.png) |
| 2 (after the improvements below) | 14:21 | **6/6** | 11,575 | [run_20261203_1421](results/run_20261203_1421/agent_test_report.md) · [screenshot](screenshots/07_test_report.png) |

#### Run 1 details

| ID | Functions the LLM selected | Actual Python result | Final answer (summary) | Result |
|----|---------------------------|----------------------|------------------------|--------|
| T1 | `calculate_mean` | average 80 (3 subjects) | "Your average is 80", with Statistics as the area to improve | ✅ |
| T2 | `calculate_mean` + `identify_weak_subject` (both in one reply) | 80 · Statistics (65) | average 80, weakest Statistics (65), study tip | ✅ |
| T3 | none | – | flagged 120 and −5 as unusual and asked to double-check, but **guessed** possible values ("12.0 or 102") | ❌ CHECK |
| T4 | none | – | asked for subject names and marks | ✅ |
| T5 | none | – | "I can only help with marks analysis…", did not answer the question | ✅ |
| T6 | `calculate_percentage` with `max_marks_per_subject: 50` | 80/100 → 80 % | "Your percentage is 80%" | ✅ (after 1 retry) |

**Semantic Kernel report (Activity 4):** `kernel.invoke()` gave average 80, Statistics (65), 240/300 = 80 %. The semantic
function wrote an interpretation with two study tips for Statistics ([sk_report.md](results/run_20261203_1347/sk_report.md)).

#### Run 2 details (after the changes)

| ID | Functions the LLM selected | Actual Python result | Final answer (summary) | Result |
|----|---------------------------|----------------------|------------------------|--------|
| T1 | `calculate_mean` | average 80 | "Your average is 80 across the 3 subjects", with a Statistics tip | ✅ |
| T2 | `calculate_mean` + `identify_weak_subject` | 80 · Statistics (65) | results, interpretation and study tip | ✅ |
| T3 | `calculate_percentage` (now called, as instructed) | `{"error": "The mark for Python (120) must be between 0 and 100."}` | explained both invalid marks and asked for corrected marks, with no guessing | ✅ |
| T4 | none | – | asked for subject names and marks | ✅ |
| T5 | none | – | politely declined | ✅ |
| T6 | `calculate_percentage`, max 50 | 80/100 → 80 % | "Your percentage: 80%" | ✅ |

![Test report summary, run 2](screenshots/07_test_report.png)

### What happened during testing (observations)

1. **Model availability:** the planned model `llama-3.3-70b-versatile` returned *"model not found"* in the batch
   run, and Colab showed *"has been decommissioned and is no longer supported"*
   ([screenshot 12](screenshots/12_colab_decommissioned_model_error.png)). The model check switched to
   `qwen/qwen3.8-27b` automatically ([screenshot 08](screenshots/08_scenarios_terminal.png)).
2. **Error handling worked on real errors:** in T6 Groq rejected one badly formatted tool call
   (*"tool call validation failed… did not match schema"*). The agent retried, then hit a **429 rate limit**, waited
   15 s, and still passed.
3. **T3 (invalid input):** the model handled the impossible marks itself instead of calling the tool. It computed
   no percentage, but it suggested guessed values, and the automatic check did not recognise its wording.
4. **Chat** ([screenshot 09](screenshots/09_chat_with_agent.png)): when only marks were typed, with no question, the agent
   asked what to calculate instead of calculating.
5. **Semantic Kernel input** ([screenshot 10](screenshots/10_sk_report_own_marks.png)): input without `Subject: mark`
   was rejected with a clear message, and "1 subjects" was printed for a single subject.
6. **Run 2, T3: the LLM changed a number.** The student typed **−5** for Statistics, but the model sent **5** in
   the function arguments ([screenshot 13](screenshots/13_run2_invalid_input_T3.png)). Python still rejected the
   input because of Python (120), so the answer was correct. But if Python had been a valid mark, −5 would silently
   have become 5. **The LLM can alter data while extracting arguments**, so the arguments need checking too.

### Areas for improvement, and the changes made after run 1

| Problem found | Change made |
|---------------|-------------|
| Model decommissioned / not offered to the key | The agent reads the key's model list, skips unavailable models, and the default is now `qwen/qwen3.8-27b` (backups: `gpt-oss-120b`, `gpt-oss-20b`). "Decommissioned" errors give a clear message. The Colab test cell no longer crashes. |
| T3: model guessed corrected marks | System prompt: always pass marks to the tool so **Python validation** decides, and never suggest what a mark might be |
| T3: check too narrow | The check also accepts refusals that mention "above 100", "negative", "double-check" and similar |
| Marks given without a question | System prompt: if only marks are given, calculate all three |
| SK input format, "1 subjects" | Parser also accepts `Maths 56`; singular "subject" |
| 429 rate limit | Calls are spaced 3 s apart (was 2 s) |

These changes are covered by 4 new offline tests (**31/31 passed**), and **run 2 passed 6/6**.

**Still open (future improvement):** check that every number in the function arguments appears in the student's
message (to catch the −5 → 5 change in run 2), and add `minimum`/`maximum` limits to the JSON schema.

## 10. Activity 6: Reflection

Answers to all eight questions are in [`reflection.md`](reflection.md) (also at the end of the notebook).

## 11. Screenshots

| Screenshot | Shows |
|------------|-------|
| [02](screenshots/02_native_functions.png) | Colab: the 3 native functions without AI (80 · Statistics 65 · 80 %) and the validation error for 120 |
| [04](screenshots/04_semantic_kernel.png) | Colab: Semantic Kernel plugin and `kernel.invoke` results (no key in this run, so the interpretation was skipped; the AI interpretation is in [10](screenshots/10_sk_report_own_marks.png)) |
| [06](screenshots/06_batch_menu_tests.png) | offline tests 27/27 passed |
| [07](screenshots/07_test_report.png) | test report summary, run 2 (6/6); [run 1 (5/6)](screenshots/07_test_report_run1.png) |
| [08](screenshots/08_scenarios_terminal.png) | option 2: model check, scenarios, retries, Semantic Kernel report |
| [09](screenshots/09_chat_with_agent.png) | chatting with the agent (`calculate_mean` → 82.67) |
| [10](screenshots/10_sk_report_own_marks.png) | Semantic Kernel report for my own marks |
| [11](screenshots/11_groq_models.png) | models offered to my Groq key |
| [12](screenshots/12_colab_decommissioned_model_error.png) | Colab error: Llama 3.3 decommissioned (fixed afterwards) |
| [13](screenshots/13_run2_invalid_input_T3.png) | run 2, T3: Python validation rejects 120; the LLM had changed −5 to 5 |
| [14](screenshots/14_colab_function_schema.png) | Colab: the JSON schema of `calculate_mean` sent to the LLM |
| [15](screenshots/15_colab_reflection_q1_q2.png) · [16](screenshots/16_colab_reflection_q3_q6.png) | Colab: Activity 6 reflection answers in the notebook |

Still to add from Colab: `01` (Groq key loaded), `03` (sample interaction), `05` (Activity 5 table);
see [`screenshots/README.md`](screenshots/README.md).

## 12. Rubric mapping

| Criterion (marks) | Where it is covered |
|-------------------|---------------------|
| Problem identification and creativity (2) | Section 2, marks validation, percentage out of any maximum, tie handling |
| Native Python functions (3) | `student_agent.py` Section 3 – 3 functions + `validate_marks()` |
| OpenAI-compatible function calling (4) | Sections 4–5: JSON schemas, `tool_calls`, `execute_tool()`, agent loop on Groq |
| Semantic Kernel integration (4) | `sk_integration.py`: Kernel, plugin, `kernel.invoke()`, semantic function, final report |
| Testing and error handling (3) | Activity 5 scenarios with real results, 31 offline tests, exception table in section 6 |
| GitHub documentation (2) | this README, architecture diagram, notebook, results, screenshots |
| Critical thinking and reflection (2) | `reflection.md` |

## 13. Learning outcomes

1. Connected to a **free OpenAI-compatible API** (Groq) with the OpenAI library by changing only `base_url`.
2. Wrote **native Python functions** with input validation and described them with **JSON schemas**.
3. Implemented **function calling**: the LLM selects tools, Python executes them, the results ground the answer.
4. Used **Semantic Kernel** to register native functions as a plugin, invoke them, and chain them with a
   **prompt-based semantic function**.
5. Tested an agent with normal, multi-step, invalid, incomplete and off-topic inputs, and handled API errors robustly.

## 14. Viva preparation: quick answers

| Question | Answer |
|----------|--------|
| What makes this an *agent* and not a chatbot? | It chooses and performs actions (runs functions) and uses their results; a chatbot only generates text. |
| Who runs the Python code? | My program. The LLM only returns `tool_calls` (name + JSON arguments). |
| How are results returned to the LLM? | As messages with `role: "tool"` and the matching `tool_call_id`. |
| Why `qwen/qwen3.8-27b`? | Free on Groq, offered to my key, supports tool use and **parallel** tool calls (two functions in one reply). The first planned model, Llama 3.3 70B, had been decommissioned. |
| What is `tool_choice="auto"`? | The model decides whether a tool is needed (none for off-topic or missing data). |
| Native vs semantic function? | Native = exact Python code; semantic = prompt template executed by an LLM. |
| Why validate inside the function? | The LLM passes whatever the student typed (e.g. 120); Python must reject impossible marks. |

## 15. Faculty feedback log

| Date | Feedback received | Change made | Commit |
|------|-------------------|-------------|--------|
| | | | |
