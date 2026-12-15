"""A scripted stand-in for the Gemini client, so the whole tool-calling flow can be tested offline."""
import json
from openai.types.chat import ChatCompletion


def _completion(content=None, tool_calls=None):
    msg = {"role": "assistant", "content": content}
    if tool_calls:
        msg["tool_calls"] = [{"id": f"call_{i}", "type": "function",
                              "function": {"name": n, "arguments": json.dumps(a)}}
                             for i, (n, a) in enumerate(tool_calls)]
    return ChatCompletion.model_validate({
        "id": "fake", "object": "chat.completion", "created": 0, "model": "fake",
        "choices": [{"index": 0, "finish_reason": "tool_calls" if tool_calls else "stop", "message": msg}]})


class FakeClient:
    """script = list of turns; a turn is either a reply string or a list of (tool_name, args)."""

    def __init__(self, script):
        self.script = list(script)
        self.seen = []                      # the messages the model received at each turn
        self.chat = self
        self.completions = self

    def create(self, model, messages, tools=None, tool_choice=None, temperature=None):
        self.seen.append(json.loads(json.dumps(messages, default=str)))
        turn = self.script.pop(0) if self.script else "done"
        if isinstance(turn, str):
            return _completion(content=turn)
        return _completion(tool_calls=turn)
