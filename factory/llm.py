"""One logged entry point for every model call: JSON out, usage and cost recorded."""
import hashlib
import json
import os
import time

import anthropic

from . import config

_client = None


def client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic(max_retries=4)
    return _client


def cost(model, usage):
    pin, pout, pread, pwrite = config.PRICES.get(model, config.PRICES["claude-opus-5-5"])
    return (usage["input_tokens"] * pin + usage["output_tokens"] * pout
            + usage["cache_read_input_tokens"] * pread
            + usage["cache_creation_input_tokens"] * pwrite) / 1e6


class Ledger:
    """Appends every call to runs/<run>/calls.jsonl and keeps per-task totals."""

    def __init__(self, run_dir):
        self.path = run_dir / "calls.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.totals = {}

    def add(self, task, rec):
        with open(self.path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        t = self.totals.setdefault(task, {"model_calls": 0, "n_input_tokens": 0, "n_output_tokens": 0,
                                          "n_cache_tokens": 0, "cost_usd": 0.0})
        t["model_calls"] += 1
        t["n_input_tokens"] += rec["usage"]["input_tokens"] + rec["usage"]["cache_read_input_tokens"] \
            + rec["usage"]["cache_creation_input_tokens"]
        t["n_output_tokens"] += rec["usage"]["output_tokens"]
        t["n_cache_tokens"] += rec["usage"]["cache_read_input_tokens"]
        t["cost_usd"] += rec["cost_usd"]


def ask_json(ledger, task, step, system, user, schema, effort="high", model=None):
    """Ask for a JSON object matching `schema`. The stable system prompt is cached."""
    model = model or os.environ.get("CVF_GEN_MODEL", config.GEN_MODEL)
    t0 = time.time()
    with client().beta.messages.stream(
        model=model,
        max_tokens=64000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason == "refusal":
        raise RuntimeError(f"{step}: model refused ({msg.stop_details})")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError(f"{step}: output hit max_tokens")
    text = "".join(b.text for b in msg.content if b.type == "text")
    u = msg.usage
    usage = {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
             "cache_read_input_tokens": u.cache_read_input_tokens or 0,
             "cache_creation_input_tokens": u.cache_creation_input_tokens or 0}
    ledger.add(task, {
        "task": task, "step": step, "model": msg.model, "request_id": msg._request_id,
        "wall_seconds": round(time.time() - t0, 1), "usage": usage,
        "cost_usd": round(cost(msg.model, usage), 5),
        "prompt_sha256": hashlib.sha256((system + user).encode()).hexdigest()[:16],
    })
    return json.loads(text)
