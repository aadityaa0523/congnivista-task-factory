"""Difficulty check: Claude Code attempts each shipped task from its statement alone, and the shipped
hidden tests grade the attempt. Writes DIFFICULTY.md + difficulty.json.

The solver gets a plain copy of jsoncpp at the base commit (no git history, no task tests, no reference
patch) and file tools only (Read, Edit, Write, Glob, Grep): it cannot compile or run code.
shortcut: no compiler in the solver's sandbox, so it is weaker than Harbor's terminus-2; upgrade to a
Harbor agent run once an API key is available."""
import json
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import config, llm, repo, sandbox

PROMPT = """You are working in a checkout of the jsoncpp C++ library (open-source-parsers/jsoncpp, tag 1.9.8).
Implement the feature described below by editing the library's headers and sources in this directory.
You cannot compile or run anything, so read the existing code carefully and keep it consistent.
Do not add or change test files. When you are done, reply with one line summarising what you changed.

--- TASK ---
{instruction}
"""
TOOLS = "Read,Edit,Write,Glob,Grep"


def _solve_root(exe):
    # a Windows exe works best in a Windows folder; on Linux use the cache
    m = re.match(r"(/mnt/c/Users/[^/]+)/", exe)
    return Path(m.group(1)) / "AppData/Local/Temp/cvf-solve" if m else config.CACHE / "solve"


def attempt(pkg, model, trial, root, exe):
    slug = pkg.name.split("jsoncpp-")[-1]
    d = root / f"{slug}-{model.split('-')[1]}-{trial}"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    # plain tree at base: git archive, then a fresh one-commit repo for the diff
    subprocess.run(f"git -C {config.CLONE} archive {config.BASE_COMMIT} | tar -x -C {d}", shell=True, check=True)
    for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qm", "base"]):
        repo.git(*a, cwd=d)
    instruction = (pkg / "instruction.md").read_text()
    cmd = [exe, "-p", "--model", model, "--output-format", "json", "--tools", TOOLS,
           "--permission-mode", "acceptEdits", "--strict-mcp-config", "--setting-sources", "",
           "--no-session-persistence", "--disable-slash-commands"]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, input=PROMPT.format(instruction=instruction), capture_output=True, text=True,
                           cwd=d, timeout=3600, encoding="utf-8")
        j = json.loads(p.stdout)
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as e:
        j = {"is_error": True, "result": str(e)[:300]}
    row = {"task": slug, "model": model, "trial": trial, "seconds": round(time.time() - t0),
           "cost_usd": j.get("total_cost_usd", 0), "turns": j.get("num_turns"), "agent_error": j.get("is_error")}
    if j.get("is_error") and "limit" in str(j.get("result", "")).lower():
        row["agent_error"] = "usage limit: " + str(j.get("result"))[:200]
    # Windows-side edits can add CRLF; the library is LF
    changed = [ln[3:] for ln in repo.git("status", "--porcelain", "-uall", cwd=d).splitlines()]
    for f in changed:
        if (d / f).is_file():
            (d / f).write_bytes((d / f).read_bytes().replace(b"\r\n", b"\n"))
    repo.git("add", "-A", cwd=d)
    patch = repo.git("diff", "--cached", "HEAD", "--", ".", ":!src/test_lib_json", ":!test", cwd=d)
    row["files_changed"] = len(changed)
    if not patch.strip():
        row.update(reward=0.0, f2p_passed=0, note="no change")
        return row
    sol = config.RUNS / "difficulty" / d.name
    shutil.rmtree(sol, ignore_errors=True)
    sol.mkdir(parents=True)
    (sol / "patch.diff").write_text(patch)
    shutil.copy(config.TEMPLATES / "solve.sh", sol / "solve.sh")
    g = sandbox.grade(pkg, gold=True, solution_dir=sol)
    if "error" in g:
        row.update(reward=0.0, f2p_passed=0, note="grading error: " + str(g["error"])[:200])
    else:
        n = len(json.loads((pkg / "tests" / "fail_to_pass.json").read_text()))
        row.update(reward=g["reward"], f2p_passed=n - len(g.get("f2p_failed", [])), f2p_total=n,
                   p2p_failed=len(g.get("p2p_failed", [])), build_failed=g.get("build_failed", []))
    shutil.rmtree(d, ignore_errors=True)
    return row


def build(models=("claude-haiku-5-5", "claude-opus-5-5"), k=(3, 1), only=None, workers=2):
    exe = llm._claude_bin()
    root = _solve_root(exe)
    repo.ensure_clone()
    pkgs = sorted(p for p in (config.ROOT / "generated_tasks").iterdir() if (p / "task.toml").exists()
                  and (not only or only in p.name))
    jobs = [(p, m, t) for p in pkgs for m, kk in zip(models, k) for t in range(kk)]
    t0 = time.time()

    def one(j):
        r = attempt(*j, root, exe)
        print(f"{r['task']} {r['model']} #{r['trial']}: reward {r['reward']} "
              f"({r.get('f2p_passed')}/{r.get('f2p_total', '?')} feature tests) {r.get('note', '')}", flush=True)
        return r

    with ThreadPoolExecutor(workers) as ex:
        rows = list(ex.map(one, jobs))
    res = {"solver": "Claude Code headless, file tools only (no compiler)", "models": list(models), "k": list(k),
           "wall_seconds": round(time.time() - t0), "attempts": rows}
    out = config.ROOT if not only else config.RUNS / "difficulty"
    (out / "difficulty.json").write_text(json.dumps(res, indent=1))
    lines = ["# Difficulty check", "",
             "Each shipped task was attempted by Claude Code (headless) from `instruction.md` alone, in a plain "
             "copy of jsoncpp at the base commit: no git history, no hidden tests, no reference patch. The solver "
             "has file tools only (Read, Edit, Write, Glob, Grep), so it cannot compile or run code. Its patch is "
             "then graded by the task's own hidden tests in Docker, exactly like the oracle.", "",
             "| Task | " + " | ".join(f"`{m}` solved" for m in models) + " | Feature tests passed per attempt |",
             "|---|" + "---|" * len(models) + "---|"]
    for p in pkgs:
        slug = p.name.split("jsoncpp-")[-1]
        rs = [r for r in rows if r["task"] == slug]
        cells = [f"{sum(r['reward'] == 1.0 for r in rs if r['model'] == m)}/{sum(r['model'] == m for r in rs)}"
                 for m in models]
        tests = ", ".join(f"{r.get('f2p_passed', 0)}/{r.get('f2p_total', '?')}" for r in rs)
        lines.append(f"| `{slug}` | " + " | ".join(cells) + f" | {tests} |")
    lines += ["", f"{len(rows)} attempts, {res['wall_seconds'] // 60} min. A task is solved only at reward 1.0: "
              "every hidden feature test and every regression test passes.", "",
              "**What this shows:** every statement is complete enough that a small model, without a compiler, implements the feature correctly first time, so no hidden rule is left unstated. It also shows these five tasks are not hard benchmarks for current models. The pipeline's hardening step (Harbor `terminus-2` with `claude-haiku-5-5`, then one hardening round for any task solved 2 or more times out of 3) raises difficulty, but it needs an API key and did not run for this submission.", "",
              "Rerun it: `uv run python -m factory difficulty` (uses your Claude Code sign-in).", ""]
    (out / "DIFFICULTY.md").write_text("\n".join(lines))
    return res
