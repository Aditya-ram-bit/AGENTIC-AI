"""
A tiny fake of the Groq API (OpenAI-compatible) for the offline tests.

It lets the REAL CrewAI crew run end to end without a key or internet: CrewAI and LiteLLM
send their normal requests, and this server answers like the agents would, based on which
agent is asking (the role is in the system message). Every request is recorded so the
tests can check, for example, that the Skill Gap Advisor really received the analyst's output.

Special keys: gsk_deny -> 401 (invalid key).
"""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ANALYST = """ANALYST-OUTPUT
1. SQL (joins, CTEs, window functions) - tested in the online SQL round. Evidence: "Strong SQL: joins ... window functions".
2. Power BI or Tableau dashboards - weekly sales reports. Evidence: "Build and maintain Power BI dashboards".
3. Python with pandas - cleaning raw data. Evidence: "Clean and explore raw data in Python (pandas)".
4. Statistics and A/B testing - campaign analysis. Evidence: "A/B testing basics".
5. Excel pivot tables and XLOOKUP - quick analysis. Evidence: "pivot tables, XLOOKUP"."""

ADVISOR = """ADVISOR-OUTPUT
| Priority | Skill | What Riya can do now | Gap to close |
|---|---|---|---|
| High | SQL | SELECT, GROUP BY on one table | joins, CTEs, window functions |
| High | Power BI | nothing yet | build a first dashboard |
| Medium | Statistics | mean, median, SD | hypothesis and A/B testing |
| Medium | Python pandas | basics, opened a CSV once | cleaning and EDA |
| Low | Excel | formulas, charts | pivot tables, XLOOKUP |
Summary: SQL and Power BI are the urgent gaps. Excel needs only a short refresh."""

COACH = "```markdown\n# 2-Week Placement Plan for Riya (Data Analyst)\n\n" \
        "| Day | Focus skill | What to learn | Practice task | Free resource | Hours |\n" \
        "|---|---|---|---|---|---|\n" + "\n".join(
            f"| Day {d} | SQL | topic {d} | exercise {d} | free course | 3 |" for d in range(1, 15)) + \
        "\n\n## Mini project\nA retail sales dashboard.\n\n## Final checklist\n- SQL test practice\n```"

REQUESTS: list[dict] = []


def _system(messages) -> str:
    return next((m.get("content") or "" for m in messages if m.get("role") == "system"), "")


def _worker_answer(system: str) -> str:
    if "Job Market Analyst" in system[:60]:
        return ANALYST
    if "Skill Gap Advisor" in system[:60]:
        return ADVISOR
    if "Study Plan Coach" in system[:60]:
        return COACH
    return "OK"


def _manager_reply(messages):
    """The manager first delegates (ReAct text format), then returns the coworker's answer."""
    later = [str(m.get("content") or "") for m in messages if m.get("role") != "system"]
    observed = [t for t in later if "Observation:" in t]
    if observed:
        result = observed[-1].split("Observation:", 1)[1].strip()
        return f"Thought: I now know the final answer\nFinal Answer: {result}"
    task = later[0] if later else ""
    if "day-wise" in task:
        coworker, job = "Study Plan Coach", "Prepare the 14-day plan from the gaps"
    elif "Compare the 5 skills" in task:
        coworker, job = "Skill Gap Advisor", "Compare the skills with Riya's profile"
    else:
        coworker, job = "Job Market Analyst", "Extract the 5 most important skills"
    action = {"task": job, "context": task[:400], "coworker": coworker}
    return ("Thought: This is specialist work, I will delegate it.\n"
            f"Action: delegate_work_to_coworker\nAction Input: {json.dumps(action)}")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep test output clean
        pass

    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _denied(self) -> bool:
        if "gsk_deny" in self.headers.get("Authorization", ""):
            self._send(401, {"error": {"message": "Invalid API Key", "type": "invalid_request_error",
                                       "code": "invalid_api_key"}})
            return True
        return False

    def do_GET(self):  # /models
        if self._denied():
            return
        models = ["llama-3.1-8b-instant", "llama-3.3-70b-versatile", "whisper-large-v3"]
        self._send(200, {"object": "list", "data": [{"id": m, "object": "model"} for m in models]})

    def do_POST(self):  # /chat/completions
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        if self._denied():
            return
        messages = body.get("messages", [])
        system = _system(messages)
        REQUESTS.append({"system": system, "messages": messages, "model": body.get("model")})
        text = _manager_reply(messages) if "Placement Officer" in system[:60] else \
            "Thought: I now can give a great answer\nFinal Answer: " + _worker_answer(system)
        self._send(200, {
            "id": f"chatcmpl-{len(REQUESTS)}", "object": "chat.completion", "created": int(time.time()),
            "model": body.get("model"), "service_tier": "on_demand", "system_fingerprint": "fp_fake",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": text}}],
            "usage": {"prompt_tokens": 300, "completion_tokens": 60, "total_tokens": 360},
        })


def start() -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
