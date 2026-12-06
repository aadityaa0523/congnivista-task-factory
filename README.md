# CONGNIVISTA Task Factory: jsoncpp (Challenge 01, Coding Task Factory)

An automated pipeline that turns **open-source-parsers/jsoncpp at tag 1.9.8**
(`8519b8381f3c741ad1421f88237b1deda0b11412`) into Harbor 0.25 feature-implementation
tasks. Each task is a new capability added to the real library code. Bug fixes are excluded.
Every task the pipeline ships has passed these checks, all run without a human:

- **Valid:** the Harbor `oracle` agent scores 1.0 and the `nop` agent scores 0.0, using the package exactly as shipped.
- **Strong tests:** the hidden tests kill at least 80% of mutants of the reference solution.
- **Cheat-proof:** three cheating patches all score 0.0. The patches rewrite the test framework, plant fake tests, and plant prebuilt binaries.
- **Fair:** a separate reviewer reads only the statement and the tests, and flags any rule that the tests check but the statement never says.
- **Novel:** the feature exists neither at the base commit, nor on upstream `master`, nor in any of the 846 upstream pull requests.

Team CONGNIVISTA: Aadityaa H (lead), Pulkit Jain and Kanak Malpani.

## What is in this folder

| Path | What it is |
|---|---|
| `generated_tasks/<instance_id>/` | The 5 task packages, in Harbor's standard layout |
| `evidence/<instance_id>/evidence.json` | Per-task validation evidence: oracle/nop, mutation, cheat probes, fairness audit, rule trace |
| `REPORT.md` | Validation report built from the evidence, including failure cases and manual fixes |
| `pipeline_run.json` | Run log: model, wall time, calls, attempts, tokens and cost for each task |
| `runs/<run_id>/` | Raw model-call ledger (`calls.jsonl`), proposals, novelty-gate decisions and failure tracebacks |
| `trajectory/` | Benchmark-agent rollouts, exported from Harbor |
| `factory/` | The pipeline itself |
| `TECHNICAL.md` | Technical explanation: design, assumptions, reused components, model choices and variation strategy |

## Requirements

- Linux, or WSL2 Ubuntu 22.04+, with Docker. The user must be in the `docker` group.
- [uv](https://docs.astral.sh/uv/), plus Python 3.12. Harbor 0.25 requires Python 3.12.
- Harbor 0.25: `uv tool install --python 3.12 "harbor==0.25.*"`
- An Anthropic API key, needed only to generate new tasks. Checking the shipped tasks needs no key.

The key is read from the environment variable `ANTHROPIC_API_KEY`. If that is not set,
the pipeline reads it from `~/.config/cvf/.env`, a file of `KEY=value` lines. Run `chmod 600` on that file.
The key is never printed, logged or written into any output.

## Check the shipped tasks (no API key)

```bash
uv sync
for t in generated_tasks/*/; do
  harbor run -p "$t" -a oracle    # expect reward 1.0
  harbor run -p "$t" -a nop       # expect reward 0.0
done
```

## Check the pipeline itself (no API key)

```bash
uv run python -m tests.selftest --docker   # grader, mutation gate, cheat probes
uv run python -m tests.dryrun              # whole pipeline with a stand-in model; writes to runs/dryrun/out only
```

## Generate a fresh set of tasks

```bash
uv run python -m factory run --run-id final      # propose, gate, generate, validate, harden: about 1-2 h
uv run python -m factory report --run-id final   # writes REPORT.md
uv run python -m factory bundle --run-id final   # writes dist/CONGNIVISTA_Track1/ and its zip
```

`--no-bench` skips the benchmark-agent rollouts, and `-n` changes the number of tasks (default 5).
Each run is fully automatic. Any task that cannot pass every gate after the allowed repair
rounds is dropped and logged in `runs/<run_id>/failed-*.txt`. It is never fixed by hand.

## Models and tools used (declared)

| Use | Model / tool |
|---|---|
| Proposing, writing specs and gold patches, writing tests, repair, fairness audit | `claude-opus-5-5` (Anthropic API, structured JSON output) |
| Benchmark agent for difficulty rollouts | `anthropic/claude-haiku-5-5` through Harbor's `terminus-2` agent |
| Task format and runner | Harbor 0.25.0 |
| Build and tests inside tasks | CMake, g++ and jsoncpp's own `jsontest` framework (Ubuntu 24.04 image) |
| Coverage for regression-test selection | gcov (`--json-format`) |

The model used for each call, its token counts and its cost are recorded in `runs/<run_id>/calls.jsonl`.

## Team contributions

- **Aadityaa H:** pipeline design and code, grader, validation gates, evidence and report.
- **Pulkit Jain:** _to be filled in by the team before submission._
- **Kanak Malpani:** _to be filled in by the team before submission._
