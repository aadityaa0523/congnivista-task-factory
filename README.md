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
Idea deck: [CONGNIVISTA_Idea_Submission.pdf](submission/deck/CONGNIVISTA_Idea_Submission.pdf).

## At a glance

| Result | What it means |
|---|---|
| **5 / 5** | feature tasks shipped, one from each part of the library, with no manual fixes |
| **30 / 30** | Harbor trials from a fresh clone gave the expected reward (oracle 1.0, nop 0.0) |
| **92%** | of all 103 possible mutants killed by the hidden tests (95 / 103) |
| **15 / 15** | cheat attempts blocked (fake test results, fake tests, planted binaries) |
| **846** | upstream pull requests checked so no task duplicates existing work |
| **$2.76** | per valid task at API prices, dropped attempts included; **$0** actually paid |

## For judges: verify in three steps

```bash
git clone https://github.com/aadityaa0523/congnivista-task-factory && cd congnivista-task-factory
uv sync
harbor run -p generated_tasks/open-source-parsers__jsoncpp-max-string-length -a oracle   # reward 1.0
harbor run -p generated_tasks/open-source-parsers__jsoncpp-max-string-length -a nop      # reward 0.0
```

Each task's Dockerfile clones jsoncpp, checks out `8519b83…` and fails the build if `git rev-parse HEAD`
does not match, so every run starts from the verified baseline. Full checks are listed below.

## How it works

```mermaid
flowchart LR
  A[Propose 15 features<br/>over 5 axes] --> B{Novelty gate<br/>base, master, 846 PRs}
  B -->|new| C[Spec with rules R1..Rn<br/>+ reference patch]
  B -->|exists| X1[Rejected, logged]
  C --> D[Hidden tests written<br/>from the spec only]
  D --> E{Docker: oracle 1.0<br/>nop 0.0}
  E -->|fail| R[Auto-repair<br/>max 4 rounds] --> E
  E -->|pass| F{Mutation gate<br/>at least 80%}
  F -->|fail| X2[Dropped, logged]
  F -->|pass| G{3 cheat probes<br/>all 0.0}
  G --> H{Fairness audit}
  H --> I[Harbor package<br/>+ evidence.json]
```

Design, assumptions, reused components, model choices and variation strategy: [TECHNICAL.md](TECHNICAL.md).

## Results of the submitted run

One unattended run (`final`, 6 Dec 2026, about 2 hours) produced the 5 tasks in `generated_tasks/`.
No task was edited by hand. Full details, failure cases and excluded mutants: [REPORT.md](REPORT.md).

| Task | Part of the library | Rules | Hidden feature tests | Regression tests | Harbor oracle / nop | Mutants killed | Cheat probes blocked |
|---|---|---:|---:|---:|---|---|---|
| `allow-string-concatenation` | reader dialect | 13 | 18 | 43 | 1.0 / 0.0 | 10/10 | 3/3 |
| `max-string-length` | reader limits | 12 | 18 | 39 | 1.0 / 0.0 | 11/12 | 3/3 |
| `inline-depth-layout` | writer format | 13 | 21 | 21 | 1.0 / 0.0 | 11/12 | 3/3 |
| `value-prune-empty` | value algorithm | 12 | 25 | 8 | 1.0 / 0.0 | 10/11 | 3/3 |
| `value-at-offset` | reader + value (cross-module) | 11 | 22 | 8 | 1.0 / 0.0 | 3/3 | 3/3 |

- **Failure cases are real:** 2 of 7 attempted ideas were dropped because their tests killed too few mutants; one task failed its first validation and was repaired automatically. All are logged in `runs/final/`.
- **Repeatable:** every task was rerun with Harbor from a fresh clone, oracle and nop 3 times each: 30 of 30 trials gave the expected reward ([REPEATABILITY.md](REPEATABILITY.md)).
- **Strong tests beyond the gate's sample:** grading every mutant the engine can make, 95 of 103 are killed (92%); the 8 survivors are listed in [DEEP_MUTATION.md](DEEP_MUTATION.md).
- **Fair:** Claude Code solved all 20 attempts (Haiku 5.5 three times and Opus 5.5 once per task) from the statement alone, without a compiler, so every rule the tests check is stated. The tasks are not tuned to be hard: the hardening step (benchmark agent, then one hardening round) needs an API key and did not run. Details: [DIFFICULTY.md](DIFFICULTY.md).
- **Known issue, found after the run:** in `max-string-length`, two JSON escape examples in `instruction.md` were written as the decoded characters (an accented e and an emoji) instead of their source text (escape text, for example `\u00e9`). The words next to them still spell out each escape, and every solver passed. The package is left as generated. The pipeline now tells the model to write escapes as source text, and sends back any statement that contains decoded characters.
- **Cost:** $13.79 at API prices for the whole run, $2.76 per valid task, including dropped attempts. Generated through Claude Code, so $0 was actually paid.

## What is in this folder

| Path | What it is |
|---|---|
| `generated_tasks/<instance_id>/` | The 5 task packages, in Harbor's standard layout |
| `evidence/<instance_id>/evidence.json` | Per-task validation evidence: oracle/nop, mutation, cheat probes, fairness audit, rule trace |
| `REPORT.md` | Validation report built from the evidence, including failure cases and manual fixes |
| `pipeline_run.json` | Run log: model, wall time, calls, attempts, tokens and cost for each task |
| `runs/<run_id>/` | Raw model-call ledger (`calls.jsonl`), proposals, novelty-gate decisions and failure tracebacks |
| `REPEATABILITY.md`, `repeatability.json` | Fresh-clone Harbor reruns of every task (oracle and nop, 3 times each) |
| `DIFFICULTY.md`, `difficulty.json` | Claude Code attempts at each task from its statement alone, graded by the hidden tests |
| `DEEP_MUTATION.md`, `deep_mutation.json` | Every possible mutant of each reference patch, graded against the hidden tests |
| `trajectory/` | Benchmark-agent rollouts, exported from Harbor (only when the optional benchmark runs with an API key) |
| `factory/` | The pipeline itself |
| `TECHNICAL.md` | Technical explanation: design, assumptions, reused components, model choices and variation strategy |

## Requirements

- Linux, or WSL2 Ubuntu 22.04+, with Docker. The user must be in the `docker` group.
- [uv](https://docs.astral.sh/uv/), plus Python 3.12. Harbor 0.25 requires Python 3.12.
- Harbor 0.25: `uv tool install --python 3.12 "harbor==0.25.*"`
- To generate new tasks, one of the two model backends below. Checking the shipped tasks needs neither.

**Model backends.** The pipeline picks one automatically, or you can set `CVF_BACKEND`:

| Backend | When it is used | What it needs |
|---|---|---|
| `claude-code` | No API key is set (the default) | [Claude Code](https://docs.claude.com/en/docs/claude-code) signed in to a Claude plan. Each call runs `claude -p` headless with a JSON schema, no tools and no project settings. |
| `api` | `ANTHROPIC_API_KEY` is set | An Anthropic API key, read from the environment or from `~/.config/cvf/.env` (`KEY=value` lines, `chmod 600`) |

Both backends send the same prompts and schemas, and both log every call the same way.
Keys are never printed, logged or written into any output. The Harbor benchmark rollouts
(terminus-2) need an API key, so they are skipped when none is set.

## Check the shipped tasks (no API key)

```bash
uv sync
for t in generated_tasks/*/; do
  harbor run -p "$t" -a oracle    # expect reward 1.0
  harbor run -p "$t" -a nop       # expect reward 0.0
done
uv run python -m factory repeat --source . -k 3   # same, 3 trials each; writes REPEATABILITY.md
uv run python -m factory deepmut                  # every possible mutant; writes DEEP_MUTATION.md
uv run python -m factory difficulty               # Claude Code solver from the statement; writes DIFFICULTY.md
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
| Proposing, writing specs and gold patches, writing tests, repair, fairness audit | `claude-opus-5-5`, through headless Claude Code (`claude -p --json-schema`) or the Anthropic API |
| Benchmark agent for difficulty rollouts | `anthropic/claude-haiku-5-5` through Harbor's `terminus-2` agent |
| Task format and runner | Harbor 0.25.0 |
| Build and tests inside tasks | CMake, g++ and jsoncpp's own `jsontest` framework (Ubuntu 24.04 image) |
| Coverage for regression-test selection | gcov (`--json-format`) |

The backend and model used for each call, and its token counts, are recorded in `runs/<run_id>/calls.jsonl`. With the `claude-code` backend the calls are billed to the team's Claude plan; `cost_usd` then records what the same tokens would cost on the API.

## Team contributions

- **Aadityaa H:** pipeline design and code, grader, validation gates, evidence and report.
- **Pulkit Jain:** research: rival entries, Harbor 0.25, jsoncpp and the judging criteria.
- **Kanak Malpani:** feature ideas and variation axes for jsoncpp; idea deck and walkthrough video.
