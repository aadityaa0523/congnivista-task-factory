# Validation report

Run `final` on open-source-parsers/jsoncpp at `8519b8381f3c741ad1421f88237b1deda0b11412` (tag 1.9.8). Generation model: `claude-opus-5-5`. Every number below comes from files in this submission: `evidence/<task>/evidence.json`, `pipeline_run.json` and the per-call usage log `runs/final/calls.jsonl`.

## Results per task

| Task | Variation axis | Rules | Feature tests | Regression tests | Harbor oracle / nop | Mutants caught | Cheat probes | Fairness issues fixed | Benchmark resolve@k | Attempts | API-equivalent cost |
|---|---|---:|---:|---:|---|---|---|---:|---|---:|---:|
| `allow-string-concatenation` | reader-dialect | 13 | 18 | 43 | 1.0 / 0.0 | 10/10 | all blocked | 0 | not run | 1 | $2.26 |
| `inline-depth-layout` | writer-format | 13 | 21 | 21 | 1.0 / 0.0 | 11/12 | all blocked | 0 | not run | 1 | $2.06 |
| `max-string-length` | reader-limits | 12 | 18 | 39 | 1.0 / 0.0 | 11/12 | all blocked | 0 | not run | 2 | $2.82 |
| `value-at-offset` | cross-module | 11 | 22 | 8 | 1.0 / 0.0 | 3/3 | all blocked | 0 | not run | 1 | $0.72 |
| `value-prune-empty` | value-algorithm | 12 | 25 | 8 | 1.0 / 0.0 | 10/11 | all blocked | 0 | not run | 1 | $1.50 |

Total model cost of the run, including proposals and dropped attempts (24 calls): **$13.79** for 5 valid task(s), **$2.76 per valid task**. API-equivalent prices; when generated through Claude Code the calls are billed to a Claude plan.

## Task details

### `open-source-parsers__jsoncpp-allow-string-concatenation`

When enabled, two or more string literals separated only by JSON whitespace are read as one string whose decoded content is the pieces joined in order, like C string literal concatenation. It works in every value position and in object key position. Each piece is decoded on its own, and the joined result is what is stored, compared for duplicate keys and given offsets. When the setting is off, parsing is unchanged.

- Public interface: `CharReaderBuilder settings key "allowStringConcatenation": bool (default false; strictMode and ecma404Mode set false). Accepted by CharReaderBuilder::validate.`
- Regression tests: 43 existing tests that execute the 7 library functions the reference solution changes (plus 9 feature tests that check unchanged defaults)
- Rules covered by at least one hidden test: 13/13
- Fairness audit: 0 issue(s) found and fixed in the statement

### `open-source-parsers__jsoncpp-inline-depth-layout`

When inlineDepth is d >= 0, every array or object at nesting depth >= d (the root is depth 0) is written on a single line, along with everything inside it. Inline arrays use the writer's existing one-line array form, and inline objects use the matching brace form with the configured colon symbol. Containers holding comments that would be emitted are never inlined. Shallower containers keep the existing layout rules.

- Public interface: `StreamWriterBuilder settings key "inlineDepth": int (default -1 = disabled).`
- Regression tests: 21 existing tests that execute the 8 library functions the reference solution changes (plus 4 feature tests that check unchanged defaults)
- Rules covered by at least one hidden test: 13/13
- Fairness audit: 0 issue(s) found and fixed in the statement

### `open-source-parsers__jsoncpp-max-string-length`

Puts an upper bound on the decoded byte length of string values and, separately, of object keys. The first violation in document order stops the parse with a dedicated error whose offsets cover the offending string token. Length is measured after escape decoding, in UTF-8 bytes. Settings that are negative or not integers are rejected when the reader is built.

- Public interface: `CharReaderBuilder settings keys "maxStringLength": unsigned int and "maxKeyLength": unsigned int (both default 0 = unlimited; strictMode does not change them).`
- Regression tests: 39 existing tests that execute the 5 library functions the reference solution changes (plus 5 feature tests that check unchanged defaults)
- Rules covered by at least one hidden test: 12/12
- Fairness audit: 0 issue(s) found and fixed in the statement
- Repair 2: The reference implementation is correct. The three failing tests (lengthIsDecodedUtf8Bytes, valueLimitIgnoresKeys, nestedKeys) are test bugs. The statement has the same bug. The JSON unicode escapes the tests depend on (é, and the surrogate pair 😀) were turned into literal UTF-8 characters (é, 😀) in both the test source and the statement. So the test documents contain a 2-byte literal é instead of the 6-character escape. The expected offsets were written for the escaped form: a quoted é is 8 bytes (offsets 0..8), and {"key":"é"} has its error at 7..15. They are therefore wrong for the literal form: a quoted é is 4 bytes, the surrogate case expects 0..14, and the escaped double-é key expects 1..15. The fix rewrites the tests to build each \uXXXX escape at runtime with a helper, uEsc(), that joins a backslash, 'u' and hex digits. Raw UTF-8 bytes are built with static_cast<char>. No \u or \x sequence remains in the source to be rewritten again. Every expected offset is unchanged and now matches the actual input. The statement's R4 and Example 2 are rewritten to describe the escape sequences explicitly. No gold edits are needed.

### `open-source-parsers__jsoncpp-value-at-offset`

Uses the [start, limit) source offsets that CharReader records on every parsed Value. It returns the deepest value in the subtree whose range contains the given byte offset, or nullptr. Offsets that fall in keys, punctuation or whitespace of a container map to that container. Values without positions (start == limit) are transparent, so their children are still searched. Typical use is mapping an editor cursor back to a parsed value.

- Public interface: `Value const* Value::findAtOffset(ptrdiff_t offset) const; Value* Value::findAtOffset(ptrdiff_t offset);`
- Regression tests: 8 existing tests that execute the 0 library functions the reference solution changes
- Rules covered by at least one hidden test: 11/11
- Fairness audit: 0 issue(s) found and fixed in the statement

### `open-source-parsers__jsoncpp-value-prune-empty`

Removes, recursively and bottom-up, object members and array elements whose values match the selected categories: nulls, empty arrays, empty objects and empty strings. Children are pruned first, so a container that becomes empty is itself removed when its category is selected. Array elements are compacted in order. The receiver itself is never removed. The return value counts every removed member or element.

- Public interface: `enum PruneOption { pruneNulls = 1, pruneEmptyArrays = 2, pruneEmptyObjects = 4, pruneEmptyStrings = 8 }; ArrayIndex Value::prune(unsigned options); // returns number of removed members/elements`
- Regression tests: 8 existing tests that execute the 0 library functions the reference solution changes
- Rules covered by at least one hidden test: 12/12
- Fairness audit: 0 issue(s) found and fixed in the statement

## Failure cases

Nothing below was fixed by hand: every failure was either repaired by the pipeline (listed per task above) or the proposal was dropped.

### Proposals rejected by the novelty gate (2)

- `value-contains-pattern` (value-algorithm): `contains` found in base tree, upstream master, commit after base, PR #1735
- `path-quoted-keys` (cross-module): `toString` found in base tree, upstream master, commit after base, PR #1686; `kindKey` found in base tree, upstream master

### Tasks that failed validation and were replaced (2)

- `align-member-values`: RuntimeError: mutation score 0.333 still below 0.8 after strengthening the tests
- `natural-order-compare`: RuntimeError: mutation score 0.778 still below 0.8 after strengthening the tests

## Manual fixes

None. The packages in `generated_tasks/` are the raw pipeline output.
