"""Mine the base repo once: API surface, existing option keys, test inventory, coverage map."""
import json
import re

from . import config, repo, sandbox

HEADERS = ["include/json/value.h", "include/json/reader.h", "include/json/writer.h"]


def option_keys(path, func):
    text = repo.read(path)
    body = text[text.index(func):]
    body = body[:body.index("\n}\n")]
    return sorted(set(re.findall(r'\(\*settings\)\["(\w+)"\]', body)))


def coverage_map():
    cache = config.CACHE / f"coverage-{config.BASE_COMMIT[:12]}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    sandbox.ensure_image()
    r = sandbox.run_in_base("python3 /probe/coverage_probe.py",
                            mounts=[(config.ROOT / "factory", "/probe")])
    if r.returncode != 0:
        raise RuntimeError("coverage probe failed: " + r.stderr[-2000:])
    data = json.loads(r.stdout[r.stdout.index("{"):])
    cache.write_text(json.dumps(data))
    return data


def repo_context():
    """Everything a proposer needs to know about the base, as one text block."""
    repo.reset()
    parts = [f"Repository: {config.REPO} at tag {config.BASE_TAG} (commit {config.BASE_COMMIT}).",
             "Library sources: src/lib_json/json_reader.cpp, json_value.cpp, json_writer.cpp, "
             "json_valueiterator.inl, json_tool.h. Public headers: include/json/*.h.",
             "CharReaderBuilder settings keys at base: "
             + ", ".join(option_keys("src/lib_json/json_reader.cpp", "void CharReaderBuilder::setDefaults")),
             "CharReaderBuilder::strictMode sets: "
             + ", ".join(option_keys("src/lib_json/json_reader.cpp", "void CharReaderBuilder::strictMode")),
             "StreamWriterBuilder settings keys at base: "
             + ", ".join(option_keys("src/lib_json/json_writer.cpp", "void StreamWriterBuilder::setDefaults")),
             "Existing unit test fixtures: " + ", ".join(sorted(set(
                 re.findall(r"JSONTEST_FIXTURE_LOCAL\((\w+),", repo.read("src/test_lib_json/main.cpp")))))]
    for h in HEADERS:
        parts.append(f"===== {h} =====\n{repo.read(h)}")
    return "\n\n".join(parts)


def curated_p2p(gold_patch, cov, passing):
    """Existing tests that execute the functions the gold changes (the touched modules),
    restricted to tests that pass at base. Falls back to the tests that execute the most
    functions in the touched files when the gold only adds new code."""
    touched = set()
    changed = repo.changed_old_lines(gold_patch)
    for key, (start, end) in cov["functions"].items():
        path = key.split(":", 1)[0]
        for ln in changed.get(path, []) + changed.get("src/lib_json/" + path, []):
            if start <= ln <= end:
                touched.add(key)
    picked = [t for t, fns in cov["tests"].items() if touched & set(fns) and t in passing]
    if len(picked) < config.P2P_MIN:
        files = {p.split("/")[-1] for p in changed}
        score = {t: sum(1 for f in fns if f.split(":", 1)[0].split("/")[-1] in files)
                 for t, fns in cov["tests"].items() if t in passing}
        for t in sorted(score, key=lambda t: (-score[t], t)):
            if score[t] and t not in picked:
                picked.append(t)
            if len(picked) >= config.P2P_MIN:
                break
    if len(picked) > config.P2P_MAX:
        hits = {t: len(touched & set(cov["tests"][t])) for t in picked}
        picked = sorted(picked, key=lambda t: (-hits[t], t))[:config.P2P_MAX]
    return sorted(picked), sorted(touched)
