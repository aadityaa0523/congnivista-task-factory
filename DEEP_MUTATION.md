# Exhaustive mutation check

The pipeline's mutation gate grades a sample of 12 mutants per task. This check grades **every** mutant our engine can make of each shipped reference patch, against the shipped hidden tests (no model call). Mutants that do not build, or that make the test run hang past its time limit, are not counted.

| Task | Mutants generated | Counted | Killed | Score |
|---|---:|---:|---:|---:|
| `allow-string-concatenation` | 16 | 14 | 14 | 100% |
| `inline-depth-layout` | 55 | 44 | 38 | 86% |
| `max-string-length` | 12 | 12 | 11 | 92% |
| `value-at-offset` | 9 | 3 | 3 | 100% |
| `value-prune-empty` | 36 | 30 | 29 | 97% |
| **All** | 128 | 103 | 95 | **92%** |

## Surviving mutants

- `inline-depth-layout` src/lib_json/json_writer.cpp:1133: `return false;` -> `return true;`
- `inline-depth-layout` src/lib_json/json_writer.cpp:878: `depth_ = 0;` -> `//   depth_ = 0;`
- `inline-depth-layout` src/lib_json/json_writer.cpp:1247: `int inlineDepth = -1;` -> `int inlineDepth = -2;`
- `inline-depth-layout` src/lib_json/json_writer.cpp:874: `inlineDepth_(inlineDepth), depth_(0) {}` -> `inlineDepth_(inlineDepth), depth_(1) {}`
- `inline-depth-layout` src/lib_json/json_writer.cpp:1256: `inlineDepth = -1;` -> `inlineDepth = -2;`
- `inline-depth-layout` src/lib_json/json_writer.cpp:1032: `++depth_;` -> `--depth_;`
- `max-string-length` src/lib_json/json_reader.cpp:867: `char buffer[64];` -> `char buffer[65];`
- `value-prune-empty` src/lib_json/json_value.cpp:1335: `return true;` -> `return false;`

Rerun it: `uv run python -m factory deepmut`
