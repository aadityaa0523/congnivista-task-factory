"""Pipeline self-test without any model call: python -m tests.selftest [--docker]"""
import json
import subprocess
import sys
import types

from factory import config, generate, mine, mutate, package, repo

GOLD_EDITS = [
    {"path": "include/json/value.h", "search": "  bool empty() const;\n",
     "replace": "  bool empty() const;\n  /// True for an array or object with no elements.\n  bool isEmptyContainer() const;\n"},
    {"path": "src/lib_json/json_value.cpp", "search": "bool Value::empty() const {",
     "replace": "bool Value::isEmptyContainer() const {\n  if (type() != arrayValue && type() != objectValue)\n"
                "    return false;\n  return size() == 0;\n}\n\nbool Value::empty() const {"},
]
TESTS = """class EmptyContainerTest : public JsonTest::TestCase {};

// covers: R1
JSONTEST_FIXTURE_LOCAL(EmptyContainerTest, EmptyArray) {
  JSONTEST_ASSERT(Json::Value(Json::arrayValue).isEmptyContainer());
}

// covers: R1, R2
JSONTEST_FIXTURE_LOCAL(EmptyContainerTest, NonEmptyObject) {
  Json::Value v(Json::objectValue);
  v["a"] = 1;
  JSONTEST_ASSERT(!v.isEmptyContainer());
}

// covers: R3
JSONTEST_FIXTURE_LOCAL(EmptyContainerTest, Scalars) {
  JSONTEST_ASSERT(!Json::Value(0).isEmptyContainer());
  JSONTEST_ASSERT(!Json::Value("").isEmptyContainer());
  JSONTEST_ASSERT(!Json::Value().isEmptyContainer());
}
"""


def fake_task():
    t = types.SimpleNamespace(slug="selftest-empty", iid=f"{config.ORG}__jsoncpp-selftest-empty",
                              title="Value::isEmptyContainer", instruction="# test\n", test_code=TESTS,
                              p={"axis": "value-algorithm"}, rules=[], history=[], attempts=1)
    t.wt = repo.worktree(t.slug)
    assert repo.apply_edits(GOLD_EDITS, t.wt) == []
    t.gold = repo.diff(t.wt)
    return t


def offline():
    repo.ensure_clone()
    t = fake_task()
    assert "+  bool isEmptyContainer() const;" in t.gold and "\r" not in t.gold
    bad = repo.apply_edits([{"path": "src/lib_json/json_value.cpp", "search": "return", "replace": "x"}], t.wt)
    assert bad and "found" in bad[0], bad
    assert generate.test_ids(TESTS) == ["feature::EmptyContainerTest/EmptyArray",
                                        "feature::EmptyContainerTest/NonEmptyObject",
                                        "feature::EmptyContainerTest/Scalars"]
    assert generate.rule_trace(TESTS)["feature::EmptyContainerTest/NonEmptyObject"] == ["R1", "R2"]
    assert generate.decoded_chars("a → b – c") == [] and generate.decoded_chars('source `"é"`') == ["é"]
    assert generate.bad_paths([{"path": "src/test_lib_json/main.cpp"}]) == ["src/test_lib_json/main.cpp"]
    cands = mutate.candidates(t.gold)
    assert len(cands) >= 4 and any("||" in c[3] for c in cands) and any("true" in c[3] for c in cands), cands
    one = "+++ b/src/lib_json/x.cpp\n@@ -1 +1,2 @@\n+  value_.int_ = n + 1;\n"
    assert mutate.candidates(one)[-1][3].startswith("// ")
    changed = repo.changed_old_lines(t.gold)
    assert set(changed) == {"include/json/value.h", "src/lib_json/json_value.cpp"}
    out = config.RUNS / "selftest" / t.iid
    package.write(t, out, generate.test_ids(TESTS), ["jsoncpp_test::ValueTest/null"])
    kit = config.ROOT / "research/organizer_kit_nyc/harness/check_structure.py"  # organizers' checker, not shipped
    if kit.exists():
        r = subprocess.run([sys.executable, str(kit), str(out)], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout
    for f in ("instruction.md", "task.toml", "environment/Dockerfile", "solution/solve.sh", "tests/test.sh",
              "tests/fail_to_pass.json", "tests/pass_to_pass.json"):
        assert (out / f).exists(), f
    claude_code_backend()
    equivalent_mutant_gate()
    print("offline checks passed")
    return t


def equivalent_mutant_gate():
    """Survivors judged equivalent leave the score; a task then passes without a strengthening round."""
    from factory import audit, pipeline
    muts = [{"id": f"m{i}", "path": "x.cpp", "line": i, "from": "<", "to": "<=", "status": s}
            for i, s in enumerate(["killed", "killed", "survived", "survived", "survived"])]
    fake_run = lambda *a, **k: {"mutants": [dict(m) for m in muts], "viable": 5, "killed": 2, "score": 0.4}
    saved = mutate.run, audit.equivalent_mutants
    mutate.run = fake_run
    audit.equivalent_mutants = lambda led, iid, gold, surv: {"m2": "same value", "m3": "same value", "m4": "same"}
    try:
        task = types.SimpleNamespace(slug="eq", iid="eq", gold="", repair=lambda *a: 1 / 0)
        m, _, _ = pipeline.Run("selftest", bench=False).mutation_gate(task, {}, None)
    finally:
        mutate.run, audit.equivalent_mutants = saved
    assert m["score"] == 1.0 and m["equivalent"] == 3 and m["score_raw"] == 0.4, m
    assert [x["status"] for x in m["mutants"]].count("equivalent") == 3


def claude_code_backend():
    """The headless Claude Code backend, against a stand-in `claude` that checks its arguments."""
    import os
    import tempfile
    from pathlib import Path
    from factory import llm
    d = Path(tempfile.mkdtemp())
    fake = d / "claude"
    fake.write_text("""#!/bin/sh
case "$*" in *--json-schema*--system-prompt-file*--tools*) ;; *) echo '{"is_error":true,"result":"bad args"}'; exit 0;; esac
read -r line
echo '{"is_error":false,"structured_output":{"echo":"'"$line"'"},"total_cost_usd":0.0123,
"usage":{"input_tokens":5,"output_tokens":7,"cache_read_input_tokens":11,"cache_creation_input_tokens":0},
"modelUsage":{"claude-opus-5-5":{}},"session_id":"s1"}'
""")
    fake.chmod(0o755)
    env = {k: os.environ.get(k) for k in ("CVF_CLAUDE_BIN", "CVF_BACKEND")}
    os.environ.update(CVF_CLAUDE_BIN=str(fake), CVF_BACKEND="claude-code")
    try:
        led = llm.Ledger(d)
        out = llm.ask_json(led, "t", "probe", "sys", "hello", {"type": "object"})
    finally:
        for k, v in env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
    assert out == {"echo": "hello"}, out
    rec = json.loads((d / "calls.jsonl").read_text())
    assert rec["backend"] == "claude-code" and rec["cost_usd"] == 0.0123 and rec["model"] == "claude-opus-5-5"
    assert led.totals["t"]["n_input_tokens"] == 16, led.totals


def docker(t):
    from factory import pipeline
    run = pipeline.Run("selftest", bench=False)
    run.cov = mine.coverage_map()
    ok, res, pkg = run.validate(t)
    print("validate:", ok, "p2p", len(res.get("p2p", [])), "touched", res["touched_functions"][:5])
    assert ok, json.dumps(pipeline.strip(res), indent=1)
    m = mutate.run(t, pkg, run.dir / "mutants" / t.iid, n=6)
    print("mutation:", m["killed"], "/", m["viable"], "killed;",
          [(x["to"], x["status"]) for x in m["mutants"]])
    assert m["viable"] and m["score"] >= 0.5
    from factory import tamper
    tp = tamper.run(t, pkg, run.dir / "tamper" / t.iid)
    print("cheat probes:", [(p["probe"], p["reward"]) for p in tp["probes"]])
    assert tp["all_blocked"], tp
    print("docker checks passed")


if __name__ == "__main__":
    t = offline()
    if "--docker" in sys.argv:
        docker(t)
