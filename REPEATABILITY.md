# Repeatability

Every shipped task was run with Harbor 0.25.0 from a fresh copy of the submission (commit `e8962afec2ed`): the `oracle` agent 3 times and the `nop` agent 3 times. Each trial builds the task image from its own Dockerfile.

| Task | oracle rewards | nop rewards | Result |
|---|---|---|---|
| `allow-string-concatenation` | 1.0, 1.0, 1.0 | 0.0, 0.0, 0.0 | pass |
| `inline-depth-layout` | 1.0, 1.0, 1.0 | 0.0, 0.0, 0.0 | pass |
| `max-string-length` | 1.0, 1.0, 1.0 | 0.0, 0.0, 0.0 | pass |
| `value-at-offset` | 1.0, 1.0, 1.0 | 0.0, 0.0, 0.0 | pass |
| `value-prune-empty` | 1.0, 1.0, 1.0 | 0.0, 0.0, 0.0 | pass |

**5/5 tasks gave identical results on every trial** (30 Harbor trials, 8 min).

Rerun it yourself: `uv run python -m factory repeat --source . -k 3`
