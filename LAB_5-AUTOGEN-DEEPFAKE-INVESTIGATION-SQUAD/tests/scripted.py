"""Helpers for offline tests: scripted model replies (AutoGen's ReplayChatCompletionClient) and a tiny fake
OpenAI-compatible server. No API key and no internet are needed."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from autogen_core import FunctionCall
from autogen_core.models import CreateResult, RequestUsage
from autogen_ext.models.replay import ReplayChatCompletionClient

from llm_config import MODEL_INFO


def call(*pairs) -> CreateResult:
    """A model reply that asks to run tools: call(("get_case_file", '{"case_id":"case_001"}'), ...)."""
    return CreateResult(finish_reason="function_calls", cached=False,
                        usage=RequestUsage(prompt_tokens=40, completion_tokens=10),
                        content=[FunctionCall(id=f"call_{i}", name=n, arguments=a) for i, (n, a) in enumerate(pairs)])


def replay(*replies) -> ReplayChatCompletionClient:
    return ReplayChatCompletionClient(list(replies), model_info=MODEL_INFO)


def full_case_clients(case_id: str, verdict: str, revise: bool = False) -> dict:
    cid = json.dumps({"case_id": case_id})
    reviewer = [call(("compute_evidence_score", cid))]
    if revise:
        reviewer += ["REVISE: forensic_analyst - state which region of the image is suspicious.",
                     call(("compute_evidence_score", cid))]
    reviewer += [f"APPROVED - evidence agrees. Verdict {verdict}, confidence high."]
    return {
        "case_coordinator": replay(call(("get_case_file", cid)),
                                   f"Claim from {case_id} to verify. Check the file and its origin. HANDOFF: forensic_analyst"),
        "forensic_analyst": replay(call(("extract_metadata", cid), ("error_level_analysis", cid)),
                                   "- Metadata and ELA checked. HANDOFF: next",
                                   "- The suspicious region is the lower-middle area. HANDOFF: next"),
        "provenance_investigator": replay(call(("reverse_image_search", cid)), "- Earliest copy checked. HANDOFF: next"),
        "verification_reviewer": replay(*reviewer),
        "lead_investigator": replay(f"CASE REPORT: {case_id}\nVERDICT: {verdict}\nCONFIDENCE: high\nCASE CLOSED"),
    }


class FakeOpenAI(BaseHTTPRequestHandler):
    """Behaves like an OpenAI-compatible API. The model name chooses the behaviour:
    'think' -> answer wrapped in <think> tags; 'deny' -> 401; 'busy' -> 429."""

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        model = body["model"]
        if model == "deny":
            return self._send(401, {"error": {"message": "Invalid API Key", "type": "invalid_request_error",
                                              "code": "invalid_api_key"}})
        if model == "busy":
            return self._send(429, {"error": {"message": "Rate limit reached", "type": "requests",
                                              "code": "rate_limit_exceeded"}}, {"retry-after": "0"})
        content = "<think>let me reason privately</think>Briefing done. HANDOFF: forensic_analyst" \
            if model == "think" else "ok"
        self._send(200, {"id": "x", "object": "chat.completion", "created": 0, "model": model,
                         "choices": [{"index": 0, "finish_reason": "stop",
                                      "message": {"role": "assistant", "content": content}}],
                         "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}})

    def _send(self, code, payload, headers=None):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def start_fake_server():
    server = HTTPServer(("127.0.0.1", 0), FakeOpenAI)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/v1"
