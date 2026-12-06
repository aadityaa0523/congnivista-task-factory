"""Build REPORT.md (validation evidence + failure cases + cost) from a run's outputs."""
import json
from pathlib import Path

from . import config


def _bench(ev):
    b = ev.get("bench")
    return f"{b['resolved']}/{b['k']}" if b else "not run"


def build(run_id, out=None):
    out = Path(out or config.OUT)
    run_dir = config.RUNS / run_id
    log = json.loads((out / "pipeline_run.json").read_text())
    cost = {t["instance_id"]: t for t in log["tasks"]}
    rows, details = [], []
    for evf in sorted((out / "evidence").glob("*/evidence.json")):
        ev = json.loads(evf.read_text())
        iid = evf.parent.name
        v = ev["validation"]
        hb = ev["harbor_baseline"]
        t = cost.get(iid, {})
        rows.append(f"| `{iid.split('jsoncpp-')[-1]}` | {ev['proposal']['axis']} | {len(ev['rules'])} | "
                    f"{len(v['f2p'])} | {len(v['p2p'])} | {hb['oracle'].get('reward')} / {hb['nop'].get('reward')} | "
                    f"{_mut(ev['mutation'])} | "
                    f"{'all blocked' if ev['tamper']['all_blocked'] else 'NOT blocked'} | "
                    f"{len(ev['audit']['issues'])} | {_bench(ev)} | {ev['attempts']} | ${t.get('cost_usd', 0):.2f} |")
        untested = sorted({r["id"] for r in ev["rules"]} - {r for rs in ev["trace"].values() for r in rs})
        details.append(f"### `{iid}`\n\n{ev['proposal']['summary']}\n\n"
                       f"- Public interface: `{ev['proposal']['public_api']}`\n"
                       f"- Regression tests: {len(v['p2p'])} existing tests that execute the "
                       f"{len(v['touched_functions'])} library functions the reference solution changes"
                       + (f" (plus {len(v['compat_tests'])} feature tests that check unchanged defaults)" if v.get("compat_tests") else "")
                       + f"\n- Rules covered by at least one hidden test: {len(ev['rules']) - len(untested)}/{len(ev['rules'])}"
                       + (f" (uncovered: {', '.join(untested)})" if untested else "")
                       + f"\n- Fairness audit: {len(ev['audit']['issues'])} issue(s) found and fixed in the statement"
                       + "".join(f"\n- Equivalent mutant `{x['from']}` -> `{x['to']}` ({x['path']}:{x['line']}) "
                                 f"excluded: {x['reason']}"
                                 for x in ev["mutation"].get("mutants", []) if x.get("status") == "equivalent")
                       + "".join(f"\n- Repair {h['attempt']}: {h.get('diagnosis') or h.get('harden')}" for h in ev["history"])
                       + "\n")
    gate = json.loads((run_dir / "novelty_gate.json").read_text()) if (run_dir / "novelty_gate.json").exists() else []
    rejected = [g for g in gate if g["novelty_hits"]]
    failed = sorted(run_dir.glob("failed-*.txt"))
    calls_file = run_dir / "calls.jsonl"
    calls = [json.loads(ln) for ln in calls_file.read_text().splitlines()] if calls_file.exists() else []
    # every logged call, including proposals and the attempts that were dropped
    total = (sum(c["cost_usd"] for c in calls) if calls else
             sum(t.get("cost_usd", 0) for t in log["tasks"]) + log.get("shared_proposal_step", {}).get("cost_usd", 0))
    n = len(log["tasks"])
    lines = [
        "# Validation report", "",
        f"Run `{run_id}` on {config.REPO} at `{log['base_commit']}` (tag {config.BASE_TAG}). "
        f"Generation model: `{log['generation_model']}`. Every number below comes from files in this "
        "submission: `evidence/<task>/evidence.json`, `pipeline_run.json` and the per-call usage log "
        f"`{log['usage_log']}`.", "",
        "## Results per task", "",
        "| Task | Variation axis | Rules | Feature tests | Regression tests | Harbor oracle / nop | "
        "Mutants caught | Cheat probes | Fairness issues fixed | Benchmark resolve@k | Attempts | API-equivalent cost |",
        "|---|---|---:|---:|---:|---|---|---|---:|---|---:|---:|", *rows, "",
        f"Total model cost of the run, including proposals and dropped attempts ({len(calls)} calls): "
        f"**${total:.2f}** for {n} valid task(s)" + (f", **${total / n:.2f} per valid task**." if n else ".")
        + " API-equivalent prices; when generated through Claude Code the calls are billed to a Claude plan.", "",
        "## Task details", "", *details,
        "## Failure cases", "",
        "Nothing below was fixed by hand: every failure was either repaired by the pipeline (listed "
        "per task above) or the proposal was dropped.", "",
        f"### Proposals rejected by the novelty gate ({len(rejected)})", "",
        *([f"- `{g['slug']}` ({g['axis']}): " + "; ".join(f"`{k}` found in {', '.join(v[:4])}" for k, v in g["novelty_hits"].items())
           for g in rejected] or ["- none"]), "",
        f"### Tasks that failed validation and were replaced ({len(failed)})", "",
        *([f"- `{f.stem.removeprefix('failed-')}`: {f.read_text().strip().splitlines()[-1]}" for f in failed] or ["- none"]),
        "", "## Manual fixes", "", "None. The packages in `generated_tasks/` are the raw pipeline output.", "",
    ]
    (out / "REPORT.md").write_text("\n".join(lines))
    return out / "REPORT.md"


def _mut(m):
    eq = m.get("equivalent", 0)
    return f"{m['killed']}/{m['viable'] - eq}" + (f" ({eq} equivalent excluded)" if eq else "")
