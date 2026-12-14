"""Minimal client for an OpenAI-compatible chat endpoint (LM Studio by default).

Standard library only, so the testbed runs without installing anything.
"""
import json
import os
import time
import urllib.error
import urllib.request

BASE_URL = os.environ.get("LLM_BASE_URL", "http://localhost:1234/v1")
MODEL = os.environ.get("LLM_MODEL", "qwen/qwen3-4b-2507")
TIMEOUT = 300
RETRIES = 4
INFRA_ERRORS = ("URLError", "HTTPError", "ConnectionResetError", "ConnectionRefusedError", "TimeoutError",
                "RemoteDisconnected")


class Usage:
    """Accumulates calls, tokens and wall time across one agent run."""

    def __init__(self):
        self.calls = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.seconds = 0.0

    def as_dict(self):
        return {
            "llm_calls": self.calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "llm_seconds": round(self.seconds, 2),
        }


def chat(messages, tools=None, temperature=0.0, seed=0, usage=None, max_tokens=700):
    """Send one chat completion request and return the assistant message dict."""
    body = {
        "model": MODEL,
        "messages": messages,
        "temperature": temperature,
        "seed": seed,
        "max_tokens": max_tokens,
    }
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    req = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    start = time.time()
    for attempt in range(RETRIES):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                data = json.loads(resp.read())
            break
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            # Server restarts and LM Link hiccups are infrastructure failures, not model behaviour.
            if attempt == RETRIES - 1:
                raise
            time.sleep(10 * (attempt + 1))
    if usage is not None:
        usage.calls += 1
        usage.seconds += time.time() - start
        u = data.get("usage") or {}
        usage.prompt_tokens += u.get("prompt_tokens", 0)
        usage.completion_tokens += u.get("completion_tokens", 0)
    msg = data["choices"][0]["message"]
    msg.setdefault("content", "")
    if msg["content"] is None:
        msg["content"] = ""
    return msg


def tool_calls_of(msg):
    """Return [(id, name, args_dict)] for the tool calls in an assistant message."""
    out = []
    for i, tc in enumerate(msg.get("tool_calls") or []):
        fn = tc.get("function", {})
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except json.JSONDecodeError:
            args = {"_raw": fn.get("arguments")}
        if not isinstance(args, dict):
            args = {"_raw": args}
        out.append((tc.get("id") or f"call_{i}", fn.get("name", ""), args))
    return out
