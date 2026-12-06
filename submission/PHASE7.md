# Phase 7: submission materials (team-internal, not shipped in the bundle)

Numbers marked `[RUN]` come from the real run's `REPORT.md`. Fill them in after Phase 2-5.
Do not use the dry-run numbers.

## 1. Form fields (Hack2skill, 1024 characters each)

### Prototype brief

CONGNIVISTA Task Factory turns jsoncpp 1.9.8 (pinned SHA) into Harbor 0.25 feature tasks with no human in the loop. Claude proposes 15 features across 5 axes: reader syntax, parser limits, writer format, Value algorithms and cross-module. A novelty gate drops any feature that is already in the base tree, on upstream master or in any of the 846 upstream PRs. For each feature left, the model writes a spec with numbered rules and a gold patch, then writes tests from the spec alone. A task ships only if it passes every gate:
- oracle 1.0 and nop 0.0 in Docker
- at least 80% of mutants killed
- 3 cheat patches all score 0.0
- a fairness audit: tests check only what the spec states
- Harbor baselines on the shipped package

Failures get bounded auto-repair. Tasks that still fail are dropped and logged, never fixed by hand. Regression tests are chosen by gcov coverage of the changed functions. Every model call is logged with tokens and cost, and each task has an evidence.json, all summed up in REPORT.md.

### Tech stack

Python 3.12 (uv). Anthropic API, claude-opus-5-5: generation, structured JSON output, prompt caching. Harbor 0.25.0: task format, oracle/nop/terminus-2 agents. claude-haiku-5-5 via terminus-2: benchmark rollouts. Docker, Ubuntu 24.04, grading with network off. CMake, g++ 13 and jsoncpp's jsontest: runs each test on its own. gcov JSON: picks pass-to-pass tests by coverage. git worktrees, git pickaxe and the GitHub REST API: novelty gate. Our own mutation engine and cheat probes. Development on WSL2.

## 2. Walkthrough video (target 4-5 min, screen recording + voice)

Record the real run (`python -m factory run --run-id final`) in full. Show it sped up and cut, never staged.

| # | Time | On screen | Say (short) |
|---|---|---|---|
| 1 | 0:00-0:20 | Title card: team, track, repo + SHA | Who we are, what we built, on which repo and commit |
| 2 | 0:20-0:50 | TECHNICAL.md flow diagram | The pipeline in one breath: propose, gate, generate, validate, harden |
| 3 | 0:50-1:30 | Terminal: the run starting, proposals, then `novelty_gate.json` with a rejected proposal | Why novelty matters: we check upstream master and all 846 PRs |
| 4 | 1:30-2:20 | Run log sped up: validate, repair, mutation, cheat probes, audit | Each gate in one line. Point at a real repair round, if one happened |
| 5 | 2:20-3:10 | One task: `instruction.md` (rules R1..Rn), a test with `// covers: R3`, `fail_to_pass.json` | Task quality: clear rules, and tests that trace back to the rules |
| 6 | 3:10-3:50 | Live: `harbor run -p generated_tasks/<iid> -a oracle`, then `-a nop` | 1.0 and 0.0 on the shipped package, run fresh |
| 7 | 3:50-4:30 | `REPORT.md` table, `pipeline_run.json` cost, failure-cases section | Evidence: mutation `[RUN]`, cheats 0.0, cost per task `[RUN]`, what failed and why |
| 8 | 4:30-4:50 | README "Check the shipped tasks" commands | How a judge reruns all of it in Docker with one command per task |

Before recording: make the terminal font large, use a clean prompt, and close any window or file with keys in it. Never show the `.env` file.

## 3. Deck (Innodata "IDEA SUBMISSION" template, PDF at most 5 MB)

Plain text and diagrams only. No icons, no AI images. Use real numbers only.

| Template slide | Content |
|---|---|
| Team name | CONGNIVISTA: Aadityaa H (lead), Pulkit Jain, Kanak Malpani. Challenge 01, jsoncpp 1.9.8 |
| Problem | Making agent-coding tasks by hand is slow, and auto-made tasks are often invalid, already solved upstream, or gameable |
| Idea | A factory where every task must prove it is valid, novel, cheat-proof and fair before it ships |
| USP | Five proofs per task, run with no human: oracle/nop, mutation, cheat probes, fairness audit, novelty against 846 PRs. Tests written blind from the spec |
| Features | 5 axes, coverage-picked regressions, auto-repair with limits, cost ledger, one-command rerun |
| Flow diagram | The flow from TECHNICAL.md section 1, redrawn as boxes |
| Wireframes | Real screenshots: the run log, the REPORT.md table, a task folder tree |
| Architecture | Host (WSL2/Linux): factory -> Anthropic API. Docker: network-off grader. Harbor: oracle/nop/terminus-2 |
| Tech | The tech stack text above |
| Cost | `[RUN]` total and per-valid-task cost from pipeline_run.json. API only, no infrastructure cost |
