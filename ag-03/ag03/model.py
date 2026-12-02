"""Model backends.

LiveGroqModel — the authorized live backend: Groq via the connector
helper subprocess (the pattern proven in the Dec 2 sandbox studies). The
helper resolves the credential itself; no key ever enters this process's
environment or any file. The model sees a transcript and replies with one
JSON action object.

ReplayModel — deterministic scripted replies, allowed by the contract
for fault injection and regression checks. The scored live path (A1, A2)
uses LiveGroqModel.

FaultModel — wraps a backend and injects declared faults (one malformed
response) so A5 can exercise the worker's recovery path.
"""

import json
import re
import subprocess
import time

GROQ_HELPER = "/home/hatch/workspace/custom-connectors/custom.groq/bin/groq.py"
DEFAULT_MODEL = "qwen/qwen3.8-27b"


class ModelError(Exception):
    pass


_RETRY_HINT = re.compile(r"try again in (?:(\d+)m)?\s*([\d.]+)s", re.I)


def _parse_retry_after(text):
    """Seconds named in a provider 429 ('try again in 12m36s',
    'try again in 4m44.688s'), plus a small margin; None if absent."""
    m = _RETRY_HINT.search(text or "")
    if not m:
        return None
    return int(m.group(1) or 0) * 60 + float(m.group(2)) + 5


class LiveGroqModel:
    def __init__(self, model=DEFAULT_MODEL, max_tokens=2048):
        # 2048, not the sandbox studies' 512: a write_file action carrying
        # a whole source file cannot fit in 512 tokens, and the truncated
        # reply is unrecoverable (AG-03 live-1 A2: 11 of 20 calls burned
        # on unterminated-JSON retries). Pacing/backoff below still
        # respect the free tier's per-minute output budget.
        self.model = model
        self.max_tokens = max_tokens
        self.calls = 0
        self.usage = []

    def complete(self, system: str, transcript: str) -> str:
        # Groq free tier enforces per-minute and per-day token budgets.
        # On a 429, honor the provider's own retry hint ("try again in
        # 12m36s") instead of a fixed wait: final-1's live legs died
        # because a fixed 65s x 3 policy treated a 12-minute
        # tokens-per-day wait as a fatal error.
        time.sleep(4)
        last_err = ""
        for attempt in range(1, 7):
            self.calls += 1
            proc = subprocess.run(
                ["python3", GROQ_HELPER, "chat", "--model", self.model,
                 "--system", system, "--message", transcript,
                 "--max-tokens", str(self.max_tokens)],
                capture_output=True, text=True, timeout=180)
            if proc.returncode == 0 and proc.stdout.strip():
                self.usage.append({"call": self.calls,
                                    "stderr_tail": (proc.stderr or "")[-200:]})
                return proc.stdout
            last_err = (proc.stderr or "")[:500]
            if "429" in last_err and attempt < 6:
                hint = _parse_retry_after(last_err)
                time.sleep(min(hint if hint is not None else 65, 600))
                continue
            raise ModelError(f"model call failed: {last_err}")
        raise ModelError(f"model call failed repeatedly: {last_err}")


class ReplayModel:
    """Replies are consumed in order; each entry is a raw model reply."""

    def __init__(self, replies):
        self._replies = list(replies)
        self.calls = 0

    def complete(self, system: str, transcript: str) -> str:
        self.calls += 1
        if not self._replies:
            raise ModelError("replay exhausted")
        return self._replies.pop(0)


class FaultModel:
    """Injects `malformed_at` (1-based call number): that call returns
    text that is not a JSON action, exactly once."""

    def __init__(self, inner, malformed_at=None):
        self.inner = inner
        self.malformed_at = malformed_at
        self.calls = 0

    def complete(self, system: str, transcript: str) -> str:
        self.calls += 1
        if self.malformed_at is not None and self.calls == self.malformed_at:
            return "I will now fix the bug by editing the file directly."
        return self.inner.complete(system, transcript)


def parse_action(reply: str):
    """Extract the single JSON action object from a model reply.

    Returns (action_dict, None) or (None, error). A reply that is not one
    JSON object with a 'tool' key is a malformed action — a recoverable
    event the worker feeds back to the model (A5), not a crash.
    """
    text = reply.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None, "no JSON object in reply"
    try:
        action = json.loads(text[start:end + 1])
    except ValueError as exc:
        return None, f"JSON parse failed: {exc}"
    if not isinstance(action, dict) or "tool" not in action:
        return None, "action object has no 'tool' key"
    return action, None
