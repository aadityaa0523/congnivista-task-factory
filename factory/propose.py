"""Propose candidate features along five variation axes, gate novelty, pick five."""
from . import llm, mine, novelty

AXES = {
    "reader-dialect": "a new, opt-in input syntax accepted by CharReaderBuilder (new settings key), "
                      "with exact rules for where it is and is not allowed",
    "reader-limits": "a new safety/resource limit enforced while parsing, with exact error "
                     "reporting (which input fails, where, and what the reader returns)",
    "writer-format": "a new StreamWriterBuilder output rule (new settings key) that changes layout "
                     "or escaping, with exact byte-level output rules",
    "value-algorithm": "a new Json::Value member function implementing a non-trivial algorithm "
                       "over values (ordering, comparison, structural query or transform)",
    "cross-module": "behaviour that must hold across reader, Value and writer together, or a new "
                    "capability of Json::Path / iterators",
}

AVOID = ("JSON Pointer (RFC 6901) or findPointer, merge patch (RFC 7386), JSON Patch (RFC 6902), "
         "canonical JSON (RFC 8785), flatten/unflatten, value statistics, JSON Lines, UTF-8 "
         "validation, strict number grammar, round-trip float precision, special floats, "
         "comment handling changes, anything already in the settings keys listed above")

SYSTEM = """You design feature-implementation tasks that evaluate AI coding agents on the C++ \
library jsoncpp. Each task asks an engineer to add ONE new capability to the real library code. \
A hidden C++ test suite (using only public headers) checks the behaviour.

Every feature you propose must be:
- NEW: not present at the base commit, not on upstream master, not in any upstream pull request \
listed below, and not a port of a well-known standard or library.
- GROUNDED: it extends existing classes and code paths (for example OurReader and \
CharReaderBuilder in json_reader.cpp, BuiltStyledStreamWriter and StreamWriterBuilder in \
json_writer.cpp, Value in json_value.cpp, Path). No standalone new module.
- A FEATURE, not a bug fix, refactor, rename or removal. Default behaviour must stay unchanged.
- HARD for a small coding model but FAIR: it is fully specifiable as 8 to 14 precise, \
independently testable rules whose edge cases interact (positions, ordering, nesting, empty \
containers, defaults, invalid settings, error results). A careful engineer could implement it \
from the written rules alone; a hasty one would miss some rules.
- Testable through public API only (parsing with CharReaderBuilder, writing with \
StreamWriterBuilder::writeString, calling Value members).
Avoid these topics entirely: {avoid}."""

SCHEMA = {
    "type": "object",
    "properties": {"proposals": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "slug": {"type": "string", "description": "lowercase-hyphenated, 2-4 words"},
            "title": {"type": "string"},
            "axis": {"type": "string", "enum": list(AXES)},
            "public_api": {"type": "string", "description": "exact new signatures or settings keys"},
            "summary": {"type": "string", "description": "what the capability does, 3-6 sentences"},
            "rules_sketch": {"type": "array", "items": {"type": "string"}},
            "integration_points": {"type": "array", "items": {"type": "string"},
                                   "description": "existing functions that must change"},
            "why_hard": {"type": "string"},
            "novelty_terms": {"type": "array", "items": {"type": "string"},
                              "description": "identifiers/keys an upstream implementation would use"},
        },
        "required": ["slug", "title", "axis", "public_api", "summary", "rules_sketch",
                     "integration_points", "why_hard", "novelty_terms"],
        "additionalProperties": False,
    }}},
    "required": ["proposals"],
    "additionalProperties": False,
}


def propose(ledger, per_axis=3):
    ctx = mine.repo_context()
    axes = "\n".join(f"- {k}: {v}" for k, v in AXES.items())
    user = (f"{ctx}\n\n===== Upstream pull requests (do not duplicate any) =====\n"
            f"{novelty.pr_titles_for_prompt()}\n\n"
            f"Propose {per_axis} different features for EACH of these five axes "
            f"({per_axis * len(AXES)} total):\n{axes}")
    out = llm.ask_json(ledger, "_pipeline", "propose", SYSTEM.format(avoid=AVOID), user, SCHEMA,
                       effort="high")
    return out["proposals"]


def select(proposals, n=5):
    """Novelty-gate every proposal, then keep the first novel one per axis (axis order),
    with distinct slugs and integration points so the five tasks differ substantively."""
    chosen, used_points, log = [], set(), []
    for p in proposals:
        p["novelty_hits"] = novelty.check(p["novelty_terms"])
        log.append({"slug": p["slug"], "axis": p["axis"], "novelty_hits": p["novelty_hits"]})
    for axis in AXES:
        for p in proposals:
            if p["axis"] != axis or p["novelty_hits"]:
                continue
            points = {x.split("(")[0].strip() for x in p["integration_points"]}
            if points and points <= used_points:
                continue
            chosen.append(p)
            used_points |= points
            break
    return chosen[:n], log
