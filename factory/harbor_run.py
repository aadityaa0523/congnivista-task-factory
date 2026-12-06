"""Run Harbor itself (oracle / nop / benchmark agent) and collect the trials it wrote."""
import json
import os
import shutil
import subprocess
from pathlib import Path

from . import config


def run(pkg, agent, out, k=1, model=None, concurrent=1, timeout=4 * 3600):
    out = Path(out)
    cmd = ["harbor", "run", "-p", str(pkg), "-a", agent, "-k", str(k), "-n", str(concurrent),
           "-o", str(out), "--no-delete", "-q"]
    if model:
        cmd += ["-m", model]
    subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    return trials(out)


def trials(out):
    res = []
    for r in sorted(Path(out).glob("*/*/result.json")):
        d = json.loads(r.read_text())
        rewards = (d.get("verifier_result") or {}).get("rewards") or {}
        gd = r.parent / "verifier" / "grading_details.json"
        res.append({
            "dir": r.parent, "reward": rewards.get("reward"),
            "exception": (d.get("exception_info") or {}).get("exception_type") if d.get("exception_info") else None,
            "model_info": (d.get("agent_info") or {}).get("model_info"),
            "task_checksum": d.get("task_checksum"),
            "tokens": {k: (d.get("agent_result") or {}).get(k) for k in
                       ("n_input_tokens", "n_output_tokens", "n_cache_tokens", "cost_usd")},
            "details": json.loads(gd.read_text()) if gd.exists() else None,
        })
    return res


def baseline(pkg, workdir):
    """Official oracle + nop through Harbor; returns {'oracle': details, 'nop': details}."""
    out = {}
    for agent in ("oracle", "nop"):
        t = run(pkg, agent, Path(workdir) / agent)
        out[agent] = t[-1]["details"] if t and t[-1]["details"] else {"error": "no grade", "trials": len(t)}
    return out


def bench(pkg, workdir, k=3):
    """k rollouts of the benchmark agent+model. Infra failures (no reward, or an exception that is
    not an agent timeout) are re-run once, and reported separately from model misses."""
    model = os.environ.get("CVF_BENCH_MODEL", config.BENCH_MODEL)
    rollouts = run(pkg, config.BENCH_AGENT, Path(workdir) / "r1", k=k, model=model, concurrent=k)
    infra = [t for t in rollouts if t["reward"] is None or (t["exception"] and "Timeout" not in t["exception"])]
    good = [t for t in rollouts if t not in infra]
    if infra:
        more = run(pkg, config.BENCH_AGENT, Path(workdir) / "r2", k=len(infra), model=model, concurrent=len(infra))
        good += [t for t in more if t["reward"] is not None and not (t["exception"] and "Timeout" not in t["exception"])]
    resolved = sum(1 for t in good if t["reward"] == 1.0)
    return {"model": model, "agent": config.BENCH_AGENT, "k": len(good), "resolved": resolved,
            "rollouts": good, "infra_failures": [{"dir": str(t["dir"]), "exception": t["exception"]} for t in infra]}


def export_trajectory(iid, bench_result, root):
    """Copy rollouts to trajectory/<iid>/<model>/rollout_N/ (organizer layout)."""
    model = bench_result["model"].split("/")[-1]
    dest = Path(root) / iid / model
    if dest.exists():
        shutil.rmtree(dest)
    for i, t in enumerate(bench_result["rollouts"], 1):
        rd = dest / f"rollout_{i}"
        shutil.copytree(t["dir"], rd, ignore=shutil.ignore_patterns("artifacts"))
        v = rd / "verifier"
        if v.exists() and not (v / "reward.json").exists():
            (v / "reward.json").write_text(json.dumps({"reward": t["reward"]}))
