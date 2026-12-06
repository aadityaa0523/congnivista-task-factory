"""Exhaustive mutation check: every mutant the engine can make of each shipped gold patch (the gate
samples 12), graded against the shipped hidden tests. No model call. Writes DEEP_MUTATION.md + .json."""
import json
import time
import types
from pathlib import Path

from . import config, mutate, repo


def build(source=None, out=None):
    source = Path(source or config.ROOT)
    out = Path(out or config.ROOT)
    repo.ensure_clone()
    rows, t0 = [], time.time()
    for pkg in sorted(p for p in (source / "generated_tasks").iterdir() if (p / "task.toml").exists()):
        slug = pkg.name.split("jsoncpp-")[-1]
        gold = (pkg / "solution" / "patch.diff").read_text()
        task = types.SimpleNamespace(slug=slug, gold=gold, wt=repo.worktree(f"deep-{slug}"))
        repo.apply_patch(task.wt, gold)
        m = mutate.run(task, pkg, config.RUNS / "deepmut" / slug, n=10 ** 6)
        ev = source / "evidence" / pkg.name / "evidence.json"
        eq = {(x["path"], x["line"], x["to"]) for x in json.loads(ev.read_text())["mutation"].get("mutants", [])
              if x.get("status") == "equivalent"} if ev.exists() else set()
        surv = [{k: x[k] for k in ("path", "line", "from", "to")} | {"judged_equivalent": (x["path"], x["line"], x["to"]) in eq}
                for x in m["mutants"] if x["status"] == "survived"]
        rows.append({"task": slug, "generated": len(m["mutants"]), "viable": m["viable"], "killed": m["killed"],
                     "score": m["score"], "survivors": surv})
        print(f"{slug}: {m['killed']}/{m['viable']} killed ({len(m['mutants'])} generated)", flush=True)
    tot_v, tot_k = sum(r["viable"] for r in rows), sum(r["killed"] for r in rows)
    res = {"wall_seconds": round(time.time() - t0), "tasks": rows, "viable": tot_v, "killed": tot_k,
           "score": round(tot_k / tot_v, 3) if tot_v else None}
    (out / "deep_mutation.json").write_text(json.dumps(res, indent=1))
    lines = ["# Exhaustive mutation check", "",
             "The pipeline's mutation gate grades a sample of 12 mutants per task. This check grades **every** "
             "mutant our engine can make of each shipped reference patch, against the shipped hidden tests "
             "(no model call). Mutants that do not build, or that make the test run hang past its time limit, "
             "are not counted.", "",
             "| Task | Mutants generated | Counted | Killed | Score |", "|---|---:|---:|---:|---:|",
             *[f"| `{r['task']}` | {r['generated']} | {r['viable']} | {r['killed']} | {_pct(r['score'])} |"
               for r in rows],
             f"| **All** | {sum(r['generated'] for r in rows)} | {tot_v} | {tot_k} | "
             f"**{res['score']:.0%}** |" if tot_v else "", "", "## Surviving mutants", "",
             *([f"- `{r['task']}` {s['path']}:{s['line']}: `{s['from']}` -> `{s['to']}`"
                + (" (judged equivalent by the pipeline's reviewer)" if s["judged_equivalent"] else "")
                for r in rows for s in r["survivors"]] or ["- none"]), "",
             "Rerun it: `uv run python -m factory deepmut`", ""]
    (out / "DEEP_MUTATION.md").write_text("\n".join(lines))
    return res


def _pct(x):
    return "-" if x is None else f"{x:.0%}"
