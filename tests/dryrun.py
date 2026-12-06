"""End-to-end pipeline run with a stand-in model (no API key, no cost):
python -m tests.dryrun   -> outputs under runs/dryrun/out/, never the real submission folders."""
import json
import shutil

from factory import config, llm, pipeline
from tests.selftest import GOLD_EDITS, TESTS

OUT = config.RUNS / "dryrun" / "out"

PROPOSAL = {"slug": "empty-container-check", "title": "Value::isEmptyContainer",
            "axis": "value-algorithm", "public_api": "bool Json::Value::isEmptyContainer() const",
            "summary": "Report whether a value is an array or object with no elements.",
            "rules_sketch": ["R1 empty array/object -> true", "R2 non-empty -> false", "R3 scalars -> false"],
            "integration_points": ["Value::empty"], "why_hard": "stand-in", "novelty_terms": ["isEmptyContainer"]}

INSTRUCTION = """# Value::isEmptyContainer

## Public interface
`bool Json::Value::isEmptyContainer() const;` declared in include/json/value.h.

## Required behaviour
- R1: returns true for an array or object with no elements.
- R2: returns false for an array or object with at least one element.
- R3: returns false for null, numbers, strings and booleans.
"""

ANSWERS = {
    "propose": {"proposals": [PROPOSAL]},
    "spec_gold": {"title": PROPOSAL["title"], "instruction_md": INSTRUCTION,
                  "rules": [{"id": f"R{i}", "text": t} for i, t in enumerate(PROPOSAL["rules_sketch"], 1)],
                  "gold_edits": GOLD_EDITS},
    "tests": {"test_code": TESTS},
    "fairness_audit": {"issues": [], "revised_instruction_md": ""},
}


def fake_ask_json(ledger, task, step, system, user, schema, effort="high", model=None):
    if step not in ANSWERS:
        raise RuntimeError(f"dry run has no stand-in answer for step {step!r}")
    usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
    ledger.add(task, {"task": task, "step": step, "model": "stand-in", "request_id": None,
                      "wall_seconds": 0, "usage": usage, "cost_usd": 0.0, "prompt_sha256": "dryrun"})
    return json.loads(json.dumps(ANSWERS[step]))


if __name__ == "__main__":
    llm.ask_json = fake_ask_json
    if OUT.exists():
        shutil.rmtree(OUT)
    (config.RUNS / "dryrun" / "proposals.json").unlink(missing_ok=True)
    config.OUT, config.OUT_TASKS = OUT, OUT / "generated_tasks"
    res = pipeline.Run("dryrun", bench=False, concurrency=1).run(n=1)
    assert len(res) == 1, res
    iid = res[0]["instance_id"]
    ev = json.loads((OUT / "evidence" / iid / "evidence.json").read_text())
    run_log = json.loads((OUT / "pipeline_run.json").read_text())
    print("package:", sorted(p.name for p in (OUT / "generated_tasks" / iid).iterdir()))
    print("harbor:", {k: v.get("reward") for k, v in ev["harbor_baseline"].items()},
          "mutation:", ev["mutation"]["score"], "cheats blocked:", ev["tamper"]["all_blocked"])
    print("pipeline_run.json task:", run_log["tasks"][0])
    assert ev["harbor_baseline"]["oracle"]["reward"] == 1.0 and ev["harbor_baseline"]["nop"]["reward"] == 0.0
    from factory import bundle, report
    rep = report.build("dryrun", out=OUT).read_text()
    assert "| `empty-container-check` | value-algorithm |" in rep and "$0.00 per valid task" in rep, rep
    dest, zip_path = bundle.build("dryrun", team="DRYRUN", out=OUT)
    shipped = {p.parent.name for p in dest.rglob("task.toml")}
    assert shipped == {iid}, shipped  # no staging or mutant packages leak into the submission
    print("report + bundle:", zip_path)
    print("dry run passed")
