"""python -m factory run|report|bundle ..."""
import argparse
import os
import time

from . import pipeline


def main():
    ap = argparse.ArgumentParser(prog="factory")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="generate, validate and benchmark the tasks")
    r.add_argument("--run-id", default=time.strftime("run-%Y%m%d-%H%M%S"))
    r.add_argument("--no-bench", action="store_true")
    r.add_argument("--concurrency", type=int, default=3)
    r.add_argument("-n", type=int, default=5)
    rp = sub.add_parser("report", help="write REPORT.md from a run's evidence")
    rp.add_argument("--run-id", required=True)
    bp = sub.add_parser("bundle", help="assemble dist/<TEAM>_Track1/ and its zip")
    bp.add_argument("--run-id", required=True)
    rr = sub.add_parser("repeat", help="run Harbor oracle/nop k times on every shipped task")
    rr.add_argument("--source", default=".", help="a copy of the submission, e.g. a fresh clone")
    rr.add_argument("-k", type=int, default=3)
    sub.add_parser("deepmut", help="grade every possible mutant of each shipped gold patch")
    dp = sub.add_parser("difficulty", help="Claude Code attempts each shipped task from its statement")
    dp.add_argument("--only", help="one task (substring of its name); writes under runs/difficulty/")
    dp.add_argument("-k", type=int, nargs=2, default=[3, 1], metavar=("HAIKU", "OPUS"))
    a = ap.parse_args()
    if a.cmd == "difficulty":
        from . import solve
        solve.build(k=tuple(a.k), only=a.only)
    if a.cmd == "deepmut":
        from . import deepmut
        print("mutation score:", deepmut.build()["score"])
    if a.cmd == "repeat":
        from . import repeat
        print("all pass:", repeat.build(a.source, a.k)["all_pass"])
    if a.cmd == "report":
        from . import report
        print(report.build(a.run_id))
    if a.cmd == "bundle":
        from . import bundle
        print(*bundle.build(a.run_id))
    if a.cmd == "run":
        from . import llm
        bench = not a.no_bench
        if bench and not os.environ.get("ANTHROPIC_API_KEY"):
            print("no ANTHROPIC_API_KEY: skipping the Harbor benchmark rollouts (terminus-2 needs an API key)")
            bench = False
        print(f"generation backend: {llm.backend()}")
        res = pipeline.Run(a.run_id, bench=bench, concurrency=a.concurrency).run(a.n)
        print(f"{len(res)} valid task(s) written to generated_tasks/")


if __name__ == "__main__":
    main()
