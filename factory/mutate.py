"""Mutation gate: small corruptions of the gold must make the feature tests fail."""
import random
import re
import shutil
from concurrent.futures import ThreadPoolExecutor

from . import config, repo, sandbox

OPS = [
    (r"==", "!="), (r"!=", "=="), (r"<=", "<"), (r">=", ">"), (r"(?<![<-])<(?![<=])", "<="),
    (r"(?<![>-])>(?![>=])", ">="), (r"&&", "||"), (r"\|\|", "&&"), (r"\btrue\b", "false"),
    (r"\bfalse\b", "true"), (r"\+\+", "--"), (r"\+ 1\b", "- 1"), (r"- 1\b", "+ 1"),
    (r"(?<![\w.])(\d+)(?![\w.])", None),
]
SKIP = re.compile(r"^\s*(//|#|/\*|\*|[{}]*\s*$|(public|private|protected):)")


def added_lines(patch):
    """[(path, new_line_no, text)] for lines the gold adds to library .cpp/.inl files."""
    out, path, new = [], None, 0
    for ln in patch.splitlines():
        if ln.startswith("+++ "):
            path = ln[6:] if ln.startswith("+++ b/") else None
        elif ln.startswith("@@"):
            new = int(re.search(r"\+(\d+)", ln).group(1))
        elif path and ln.startswith("+"):
            if path.startswith("src/lib_json/") and path.endswith((".cpp", ".inl")):
                out.append((path, new, ln[1:]))
            new += 1
        elif path and not ln.startswith("-"):
            new += 1
    return out


def candidates(patch):
    cands = []
    for path, no, text in added_lines(patch):
        if SKIP.match(text) or '"' in text and text.count('"') >= 2 and "==" not in text:
            continue
        for pat, rep in OPS:
            m = re.search(pat, text)
            if not m:
                continue
            new = (text[:m.start()] + str(int(m.group(1)) + 1) + text[m.end():]) if rep is None \
                else text[:m.start()] + rep + text[m.end():]
            cands.append((path, no, text, new))
        if text.rstrip().endswith(";") and not re.match(r"\s*(return|break|continue)\b", text) \
                and ("=" in text or "(" in text) and not re.match(r"\s*[\w:<>]+\s+\w+\s*;", text):
            cands.append((path, no, text, "// " + text))
    return cands


def run(task, pkg, workdir, n=config.MUTANTS_PER_TASK):
    cands = candidates(task.gold)
    rng = random.Random(task.slug)
    rng.shuffle(cands)
    # at most two mutants per source line, so the sample spreads over the whole change
    picked, per_line = [], {}
    for c in cands:
        if per_line.get((c[0], c[1]), 0) < 2:
            picked.append(c)
            per_line[(c[0], c[1])] = per_line.get((c[0], c[1]), 0) + 1
        if len(picked) == n:
            break
    if workdir.exists():
        shutil.rmtree(workdir)
    jobs = []
    for i, (path, no, old, new) in enumerate(picked):
        repo.reset(task.wt)
        repo.apply_patch(task.wt, task.gold)
        f = task.wt / path
        lines = f.read_text().split("\n")
        if lines[no - 1] != old:
            continue
        lines[no - 1] = new
        f.write_text("\n".join(lines))
        d = workdir / f"m{i:02d}"
        d.mkdir(parents=True)
        (d / "patch.diff").write_text(repo.diff(task.wt))
        shutil.copy(config.TEMPLATES / "solve.sh", d / "solve.sh")
        jobs.append({"id": d.name, "path": path, "line": no, "from": old.strip(), "to": new.strip(), "dir": d})
    repo.reset(task.wt)
    repo.apply_patch(task.wt, task.gold)

    def one(j):
        g = sandbox.grade(pkg, gold=True, solution_dir=j["dir"])
        if "error" in g or "jsoncpp_test" in g.get("build_failed", []):
            j["status"] = "stillborn"
        else:
            j["status"] = "killed" if g["reward"] < 1.0 else "survived"
            j["f2p_failed"] = g["f2p_failed"]
        return j

    with ThreadPoolExecutor(4) as ex:
        results = list(ex.map(one, jobs))
    viable = [r for r in results if r["status"] != "stillborn"]
    killed = [r for r in viable if r["status"] == "killed"]
    for r in results:
        r["dir"] = str(r["dir"].name)
    return {"mutants": results, "viable": len(viable), "killed": len(killed),
            "score": round(len(killed) / len(viable), 3) if viable else None}
