"""propose -> novelty gate -> spec+gold -> blind tests -> validate/repair -> mutation ->
fairness audit -> package -> Harbor oracle/nop -> benchmark resolve@3 -> harden."""
import json
import shutil
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import audit, config, generate, harbor_run, llm, mine, mutate, package, propose, repo, sandbox, tamper


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


class Run:
    def __init__(self, run_id, bench=True, concurrency=3):
        self.dir = config.RUNS / run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.ledger = llm.Ledger(self.dir)
        self.bench, self.concurrency = bench, concurrency

    # -- one validation pass in the sandbox --------------------------------
    def validate(self, task):
        p2p_tests, touched = mine.curated_p2p(task.gold, self.cov, set(self.cov["tests"]))
        f2p = generate.test_ids(task.test_code)
        p2p = [f"jsoncpp_test::{t}" for t in p2p_tests]
        pkg = package.write(task, self.dir / "stage" / task.iid, f2p, p2p)
        with ThreadPoolExecutor(2) as ex:
            fo, fn = ex.submit(sandbox.grade, pkg, True), ex.submit(sandbox.grade, pkg, False)
            oracle, nop = fo.result(), fn.result()
        res = {"oracle": oracle, "nop": nop, "touched_functions": touched}
        if "error" in oracle or "error" in nop or not f2p:
            return False, res, pkg
        if oracle["reward"] != 1.0:
            return False, res, pkg
        # feature tests that already pass at base check backward compatibility: they become
        # regression tests, and the rest must all fail at base
        compat = [t for t in f2p if t not in nop["f2p_failed"]]
        if compat:
            f2p = [t for t in f2p if t not in compat]
            if not f2p:
                return False, res, pkg
            pkg = package.write(task, pkg, f2p, p2p + compat)
        res.update(f2p=f2p, p2p=p2p + compat, compat_tests=compat)
        if nop["p2p_failed"] and set(nop["p2p_failed"]) - set(compat):
            return False, res, pkg
        return True, res, pkg

    def validate_with_repair(self, task, extra=""):
        for i in range(config.MAX_REPAIRS + 1):
            ok, res, pkg = self.validate(task)
            log(f"{task.slug}: validate #{i} -> {'OK' if ok else 'fail'} "
                f"(oracle {res['oracle'].get('reward')}, nop {res['nop'].get('reward')})")
            if ok:
                return res, pkg
            if i == config.MAX_REPAIRS:
                raise RuntimeError("still invalid after repairs")
            task.repair(res["oracle"], res["nop"], extra)
            extra = ""

    def mutation_gate(self, task, res, pkg):
        for rnd in range(2):
            m = mutate.run(task, pkg, self.dir / "mutants" / task.iid)
            log(f"{task.slug}: mutation {m['killed']}/{m['viable']} killed")
            if m["score"] is not None and m["score"] < config.MIN_MUTATION_SCORE:
                # survivors no input can tell apart are excluded, each with its written reason
                survivors = [x for x in m["mutants"] if x["status"] == "survived"]
                eq = audit.equivalent_mutants(self.ledger, task.iid, task.gold, survivors)
                for x in survivors:
                    if x["id"] in eq:
                        x["status"], x["reason"] = "equivalent", eq[x["id"]]
                m["equivalent"] = len(eq)
                m["score_raw"] = m["score"]
                m["score"] = m["killed"] / (m["viable"] - len(eq)) if m["viable"] > len(eq) else None
                log(f"{task.slug}: {len(eq)} equivalent mutant(s) excluded -> "
                    f"{m['killed']}/{m['viable'] - len(eq)} killed")
            if m["score"] is None or m["score"] >= config.MIN_MUTATION_SCORE:
                return m, res, pkg
            if rnd == 1:
                raise RuntimeError(f"mutation score {m['score']:.3f} still below "
                                   f"{config.MIN_MUTATION_SCORE} after strengthening the tests")
            surv = "\n".join(f"- {x['path']}:{x['line']}: `{x['from']}` -> `{x['to']}`"
                             for x in m["mutants"] if x["status"] == "survived")
            extra = ("\n===== Surviving mutants (the tests still pass when the reference "
                     "implementation is changed like this) =====\n" + surv + "\nFor each one, if "
                     "the statement specifies behaviour that tells it apart, add a test that "
                     "kills it; if the behaviour matters but is unspecified, add it to the "
                     "statement and test it; ignore equivalent mutants. Return test_code and "
                     "instruction_md.")
            task.repair(res["oracle"], res["nop"], extra)
            res, pkg = self.validate_with_repair(task)
        return m, res, pkg

    def finish(self, task, res, pkg):
        a = audit.audit(self.ledger, task.iid, task.instruction, task.test_code)
        log(f"{task.slug}: fairness audit found {len(a['issues'])} issue(s)")
        if a["issues"] and a["revised_instruction_md"].strip():
            task.instruction = a["revised_instruction_md"]
        final = package.write(task, config.OUT_TASKS / task.iid, res["f2p"], res["p2p"])
        hb = harbor_run.baseline(final, self.dir / "harbor" / task.iid / f"a{task.attempts}")
        ok = hb["oracle"].get("reward") == 1.0 and hb["nop"].get("reward") == 0.0
        log(f"{task.slug}: harbor oracle={hb['oracle'].get('reward')} nop={hb['nop'].get('reward')}")
        return a, hb, ok, final

    # -- one task, end to end ----------------------------------------------
    def build(self, proposal):
        t0 = time.time()
        task = generate.Task(self.ledger, self.system, proposal)
        ev = {"proposal": proposal}
        log(f"{task.slug}: writing spec and gold")
        task.write_spec_and_gold()
        task.write_tests()
        res, pkg = self.validate_with_repair(task)
        m, res, pkg = self.mutation_gate(task, res, pkg)
        tp = tamper.run(task, pkg, self.dir / "tamper" / task.iid)
        log(f"{task.slug}: cheat probes blocked: {tp['all_blocked']}")
        if not tp["all_blocked"]:
            raise RuntimeError(f"a cheat probe scored above 0: {tp}")
        a, hb, ok, final = self.finish(task, res, pkg)
        if not ok:
            raise RuntimeError(f"harbor baselines wrong: {hb}")
        ev.update(tamper=tp, mutation=m, audit=a, harbor_baseline=hb, validation=strip(res))
        if self.bench:
            for rnd in range(config.MAX_HARDEN + 1):
                b = harbor_run.bench(final, self.dir / "bench" / task.iid / f"round{rnd}")
                log(f"{task.slug}: benchmark resolve@{b['k']} = {b['resolved']}/{b['k']}")
                ev.setdefault("bench_rounds", []).append(summ_bench(b))
                if b["resolved"] <= 1 or rnd == config.MAX_HARDEN:
                    break
                snap = (task.gold, task.test_code, task.instruction, final)
                try:
                    generate.harden(task, b)
                    res2, pkg2 = self.validate_with_repair(task)
                    m2, res2, pkg2 = self.mutation_gate(task, res2, pkg2)
                    a2, hb2, ok2, final2 = self.finish(task, res2, pkg2)
                    if not ok2:
                        raise RuntimeError("hardened task failed harbor baselines")
                    res, m, a, hb, final = res2, m2, a2, hb2, final2
                    ev.update(mutation=m, audit=a, harbor_baseline=hb, validation=strip(res))
                except Exception as e:
                    log(f"{task.slug}: hardening failed ({e}); keeping the previous valid version")
                    task.gold, task.test_code, task.instruction, _ = snap
                    final = package.write(task, config.OUT_TASKS / task.iid, res["f2p"], res["p2p"])
                    break
            harbor_run.export_trajectory(task.iid, b, config.OUT / "trajectory")
            ev["bench"] = summ_bench(b)
        ev.update(trace=generate.rule_trace(task.test_code), rules=task.rules, history=task.history,
                  attempts=task.attempts, wall_seconds=round(time.time() - t0))
        evd = config.OUT / "evidence" / task.iid
        evd.mkdir(parents=True, exist_ok=True)
        (evd / "evidence.json").write_text(json.dumps(ev, indent=1, default=str))
        return {"instance_id": task.iid, "attempts": task.attempts, "wall_seconds": ev["wall_seconds"]}

    def run(self, n=config.N_TASKS):
        repo.ensure_clone()
        sandbox.ensure_image()
        self.cov = mine.coverage_map()
        self.system = generate.system_prompt()
        t0 = time.time()
        props_file = self.dir / "proposals.json"
        if props_file.exists():
            proposals = json.loads(props_file.read_text())
        else:
            proposals = propose.propose(self.ledger)
            props_file.write_text(json.dumps(proposals, indent=1))
        _, gate = propose.select(proposals, n)
        (self.dir / "novelty_gate.json").write_text(json.dumps(gate, indent=1))
        novel = [p for p in proposals if not p["novelty_hits"]]
        queues = {ax: [p for p in novel if p["axis"] == ax] for ax in propose.AXES}
        tried = set()

        def attempt(p):
            tried.add(p["slug"])
            try:
                return self.build(p)
            except Exception as e:
                log(f"{p['slug']}: FAILED: {e}")
                (self.dir / f"failed-{p['slug']}.txt").write_text(traceback.format_exc())
                return None

        def axis_worker(ax):
            for p in queues[ax]:
                r = attempt(p)
                if r:
                    return r
            return None

        # one task per variation axis first; empty axes are skipped
        axes = [ax for ax in propose.AXES if queues[ax]][:n]
        with ThreadPoolExecutor(self.concurrency) as ex:
            results = [r for r in ex.map(axis_worker, axes) if r]
        # an axis that produced nothing is refilled from untried proposals of other axes
        for p in novel:
            if len(results) >= n:
                break
            if p["slug"] not in tried:
                r = attempt(p)
                if r:
                    results.append(r)
        if len(results) < n:
            log(f"only {len(results)} of {n} tasks are valid")
        self.write_run_log(results, time.time() - t0)
        return results

    def write_run_log(self, results, total_s):
        model = config.GEN_MODEL
        shared = self.ledger.totals.get("_pipeline", {})
        tasks = []
        for r in results:
            t = self.ledger.totals.get(r["instance_id"], {})
            tasks.append({"instance_id": r["instance_id"], "model": model,
                          "wall_seconds": r["wall_seconds"], "model_calls": t.get("model_calls", 0),
                          "attempts": r["attempts"], "n_input_tokens": t.get("n_input_tokens", 0),
                          "n_output_tokens": t.get("n_output_tokens", 0),
                          "n_cache_tokens": t.get("n_cache_tokens", 0),
                          "cost_usd": round(t.get("cost_usd", 0), 4)})
        out = {"pipeline": "congnivista/jsoncpp-factory-0.1", "run_id": self.dir.name,
               "base_commit": config.BASE_COMMIT, "generation_model": model,
               "shared_proposal_step": {k: round(v, 4) if isinstance(v, float) else v for k, v in shared.items()},
               "total_wall_seconds": round(total_s), "tasks": tasks,
               "usage_log": f"runs/{self.dir.name}/calls.jsonl"}
        config.OUT.mkdir(parents=True, exist_ok=True)
        (config.OUT / "pipeline_run.json").write_text(json.dumps(out, indent=1))


def strip(res):
    keep = {k: v for k, v in res.items() if k not in ("oracle", "nop")}
    for k in ("oracle", "nop"):
        d = dict(res.get(k) or {})
        d.pop("log", None)
        keep[k] = d
    return keep


def summ_bench(b):
    return {"model": b["model"], "agent": b["agent"], "k": b["k"], "resolved": b["resolved"],
            "rewards": [t["reward"] for t in b["rollouts"]],
            "model_info": [t["model_info"] for t in b["rollouts"]],
            "infra_failures": b["infra_failures"]}
