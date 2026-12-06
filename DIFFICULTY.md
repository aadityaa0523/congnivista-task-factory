# Difficulty check

Each shipped task was attempted by Claude Code (headless) from `instruction.md` alone, in a plain copy of jsoncpp at the base commit: no git history, no hidden tests, no reference patch. The solver has file tools only (Read, Edit, Write, Glob, Grep), so it cannot compile or run code. Its patch is then graded by the task's own hidden tests in Docker, exactly like the oracle.

| Task | `claude-haiku-5-5` solved | `claude-opus-5-5` solved | Feature tests passed per attempt |
|---|---|---|---|
| `allow-string-concatenation` | 3/3 | 1/1 | 18/18, 18/18, 18/18, 18/18 |
| `inline-depth-layout` | 3/3 | 1/1 | 21/21, 21/21, 21/21, 21/21 |
| `max-string-length` | 3/3 | 1/1 | 18/18, 18/18, 18/18, 18/18 |
| `value-at-offset` | 3/3 | 1/1 | 22/22, 22/22, 22/22, 22/22 |
| `value-prune-empty` | 3/3 | 1/1 | 25/25, 25/25, 25/25, 25/25 |

20 attempts, 27 min. A task is solved only at reward 1.0: every hidden feature test and every regression test passes.

**What this shows:** every statement is complete enough that a small model, without a compiler, implements the feature correctly first time, so no hidden rule is left unstated. It also shows these five tasks are not hard benchmarks for current models. The pipeline's hardening step (Harbor `terminus-2` with `claude-haiku-5-5`, then one hardening round for any task solved 2 or more times out of 3) raises difficulty, but it needs an API key and did not run for this submission.

Rerun it: `uv run python -m factory difficulty` (uses your Claude Code sign-in).
