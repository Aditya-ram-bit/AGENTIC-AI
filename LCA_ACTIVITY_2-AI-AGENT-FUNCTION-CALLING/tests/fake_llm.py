"""
A tiny fake OpenAI-compatible server used only by the offline tests.

It imitates an LLM that uses function calling, so the REAL `openai` library and the
REAL Semantic Kernel code can be tested end-to-end without an API key or internet.
Special inputs trigger errors:  key "gsk_invalid" -> 401, model "model-busy" -> 503,
model "model-missing" -> 404, model "model-retired" -> 400 model_decommissioned,
model "model-badtool" -> 400 tool_use_failed (once).
"""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

NUM = r"-?\d+(?:\.\d+)?"


def extract_marks(text: str) -> tuple[list[dict], float | None]:
    """Very small 'understanding' of the test questions."""
    # "42 out of 50 in Python"
    found = re.findall(rf"({NUM})\s*(?:out of|/)\s*({NUM})\s*in\s+([A-Z][A-Za-z ]*?)(?=,| and |\.|$)", text)
    if found:
        return [{"subject": s.strip(), "score": float(m)} for m, _, s in found], float(found[0][1])
    # "marks in A, B and C are 85, 65 and 90"
    m = re.search(rf"in ([A-Z][A-Za-z ,]+?) are ([{NUM[0:0]}\d\-., and]+)", text)
    if m:
        subjects = [s.strip() for s in re.split(r",| and ", m.group(1)) if s.strip()]
        scores = [float(x) for x in re.findall(NUM, m.group(2))]
        if len(subjects) == len(scores):
            return [{"subject": s, "score": v} for s, v in zip(subjects, scores)], None
    # "Python 85, Statistics 65"
    pairs = re.findall(rf"([A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)*)\s*:?\s*({NUM})", text)
    return [{"subject": s, "score": float(v)} for s, v in pairs], None


def plan(messages: list[dict]) -> dict:
    """Decide the fake model's reply (content or tool_calls)."""
    last = messages[-1]
    text = last.get("content") or ""
    if last["role"] == "tool":
        results = [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
        errors = [r["error"] for r in results if "error" in r]
        if errors:
            return {"content": f"There is a problem with your marks: {errors[0]} Please send corrected marks."}
        return {"content": "Results: " + "; ".join(json.dumps(r) for r in results)
                + ". Interpretation: good work; revise your weakest subject with practice questions."}
    if "single word: ready" in text:
        return {"content": "ready"}
    if "academic advisor" in text:
        return {"content": "Overall performance is good. Statistics is the weakest subject. "
                           "Tip 1: practise past papers. Tip 2: revise formulas daily."}
    lowered = text.lower()
    wants = [name for name, words in (("calculate_mean", ("average", "mean")),
                                      ("identify_weak_subject", ("weak",)),
                                      ("calculate_percentage", ("percentage",)))
             if any(w in lowered for w in words)]
    if not wants:
        return {"content": "Sorry, I can only help with marks analysis: average, weakest subject and percentage."}
    marks, max_marks = extract_marks(text)
    if not marks:
        return {"content": "Please tell me your subjects and the marks you got in each one."}
    calls = []
    for i, name in enumerate(wants):
        args = {"marks": marks}
        if name == "calculate_percentage" and max_marks:
            args["max_marks_per_subject"] = max_marks
        calls.append({"id": f"call_{i}", "type": "function",
                      "function": {"name": name, "arguments": json.dumps(args)}})
    return {"content": None, "tool_calls": calls}


class Handler(BaseHTTPRequestHandler):
    badtool_seen = set()

    def log_message(self, *args):  # keep test output quiet
        pass

    def _send(self, code: int, payload) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.endswith("/models"):
            ids = ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b",
                   "llama-3.1-8b-instant", "model-busy", "whisper-large-v3"]
            self._send(200, {"object": "list", "data": [{"id": i, "object": "model"} for i in ids]})
        else:
            self._send(404, {"error": {"message": "not found"}})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        request = json.loads(self.rfile.read(length) or b"{}")
        self.server.requests.append(request)
        if "gsk_invalid" in self.headers.get("Authorization", ""):
            return self._send(401, {"error": {"message": "Invalid API Key", "type": "invalid_request_error",
                                              "code": "invalid_api_key"}})
        model = request.get("model", "")
        if model == "model-busy":
            return self._send(503, {"error": {"message": "Service unavailable: model overloaded"}})
        if model == "model-retired":  # how Groq answered for llama-3.3-70b in the real run
            return self._send(400, {"error": {"message": f"The model `{model}` has been decommissioned and is "
                                              "no longer supported.", "type": "invalid_request_error",
                                              "code": "model_decommissioned"}})
        if model == "model-missing":
            return self._send(404, {"error": {"message": f"The model `{model}` does not exist",
                                              "code": "model_not_found"}})
        if model == "model-badtool" and id(self.server) not in Handler.badtool_seen and request.get("tools"):
            Handler.badtool_seen.add(id(self.server))
            return self._send(400, {"error": {"message": "Failed to call a function. Please adjust your prompt.",
                                              "type": "invalid_request_error", "code": "tool_use_failed"}})
        reply = plan(request.get("messages", []))
        if request.get("tool_choice") == "none":
            reply.pop("tool_calls", None)
            reply["content"] = reply.get("content") or "ready"
        message = {"role": "assistant", "content": reply.get("content")}
        if reply.get("tool_calls"):
            message["tool_calls"] = reply["tool_calls"]
        self._send(200, {
            "id": "chatcmpl-fake", "object": "chat.completion", "created": 0, "model": model,
            "choices": [{"index": 0, "message": message,
                         "finish_reason": "tool_calls" if reply.get("tool_calls") else "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        })


def start_server() -> HTTPServer:
    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.requests = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
