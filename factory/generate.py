"""Turn one proposal into a validated package: spec + gold, blind tests, repair loop."""
import re

from . import config, llm, repo

LIB_FILES = ["include/json/value.h", "include/json/reader.h", "include/json/writer.h",
             "include/json/forwards.h", "include/json/config.h", "src/lib_json/json_reader.cpp",
             "src/lib_json/json_value.cpp", "src/lib_json/json_writer.cpp",
             "src/lib_json/json_valueiterator.inl", "src/lib_json/json_tool.h",
             "src/test_lib_json/jsontest.h"]

ROLE = """You are a senior C++ engineer building evaluation tasks from the jsoncpp library \
(tag 1.9.8). Each task adds one new capability to the real library. You write precise \
specifications, correct reference implementations that follow the existing code style, and \
hidden tests that check only what the specification states. The complete relevant source of \
the base commit follows."""


def system_prompt():
    repo.reset()
    files = "\n\n".join(f"===== {p} =====\n{repo.read(p)}" for p in LIB_FILES)
    return f"{ROLE}\n\n{files}"


EDIT = {"type": "object", "properties": {
    "path": {"type": "string"}, "search": {"type": "string"}, "replace": {"type": "string"}},
    "required": ["path", "search", "replace"], "additionalProperties": False}

SPEC_SCHEMA = {"type": "object", "properties": {
    "title": {"type": "string"},
    "instruction_md": {"type": "string"},
    "rules": {"type": "array", "items": {"type": "object", "properties": {
        "id": {"type": "string"}, "text": {"type": "string"}},
        "required": ["id", "text"], "additionalProperties": False}},
    "gold_edits": {"type": "array", "items": EDIT}},
    "required": ["title", "instruction_md", "rules", "gold_edits"], "additionalProperties": False}

TEST_SCHEMA = {"type": "object", "properties": {"test_code": {"type": "string"}},
               "required": ["test_code"], "additionalProperties": False}

REPAIR_SCHEMA = {"type": "object", "properties": {
    "diagnosis": {"type": "string"},
    "gold_edits": {"type": "array", "items": EDIT},
    "test_code": {"type": "string", "description": "full replacement, or empty to keep"},
    "instruction_md": {"type": "string", "description": "full replacement, or empty to keep"}},
    "required": ["diagnosis", "gold_edits", "test_code", "instruction_md"],
    "additionalProperties": False}

SPEC_RULES = """Write two things.

1. instruction_md: the task statement in Markdown. It is the ONLY information the solver gets, \
so every behaviour a hidden test checks must be stated in it exactly. Use these sections:
   # <title>
   ## Background (2-4 sentences: what is missing and why it is useful)
   ## Public interface (exact declarations: namespace, class, const-ness, header; settings keys \
with type, default and what validate() accepts)
   ## Required behaviour (numbered rules R1..Rn, 8 to 14 rules, each one precise and testable: \
exact output bytes, exact parse results and parse() return values, ordering, positions, empty \
and nested containers, invalid settings, interaction with existing settings)
   ## Compatibility (defaults leave existing behaviour byte-for-byte unchanged)
   Write every JSON escape as its source text (for example `"\\u00e9"` or `"\\n"`), never as the \
decoded character: the statement must show the exact bytes the parser reads.
   ## Examples (2-4 short input/output examples consistent with the rules)
   Do not mention tests, test files or a reference solution. Do not prescribe an algorithm or \
private helpers. Never require exact human-readable error message wording.
   Also return the same rules as a list (id "R1".., text).

2. gold_edits: the reference implementation as search/replace edits to the library. Each \
`search` must be copied exactly (whitespace included) from the source above and occur exactly \
once in that file; `replace` is the new text. To create a new file use an empty `search` (avoid \
new files unless needed). Follow the existing style, keep defaults unchanged, update \
setDefaults()/validate() when you add settings keys. Never edit src/test_lib_json/ or test/."""

TEST_RULES = """Write the hidden feature tests for the task statement below. The test writer \
(you) sees only the statement, exactly like the solver.

Output `test_code`: C++ placed between this fixed header and a fixed main() footer:
----
{head}
----
Declare fixture classes (`class SomethingTest : public JsonTest::TestCase {{}};`) and write \
14 to 24 tests with `JSONTEST_FIXTURE_LOCAL(Fixture, name)`. Directly above each test put one \
comment line `// covers: R<n>[, R<m>...]`. Rules:
- Every rule R1..Rn is covered by at least one test; include several tests where rules interact.
- Assert only what the statement explicitly says. No assertions on unspecified details \
(error message wording, unspecified whitespace, unspecified order).
- Use only the public API from include/json (json/json.h is included). Parse with \
Json::CharReaderBuilder / newCharReader, write with Json::StreamWriterBuilder / \
Json::writeString. Use JSONTEST_ASSERT, JSONTEST_ASSERT_EQUAL(expected, actual), \
JSONTEST_ASSERT_STRING_EQUAL(expected, actual).
- Each test is small, deterministic and independent; build values in the test itself."""

REPAIR_RULES = """The package failed validation. For each failure decide who is wrong: the \
reference implementation (does not do what the statement says), the test (asserts something \
the statement does not say, or has a C++ mistake), or the statement (ambiguous or incomplete). \
Fix the right party:
- gold_edits: search/replace edits applied ON TOP of the current reference implementation \
(the current tree = base + the gold diff shown below; copy `search` text from that tree).
- test_code: the full corrected test code (same header/footer contract), or "" to keep it.
- instruction_md: the full corrected statement, or "" to keep it.
Keep the feature the same; do not weaken it to make failures disappear. Tests must still fail \
on the unmodified base library."""


def feature_test_file(test_code):
    return ((config.TEMPLATES / "feature_head.cpp").read_text() + test_code.strip() + "\n"
            + (config.TEMPLATES / "feature_tail.cpp").read_text())


def test_ids(test_code):
    return [f"feature::{f}/{n}" for f, n in re.findall(r"JSONTEST_FIXTURE_LOCAL\(\s*(\w+)\s*,\s*(\w+)\s*\)", test_code)]


def rule_trace(test_code):
    """{test_id: [rule ids]} from the `// covers:` comments."""
    trace = {}
    for m in re.finditer(r"//\s*covers:\s*([R\d,\s]+)\n\s*JSONTEST_FIXTURE_LOCAL\(\s*(\w+)\s*,\s*(\w+)\s*\)", test_code):
        trace[f"feature::{m.group(2)}/{m.group(3)}"] = re.findall(r"R\d+", m.group(1))
    return trace


# typographic characters a statement may use; anything else non-ASCII is usually a decoded JSON escape
TYPOGRAPHIC = set("→←↔–—…‘’“”•×≤≥≠±·")


def decoded_chars(text):
    """Non-ASCII characters in a statement that are not typography (e.g. an escape the model meant as source)."""
    return sorted({c for c in text if ord(c) > 127 and c not in TYPOGRAPHIC})


def bad_paths(edits):
    return [e["path"] for e in edits if e["path"].startswith(("src/test_lib_json", "test/"))]


class Task:
    def __init__(self, ledger, system, proposal):
        self.ledger, self.system, self.p = ledger, system, proposal
        self.slug = proposal["slug"]
        self.iid = f"{config.ORG}__jsoncpp-{self.slug}"
        self.wt = repo.worktree(self.slug)
        self.attempts = 1          # generate-and-check cycles; the first generation is cycle 1
        self.history = []

    def ask(self, step, user, schema, effort="high"):
        return llm.ask_json(self.ledger, self.iid, step, self.system, user, schema, effort=effort)

    # -- gold --------------------------------------------------------------
    def set_gold(self, edits, base_patch=""):
        repo.reset(self.wt)
        repo.apply_patch(self.wt, base_patch)
        bad = bad_paths(edits)
        problems = [f"edit touches a test path: {p}" for p in bad] or repo.apply_edits(edits, self.wt)
        if problems:
            repo.reset(self.wt)
            repo.apply_patch(self.wt, base_patch)
        self.gold = repo.diff(self.wt)
        return problems

    def write_spec_and_gold(self):
        import json
        out = self.ask("spec_gold", f"Feature proposal:\n{json.dumps(self.p, indent=1)}\n\n{SPEC_RULES}", SPEC_SCHEMA)
        self.title, self.instruction, self.rules = out["title"], out["instruction_md"], out["rules"]
        problems = self.set_gold(out["gold_edits"])
        if problems or not self.gold.strip():
            self.attempts += 1
            fix = self.ask("gold_fix", f"Feature proposal:\n{json.dumps(self.p, indent=1)}\n\n"
                           f"Task statement:\n{self.instruction}\n\nYour edits:\n"
                           f"{json.dumps(out['gold_edits'], indent=1)}\n\nThey could not be applied:\n"
                           + "\n".join(problems or ["they change nothing"])
                           + "\nReturn the complete corrected set of edits against the base source "
                           "(each search copied exactly from the source and unique in its file).",
                           {"type": "object", "properties": {"gold_edits": SPEC_SCHEMA["properties"]["gold_edits"]},
                            "required": ["gold_edits"], "additionalProperties": False})
            problems = self.set_gold(fix["gold_edits"])
            if problems or not self.gold.strip():
                raise RuntimeError("gold edits do not apply: " + "; ".join(problems))
        odd = decoded_chars(self.instruction)
        if odd:
            self.attempts += 1
            fix = self.ask("statement_fix", f"Task statement:\n{self.instruction}\n\nIt contains the characters "
                           f"{' '.join(map(repr, odd))}. Where one stands for a JSON escape or other source text, "
                           "write the source text instead (for example \\u00e9). Change nothing else.",
                           {"type": "object", "properties": {"instruction_md": {"type": "string"}},
                            "required": ["instruction_md"], "additionalProperties": False})
            self.instruction = fix["instruction_md"]

    # -- tests -------------------------------------------------------------
    def write_tests(self):
        head = (config.TEMPLATES / "feature_head.cpp").read_text()
        out = self.ask("tests", TEST_RULES.format(head=head) + "\n\n===== Task statement =====\n"
                       + self.instruction, TEST_SCHEMA)
        self.test_code = out["test_code"]

    # -- repair ------------------------------------------------------------
    def repair(self, oracle, nop, extra=""):
        self.attempts += 1
        user = (f"{REPAIR_RULES}\n\n===== Task statement =====\n{self.instruction}\n\n"
                f"===== Current reference implementation (diff vs base) =====\n{self.gold}\n\n"
                f"===== Current test code =====\n{self.test_code}\n\n"
                f"===== Result with the reference implementation applied =====\n{summarize(oracle)}\n\n"
                f"===== Result on the unmodified base =====\n{summarize(nop)}\n{extra}")
        out = self.ask("repair", user, REPAIR_SCHEMA)
        self.history.append({"attempt": self.attempts, "diagnosis": out["diagnosis"]})
        if out["gold_edits"]:
            problems = self.set_gold(out["gold_edits"], base_patch=self.gold)
            if problems:
                self.history[-1]["edit_problems"] = problems
        if out["test_code"].strip():
            self.test_code = out["test_code"]
        if out["instruction_md"].strip():
            self.instruction = out["instruction_md"]


def summarize(d):
    if d is None:
        return "(not run)"
    if "error" in d:
        return "No grade produced: " + d["error"][-2500:]
    lines = [f"reward={d['reward']} F2P {d['f2p_passed']}/{d['f2p_total']} P2P {d['p2p_passed']}/{d['p2p_total']}"]
    if d.get("build_failed"):
        lines.append("BUILD FAILED: " + ", ".join(d["build_failed"]))
    if d.get("f2p_failed"):
        lines.append("failing feature tests: " + ", ".join(d["f2p_failed"]))
    if d.get("p2p_failed"):
        lines.append("failing regression tests: " + ", ".join(d["p2p_failed"]))
    if d.get("log"):
        lines.append("log (non-passing lines):\n" + d["log"][-6000:])
    return "\n".join(lines)


HARDEN_RULES = """The benchmark model (a small coding agent) solved this task in {solved} of {k} \
attempts, so it is too easy. Make it harder while keeping it the SAME capability and fully fair:
- Add 3 to 6 new rules (continue the numbering) that deepen the feature: interactions with \
existing settings, nesting, boundaries, ordering, invalid inputs, error results. Each must be \
precise, testable and something a hasty implementation would get wrong.
- Return gold_edits ON TOP of the current reference implementation, the full new test code \
(keep the existing tests, add tests for the new rules) and the full new statement.
What the agent got wrong or right in its attempts:
{rollouts}"""


def harden(task, bench):
    lines = []
    for i, t in enumerate(bench["rollouts"], 1):
        d = t.get("details") or {}
        lines.append(f"attempt {i}: reward={t['reward']} failing feature tests: {d.get('f2p_failed')}")
    task.attempts += 1
    user = (HARDEN_RULES.format(solved=bench["resolved"], k=bench["k"], rollouts="\n".join(lines))
            + f"\n\n===== Task statement =====\n{task.instruction}\n\n"
            f"===== Current reference implementation (diff vs base) =====\n{task.gold}\n\n"
            f"===== Current test code =====\n{task.test_code}")
    out = task.ask("harden", user, REPAIR_SCHEMA)
    task.history.append({"attempt": task.attempts, "harden": out["diagnosis"]})
    if out["gold_edits"]:
        task.set_gold(out["gold_edits"], base_patch=task.gold)
    if out["test_code"].strip():
        task.test_code = out["test_code"]
    if out["instruction_md"].strip():
        task.instruction = out["instruction_md"]
