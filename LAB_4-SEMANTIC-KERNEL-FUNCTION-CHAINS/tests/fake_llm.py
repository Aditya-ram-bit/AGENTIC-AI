"""A tiny fake OpenAI-compatible server (like Ollama's /v1 API) so the optional AI step can be tested offline."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

FAKE_SUMMARY = "FAKE LLM SUMMARY: the dataset is clean and flipper length predicts body mass."


class Handler(BaseHTTPRequestHandler):
    prompts: list = []

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Handler.prompts.append(body["messages"][-1]["content"])
        reply = {"id": "fake", "object": "chat.completion", "created": 0, "model": body["model"],
                 "choices": [{"index": 0, "finish_reason": "stop",
                              "message": {"role": "assistant", "content": FAKE_SUMMARY}}],
                 "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}}
        data = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def start() -> tuple[HTTPServer, str]:
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/v1"
