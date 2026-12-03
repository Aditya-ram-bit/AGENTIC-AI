# Activity 6 – Critical Thinking and Reflection

> Answers are based on how this Student Performance Agent is built (`student_agent.py`,
> `sk_integration.py`) and on the test runs in [`results/`](results/README.md).
> ✏️ Read them, change the wording to your own, and add what you noticed in your own runs.

### 1. How does your AI agent differ from a conventional chatbot?
A conventional chatbot only **generates text**: if you ask for an average, it "guesses" the number
from patterns it learned, and it can be wrong. My agent **takes actions**. It decides which Python
function is needed, my code runs that function, and the answer is built from the **real result**.
It works in a loop: understand the question → choose a tool → run it → read the result → answer.
It also follows rules: it asks for missing marks instead of inventing them and refuses off-topic
questions. So its numbers are exact and can be checked.

### 2. How does the LLM identify the appropriate function?
With every request I send the **JSON schemas** of my three functions: their names, descriptions and
parameters. The LLM compares the student's words ("average", "weakest subject", "percentage") with
the descriptions, picks the matching function(s), and fills the parameters by extracting the
subjects and marks from the sentence. It replies with `tool_calls` (function name + JSON
arguments). Clear names and descriptions, the rules in the system prompt and a low temperature
(0.2) help it choose correctly. For "average **and** weakest subject" it chose **two** functions at once.

### 3. Does the LLM execute Python functions directly?
**No.** The LLM never runs code and has no access to my computer. It only sends a structured
*request* (which function, which arguments). My `execute_tool()` function parses the arguments,
validates the marks, runs the Python function, and sends the result back as a message with
role `"tool"`. The LLM then writes the final answer from that result.

### 4. What happens when an incorrect function is selected?
* If the name does not exist or the arguments are wrong, `execute_tool()` does **not crash**. It
  returns `{"error": "..."}` to the LLM, which can then correct itself or explain the problem.
* If the LLM picks a real but **wrong** function (e.g. percentage instead of average), the code
  still runs, but the answer does not match the question. That is why my tests check **which
  functions were called** for each scenario.
* `MAX_TOOL_ROUNDS = 5` stops endless loops of tool calls.
* A real example from my run: in T6 the model first sent arguments that did not match the JSON schema.
  Groq rejected them (`tool call validation failed`), my agent retried, and the second call was correct.
* Ways to reduce wrong choices: clearer descriptions, rules in the system prompt, low temperature
  and automated tests.

### 5. How does Semantic Kernel improve code reusability?
In Semantic Kernel I register my functions **once** as a plugin (`StudentPerformance`). After that
any code, prompt or agent can call them by name with `kernel.invoke(...)`, and the same plugin
could also be offered to an LLM for automatic function calling. The **AI service** is configured
once in the kernel, so I could switch from Groq to another provider without changing the
functions. Prompt templates (`{{$average}}`, `{{$weakest_subject}}`) are reusable for any student's
data. Native and semantic functions are combined in one pipeline instead of separate scripts.

### 6. What is the difference between native and semantic functions?
| Native function | Semantic function |
|-----------------|-------------------|
| Normal Python code (`calculate_mean`) | A prompt template run by an LLM (`interpret_results`) |
| Exact and deterministic: same input, same output | Natural language, can vary between runs |
| No AI and no API key needed | Needs an AI service (Groq) |
| Best for calculations and rules | Best for explanation, summaries and advice |

In my report, the native functions produce the numbers, and the semantic function turns those
numbers into an easy-to-read interpretation with study tips.

### 7. How can your agent be made more reliable?
Already done in this lab:
* input validation (numbers only, 0–100, no duplicates) with clear error messages,
* `{"error": ...}` results instead of crashes, plus a limit on tool rounds,
* retries with back-off for rate limits and busy servers, plus a retry for badly formatted tool calls,
* an automatic check that the model answers before a run, switching to a backup model if it doesn't,
* automated tests for normal, invalid, missing-information and off-topic questions.

Further improvements:
* add `minimum`/`maximum` limits to the JSON schema,
* check that the final answer repeats the tool results exactly,
* check that every number in the function arguments appears in the student's message (in run 2 the
  model turned −5 into 5),
* add few-shot examples to the system prompt,
* log every tool call for review,
* use a larger model for complex multi-step questions.

### 8. What limitations did you observe while using the free API?
* **Rate limits:** free keys allow only a limited number of requests and tokens per minute and per
  day, so the program waits 2 seconds between calls.
* **Busy or changing models:** a model can be temporarily unavailable, and model names change over
  time, so the program checks the model first and has backups.
* **Function-call formatting:** the model sometimes produces a badly formatted tool call
  (`tool_use_failed`), which needs a retry.
* **Run-to-run differences:** answers and sometimes tool choices vary between runs, so the same
  test can pass once and fail later.
* **Privacy:** personal data should not be sent to a free external service.
* **What I saw in my runs (3 Dec 2026):**
  * The planned model `llama-3.3-70b-versatile` had been **decommissioned** by Groq, which crashed my first
    Colab run. My key was offered only a few models (`qwen/qwen3.8-27b`, `gpt-oss-120b`, `gpt-oss-20b`, …).
  * T6 got a "tool call validation failed" error and then a **429 rate limit**. The retries handled both,
    but that test took 21.7 s instead of about 4 s.
  * In T3 the model refused the impossible marks on its own but **guessed** what I "might have meant".
    I changed the system prompt so Python validation decides instead. Run 2 then passed 6/6.
  * In run 2 the model **changed −5 to 5** when it filled the function arguments. Python caught the
    other invalid mark (120), but this shows that an LLM can alter data while extracting it.
