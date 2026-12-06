"""One logged entry point for every model call: JSON out, usage and cost recorded."""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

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


def backend():
    """'api' (Anthropic API key) or 'claude-code' (headless Claude Code on the team's own plan)."""
    return os.environ.get("CVF_BACKEND") or ("api" if os.environ.get("ANTHROPIC_API_KEY") else "claude-code")


def _claude_bin():
    found = os.environ.get("CVF_CLAUDE_BIN") or shutil.which("claude") or shutil.which("claude.exe")
    if not found:  # WSL calling the Windows install
        found = next(iter(sorted(glob.glob("/mnt/c/Users/*/.local/bin/claude.exe"))), None)
    if not found:
        raise RuntimeError("Claude Code not found; install it or set CVF_CLAUDE_BIN")
    return found


def _host_path(p, exe):
    """A Windows exe started from WSL needs a Windows path."""
    if exe.endswith(".exe") and shutil.which("wslpath"):
        return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True).stdout.strip()
    return str(p)


def _claude_code(system, user, schema, effort, model, step):
    exe = _claude_bin()
    config.CACHE.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="cvf-cc-", dir=config.CACHE))  # neutral cwd: no project CLAUDE.md
    (work / "system.txt").write_text(system)
    cmd = [exe, "-p", "--model", model, "--effort", effort, "--output-format", "json",
           "--json-schema", json.dumps(schema), "--system-prompt-file", _host_path(work / "system.txt", exe),
           "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence",
           "--disable-slash-commands"]
    waited = 0
    for attempt in range(6):
        p = subprocess.run(cmd, input=user, capture_output=True, text=True, cwd=work, timeout=3600,
                           encoding="utf-8")
        try:
            j = json.loads(p.stdout)
        except json.JSONDecodeError:
            j = {"is_error": True, "result": (p.stdout + p.stderr)[-500:]}
        if not j.get("is_error"):
            shutil.rmtree(work, ignore_errors=True)
            return j
        msg = str(j.get("result", ""))
        if "authenticate" in msg.lower() or "log in" in msg.lower() or "login" in msg.lower():
            raise RuntimeError(f"{step}: Claude Code is not signed in ({msg}); run `claude` then /login")
        # plan usage limit: wait for the reset (up to 6 h in total); other errors: short backoff
        delay = 900 if "limit" in msg.lower() else 60 * (attempt + 1)
        if waited + delay > 6 * 3600:
            break
        print(f"{step}: Claude Code error ({msg[:120]}); retrying in {delay // 60} min", flush=True)
        time.sleep(delay)
        waited += delay
    raise RuntimeError(f"{step}: Claude Code failed: {msg[:300]}")


def _ask_claude_code(ledger, task, step, system, user, schema, effort, model):
    t0 = time.time()
    j = _claude_code(system, user, schema, effort, model, step)
    out = j.get("structured_output")
    if out is None:
        text = j.get("result", "").strip().removeprefix("```json").removeprefix("```").removesuffix("```")
        out = json.loads(text)
    u = j.get("usage", {})
    usage = {k: u.get(k, 0) or 0 for k in ("input_tokens", "output_tokens", "cache_read_input_tokens",
                                           "cache_creation_input_tokens")}
    used = next(iter(j.get("modelUsage") or {}), model)
    ledger.add(task, {
        "task": task, "step": step, "model": used, "request_id": j.get("session_id"),
        "backend": "claude-code", "wall_seconds": round(time.time() - t0, 1), "usage": usage,
        # billed to the team's Claude plan; this is what the same tokens would cost on the API
        "cost_usd": round(j.get("total_cost_usd") or cost(used, usage), 5),
        "prompt_sha256": hashlib.sha256((system + user).encode()).hexdigest()[:16],
    })
    return out


def ask_json(ledger, task, step, system, user, schema, effort="high", model=None):
    """Ask for a JSON object matching `schema`. The stable system prompt is cached."""
    model = model or os.environ.get("CVF_GEN_MODEL", config.GEN_MODEL)
    if backend() == "claude-code":
        return _ask_claude_code(ledger, task, step, system, user, schema, effort, model)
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
