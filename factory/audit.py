"""Fairness audit: a reviewer who sees only the statement and the hidden tests checks that every
assertion is derivable from the statement alone."""
from . import llm

SYSTEM = """You review evaluation tasks for fairness. A solver gets ONLY the task statement and \
must implement the feature in the jsoncpp C++ library; hidden tests then check it. A task is \
unfair if any hidden assertion depends on something the statement does not state: an exact \
output byte, ordering, return value, position, default, or behaviour for some input that a \
careful reader could reasonably implement differently. You do not see the reference \
implementation, on purpose."""

SCHEMA = {"type": "object", "properties": {
    "issues": {"type": "array", "items": {"type": "object", "properties": {
        "test": {"type": "string"}, "assertion": {"type": "string"},
        "why_not_derivable": {"type": "string"}, "statement_fix": {"type": "string"}},
        "required": ["test", "assertion", "why_not_derivable", "statement_fix"],
        "additionalProperties": False}},
    "revised_instruction_md": {"type": "string",
                               "description": "full statement with the fixes applied, or empty if no issues"}},
    "required": ["issues", "revised_instruction_md"], "additionalProperties": False}


def audit(ledger, iid, instruction, test_code):
    user = (f"===== Task statement =====\n{instruction}\n\n===== Hidden tests =====\n{test_code}\n\n"
            "List every assertion that is not derivable from the statement alone. For each, give "
            "the sentence the statement needs (state the behaviour the test expects; never "
            "mention tests). If there are issues, return the full revised statement with those "
            "sentences added in the right rules and nothing else changed.")
    return llm.ask_json(ledger, iid, "fairness_audit", SYSTEM, user, SCHEMA, effort="high")


EQUIV_SYSTEM = """You review surviving mutants of a C++ change. A mutant is EQUIVALENT only if no \
input of any kind can make the mutated program behave differently from the original: same \
outputs, return values, errors and side effects for every possible call. Be strict: if you can \
describe any input that tells them apart, it is NOT equivalent."""

EQUIV_SCHEMA = {"type": "object", "properties": {
    "verdicts": {"type": "array", "items": {"type": "object", "properties": {
        "id": {"type": "string"}, "equivalent": {"type": "boolean"},
        "reason": {"type": "string", "description": "the proof, or an input that distinguishes them"}},
        "required": ["id", "equivalent", "reason"], "additionalProperties": False}}},
    "required": ["verdicts"], "additionalProperties": False}


def equivalent_mutants(ledger, iid, gold, survivors):
    """{mutant id: reason} for survivors that provably cannot change behaviour."""
    lst = "\n".join(f"- {m['id']}: {m['path']}:{m['line']}: `{m['from']}` -> `{m['to']}`" for m in survivors)
    user = (f"===== Reference change (unified diff) =====\n{gold}\n\n"
            f"===== Surviving mutants (one line of the change edited) =====\n{lst}\n\n"
            "Give a verdict for every mutant id.")
    out = llm.ask_json(ledger, iid, "equivalent_mutants", EQUIV_SYSTEM, user, EQUIV_SCHEMA, effort="high")
    ids = {m["id"] for m in survivors}
    return {v["id"]: v["reason"] for v in out["verdicts"] if v["equivalent"] and v["id"] in ids}
