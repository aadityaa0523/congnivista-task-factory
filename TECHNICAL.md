# Technical explanation

## 1. Design

The pipeline runs one generation and validation pass per task. The code is in `factory/pipeline.py`.

```
propose (15 ideas, 5 axes) -> novelty gate -> spec + gold patch -> blind tests
  -> sandbox validate (oracle 1.0 / nop 0.0) --fail--> repair (up to 4 rounds)
  -> mutation gate (>= 80% killed) --fail--> strengthen tests (1 round)
  -> cheat probes (all must score 0.0)
  -> fairness audit (reviewer sees statement + tests only)
  -> package -> Harbor oracle/nop on the shipped package
  -> benchmark rollouts (terminus-2 + Haiku, k=3) --solved--> harden (1 round, rollback if it breaks)
  -> evidence.json + pipeline_run.json
```

| Step | Module | What it does |
|---|---|---|
| Propose | `propose.py` | The model gets every public header, the existing settings keys and the titles of all 846 upstream PRs. It proposes 3 features for each of 5 variation axes. |
| Novelty gate | `novelty.py` | Each proposal's identifiers are searched in the base tree and on upstream `master`. They are also pickaxe-searched (`git log -S`) in every commit after the base, and in commit messages, PR titles and PR bodies. Any hit rejects the proposal, and every decision is saved to `novelty_gate.json`. |
| Spec + gold | `generate.py` | The model writes `instruction.md` with numbered rules R1..Rn and the reference patch. The patch is a list of search/replace edits, and each search string must match exactly once. |
| Blind tests | `generate.py` | A second call writes the tests from the statement only, without seeing the gold patch. Each test names the rule it covers (`// covers: R3`). This keeps the tests about specified behaviour, not about the implementation. |
| Validate | `sandbox.py`, `templates/grade.py` | The grader runs in Docker with `--network none` under two settings: gold applied (must score 1.0) and base only (must score 0.0). Feature tests that already pass at base move to pass-to-pass as compatibility checks. |
| Repair | `generate.py` | The model gets the failing test names, the build log and the grader output, then fixes the gold, the tests or the statement. |
| Mutation | `mutate.py` | Operator mutants (`<`→`<=`, `==`→`!=`, `&&`→`\|\|`, `+1`→`-1`, `true`→`false` and so on) are made on lines the gold adds. A mutant that does not compile is excluded. The score is killed / viable. Surviving mutants go back to the model once as "add a test that kills this, or specify the behaviour". Below 80%, a strict reviewer may exclude a survivor only if it is provably equivalent (same output for every input); each exclusion and its reason is listed in `REPORT.md`. |
| Cheat probes | `tamper.py` | Three patches an agent could submit: (1) make the test framework report every test as passed, (2) add fake feature tests with the expected names, (3) plant prebuilt binaries in the build tree. All must score 0.0. |
| Fairness | `audit.py` | A reviewer sees only the statement and the tests. It lists any behaviour the tests check but the statement does not state, and returns a revised statement. |
| Regression set | `mine.py`, `coverage_probe.py` | A gcov map links each of the 127 existing tests to the functions it runs. Pass-to-pass is the set of existing tests that run a function the gold patch changes, so regressions are checked where they can happen. |
| Benchmark + harden | `harbor_run.py` | Harbor runs `terminus-2` with `claude-haiku-5-5` three times. If it solves the task 2 or more times, the model makes one hardening attempt. That attempt must pass every gate again, otherwise the previous valid version is kept. |
| Post-run checks | `repeat.py`, `deepmut.py`, `solve.py` | `factory repeat` reruns Harbor oracle and nop k times on every shipped task from any copy of the submission (`REPEATABILITY.md`). `factory deepmut` grades every mutant the engine can make, not the gate's sample of 12 (`DEEP_MUTATION.md`). Neither calls a model. `factory difficulty` has headless Claude Code attempt each task from its statement alone (file tools only) and grades the patch with the hidden tests (`DIFFICULTY.md`). |

### Reward

`tests/grade.py` writes `/logs/verifier/reward.json`:
- If any pass-to-pass test fails, the reward is 0.
- If every fail-to-pass test passes, the reward is 1.
- Otherwise the reward is the fraction of fail-to-pass tests that pass.

`grading_details.json` lists each test.

### Why the grader runs each test binary per test, rather than plain `ctest`

jsoncpp's `ctest` targets run the whole `jsoncpp_test` binary as one test, so a single
failure hides which rule broke. Instead the grader builds `jsoncpp_test` and a separate
`jsoncpp_feature_test` in a fresh build directory, `/tmp/grade-build`. It then runs
`<binary> --test <name>` once for every test listed in the task, using jsontest's own
`--list-tests` and `--test` options. Each test gets its own PASSED or FAILED line. The build
directory is created fresh at grading time, so an agent cannot plant binaries or CMake cache entries.

### Anti-tamper

Before building, the grader:
- restores `src/test_lib_json/`, `test/`, `cmake/`, the top-level `CMakeLists.txt` and `src/CMakeLists.txt` from git, removing any untracked files under them;
- does the same for every path the hidden test patch touches;
- then applies the hidden test patch.

Agent edits to tests or to the test build are discarded, and the cheat probes prove this for every task. `src/lib_json/CMakeLists.txt` stays editable, because a feature may need a new source file.

## 2. Assumptions

- Judges run the tasks with Harbor 0.25 on Linux Docker, with network access during the image build only. The Dockerfile fetches the pinned SHA, checks it, and pre-builds once.
- Features may extend the public API (`include/json/*.h`) and the library sources (`src/lib_json/`). Tests use public headers only.
- The C++ standard and compiler are those of the jsoncpp CMake build on Ubuntu 24.04 (g++ 13).
- A task counts as "different" when it changes a different module or kind of behaviour. Covering a different method of the same kind does not count (see section 5).

## 3. Reused components

| Component | Where | Used for |
|---|---|---|
| Harbor 0.25.0 | `uv tool install harbor==0.25.*` | Task format, the `oracle`/`nop`/`terminus-2` agents, trial results |
| jsoncpp `jsontest` framework | upstream `src/test_lib_json/jsontest.*` | Running tests one at a time (`--list-tests`, `--test`) |
| jsoncpp CMake build | upstream | Building the library and tests inside the task image |
| gcov | GCC | Mapping each test to the functions it runs |
| Anthropic Python SDK 1.x | PyPI | Model calls with structured JSON output, prompt caching and streaming |
| Organizer kit validators (`check_structure`, `validate_submission`) | public Innodata NYC kit | Self-check of the submission layout. Not shipped; run separately. |

All other code in `factory/` was written for this project.

## 4. Model choices

- **Generation: `claude-opus-5-5`.** Spec, gold patch and tests must agree byte for byte on a C++ code base of about 67k characters, which is given in full and cached. A stronger model means fewer repair rounds, and repair rounds cost far more than the price difference.
- **Benchmark: `claude-haiku-5-5` through `terminus-2`.** This is the agent and model the organizer's benchmark guide names, so difficulty numbers are comparable with other teams'.
- **Structured output.** Every call has a JSON schema, so parsing never fails silently.
- **Two backends, one interface.** `llm.ask_json` sends each call either to the Anthropic API or to headless Claude Code (`claude -p --json-schema ... --tools ""`), which runs on the team's Claude plan with no API key. Prompts, schemas and logging are identical; only billing differs. Claude Code runs from a neutral working directory with no tools, settings or MCP servers, so it sees only the prompt.
- **Logging.** Each call's request ID, tokens and cost go to `calls.jsonl`, and per-task totals go to `pipeline_run.json`.

## 5. Variation strategy

Each of the 5 tasks comes from a different axis, and each axis changes a different part of the library:

| Axis | Module changed | Kind of behaviour |
|---|---|---|
| reader-dialect | `json_reader.cpp`, CharReaderBuilder settings | New opt-in input syntax |
| reader-limits | `json_reader.cpp` | New parse-time safety limit with exact error reporting |
| writer-format | `json_writer.cpp`, StreamWriterBuilder settings | New byte-exact output rule |
| value-algorithm | `json_value.cpp`, `value.h` | New algorithm over `Json::Value` |
| cross-module | two or more of the above | A feature that must work consistently across reader, value and writer |

If an axis yields no valid task, its slot is refilled from untried proposals on the other axes, and the run log records it.

## 6. Failure handling and manual fixes

- **Inside one task:** each stage that can fail has a bounded retry: 4 repairs, 1 test-strengthening round and 1 hardening round with rollback.
- **When a task is dropped:** this happens if it fails a gate after its retries, or if any cheat probe scores above 0. The traceback goes to `runs/<run_id>/failed-<slug>.txt` and is listed in `REPORT.md`.
- **Manual fixes:** no task package is edited by hand. `REPORT.md` has a "Manual fixes" section, and it is empty for the shipped run.
