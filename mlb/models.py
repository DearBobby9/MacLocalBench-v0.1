"""Model backends: an OpenAI-compatible server (mlx_lm.server) and a scripted model for self-tests."""

import json
import re
import time
import urllib.error
import urllib.request


class ModelError(Exception):
    def __init__(self, kind, detail):
        super().__init__(f"{kind}: {detail}")
        self.kind = kind
        self.detail = detail


class Paused(Exception):
    """Raised by an interactive model when it has no next step yet."""


class Reply:
    def __init__(self, content="", reasoning="", tool_calls=None, finish_reason="stop", usage=None, latency=0.0):
        self.content = content or ""
        self.reasoning = reasoning or ""
        self.tool_calls = tool_calls or []  # [{"id", "name", "arguments": str}]
        self.finish_reason = finish_reason
        self.usage = usage or {}
        self.latency = latency


THINK = re.compile(r"<think>.*?</think>", re.S)


class OpenAIModel:
    def __init__(self, base_url, model, sampling, max_tokens, timeout=600):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.sampling = sampling
        self.max_tokens = max_tokens
        self.timeout = timeout

    def describe(self):
        return {"backend": "openai-compatible", "base_url": self.base_url, "model": self.model,
                "sampling": self.sampling, "max_tokens": self.max_tokens}

    def __call__(self, messages, tools):
        body = {"model": self.model, "messages": messages, "max_tokens": self.max_tokens, **self.sampling}
        if tools:
            body["tools"] = tools
        request = urllib.request.Request(
            f"{self.base_url}/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        start = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:500]
            kind = "context_overflow" if "context" in detail.lower() or "too long" in detail.lower() else "server_error"
            raise ModelError(kind, detail)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise ModelError("server_error", str(exc))
        latency = time.monotonic() - start
        choice = data["choices"][0]
        message = choice.get("message", {})
        content = message.get("content") or ""
        reasoning = message.get("reasoning") or message.get("reasoning_content") or ""
        inline = THINK.findall(content)
        if inline:
            reasoning += "".join(inline)
            content = THINK.sub("", content)
        calls = []
        for i, call in enumerate(message.get("tool_calls") or []):
            function = call.get("function", {})
            arguments = function.get("arguments", "{}")
            if not isinstance(arguments, str):
                arguments = json.dumps(arguments, ensure_ascii=False)
            calls.append({"id": call.get("id") or f"call_{i}", "name": function.get("name", ""), "arguments": arguments})
        return Reply(content.strip(), reasoning, calls, choice.get("finish_reason", "stop"), data.get("usage", {}), latency)


class ScriptedModel:
    """Replays a fixed plan: a list of turns, each a list of ("tool", name, args) or ("say", text)."""

    def __init__(self, turns):
        self.turns = [list(turn) for turn in turns]
        self.turn = 0
        self.step = 0

    def describe(self):
        return {"backend": "scripted"}

    def __call__(self, messages, tools):
        if self.turn >= len(self.turns):
            return Reply("")
        steps = self.turns[self.turn]
        if self.step >= len(steps):
            self.turn += 1
            self.step = 0
            return Reply("")
        kind, *rest = steps[self.step]
        self.step += 1
        if kind == "say":
            self.turn += 1
            self.step = 0
            return Reply(rest[0])
        name, args = rest
        return Reply(tool_calls=[{"id": f"s{self.turn}_{self.step}", "name": name,
                                  "arguments": json.dumps(args, ensure_ascii=False)}], finish_reason="tool_calls")


class PlayModel(ScriptedModel):
    """ScriptedModel for interactive play: pauses instead of ending when the plan runs out."""

    def describe(self):
        return {"backend": "play"}

    def __call__(self, messages, tools):
        if self.turn >= len(self.turns):
            raise Paused()
        if self.step >= len(self.turns[self.turn]):
            raise Paused()
        return super().__call__(messages, tools)
