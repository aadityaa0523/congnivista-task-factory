"""Repeatability proof: run Harbor's oracle and nop k times on every shipped task, from any copy
of the submission (for example a fresh clone), and write REPEATABILITY.md + repeatability.json."""
import json
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import config, harbor_run


def build(source, k=3, out=None, workers=2):
    source = Path(source).resolve()
    out = Path(out or config.ROOT)
    work = config.RUNS / "repeat"
    tasks = sorted(p for p in (source / "generated_tasks").iterdir() if (p / "task.toml").exists())
    commit = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(source), "rev-parse", "HEAD"], capture_output=True,
                            text=True).stdout.strip() or "not a git checkout"
    t0 = time.time()

    def one(pkg):
        row = {"task": pkg.name}
        shutil.rmtree(work / pkg.name, ignore_errors=True)  # count only this run's trials
        for agent in ("oracle", "nop"):
            trials = harbor_run.run(pkg, agent, work / pkg.name / agent, k=k, concurrent=k)
            row[agent] = [t["reward"] for t in trials]
            row[f"{agent}_errors"] = [t["exception"] for t in trials if t["exception"]]
            row["task_checksum"] = sorted({t["task_checksum"] for t in trials if t["task_checksum"]})
        row["pass"] = (len(row["oracle"]) == k and all(r == 1.0 for r in row["oracle"])
                       and len(row["nop"]) == k and all(r == 0.0 for r in row["nop"]))
        print(f"{pkg.name}: oracle {row['oracle']} nop {row['nop']}", flush=True)
        return row

    with ThreadPoolExecutor(workers) as ex:
        rows = list(ex.map(one, tasks))
    res = {"source": "fresh clone" if source != config.ROOT.resolve() else "working tree", "source_commit": commit, "k": k, "harbor": "0.25.0",
           "wall_seconds": round(time.time() - t0), "tasks": rows,
           "all_pass": bool(rows) and all(r["pass"] for r in rows)}
    (out / "repeatability.json").write_text(json.dumps(res, indent=1))
    n_ok = sum(r["pass"] for r in rows)
    lines = ["# Repeatability", "",
             f"Every shipped task was run with Harbor 0.25.0 from a fresh copy of the submission "
             f"(commit `{commit[:12]}`): the `oracle` agent {k} times and the `nop` agent {k} times. "
             f"Each trial builds the task image from its own Dockerfile.", "",
             "| Task | oracle rewards | nop rewards | Result |", "|---|---|---|---|",
             *[f"| `{r['task'].split('jsoncpp-')[-1]}` | {', '.join(map(str, r['oracle']))} | "
               f"{', '.join(map(str, r['nop']))} | {'pass' if r['pass'] else 'FAIL'} |" for r in rows], "",
             f"**{n_ok}/{len(rows)} tasks gave identical results on every trial** "
             f"({len(rows) * k * 2} Harbor trials, {res['wall_seconds'] // 60} min).", "",
             "Rerun it yourself: `uv run python -m factory repeat --source . -k 3`", ""]
    (out / "REPEATABILITY.md").write_text("\n".join(lines))
    return res
