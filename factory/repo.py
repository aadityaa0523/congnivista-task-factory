"""The Linux-side jsoncpp clone: reset to base, apply model edits, produce LF diffs."""
import subprocess

from . import config


def git(*args, check=True, cwd=None):
    r = subprocess.run(["git", *args], cwd=cwd or config.CLONE, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def ensure_clone():
    config.CACHE.mkdir(parents=True, exist_ok=True)
    if not (config.CLONE / ".git").exists():
        git("clone", "-q", config.REPO_URL, str(config.CLONE), cwd=config.CACHE)
    git("fetch", "-q", "origin", "+refs/heads/*:refs/remotes/origin/*", "--tags")
    reset()


def reset(wt=None):
    git("checkout", "-q", "-f", config.BASE_COMMIT, cwd=wt)
    git("clean", "-fdq", cwd=wt)
    if git("rev-parse", "HEAD", cwd=wt).strip() != config.BASE_COMMIT:
        raise RuntimeError("tree is not at the base commit")


def worktree(name):
    """A private checkout at base for one task, so tasks can be generated in parallel."""
    wt = config.CACHE / "wt" / name
    if not wt.exists():
        wt.parent.mkdir(parents=True, exist_ok=True)
        git("worktree", "add", "-q", "--detach", str(wt), config.BASE_COMMIT)
    reset(wt)
    return wt


def apply_patch(wt, patch):
    if not patch.strip():
        return
    r = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=wt, input=patch,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("patch does not apply: " + r.stderr.strip())


def read(path, ref=None):
    if ref:
        return git("show", f"{ref}:{path}")
    return (config.CLONE / path).read_text()


def apply_edits(edits, wt):
    """Apply [{path, search, replace}] (search must match exactly once; empty search = new file).
    Returns a list of human-readable problems; empty means every edit applied."""
    problems = []
    for i, e in enumerate(edits):
        p = wt / e["path"]
        if not str(p.resolve()).startswith(str(wt)):
            problems.append(f"edit {i}: path escapes the repo: {e['path']}")
            continue
        if e["search"] == "":
            if p.exists():
                problems.append(f"edit {i}: {e['path']} already exists; use a search/replace edit")
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(e["replace"])
            continue
        if not p.exists():
            problems.append(f"edit {i}: {e['path']} does not exist")
            continue
        text = p.read_text()
        n = text.count(e["search"])
        if n != 1:
            problems.append(f"edit {i}: search text found {n} times in {e['path']} (must be exactly once)")
            continue
        p.write_text(text.replace(e["search"], e["replace"], 1))
    return problems


def diff(wt, paths=()):
    """Unified diff of the tree against base, new files included (optionally only `paths`)."""
    git("add", "-A", "-N", ".", cwd=wt)
    out = git("diff", config.BASE_COMMIT, "--", *paths, cwd=wt)
    git("reset", "-q", cwd=wt)
    return out


def changed_old_lines(patch):
    """{path: [base line numbers the patch removes or inserts next to]} from a unified diff."""
    import re
    lines, path, old = {}, None, 0
    for ln in patch.splitlines():
        if ln.startswith("--- "):
            path = ln[6:] if ln.startswith("--- a/") else None
        elif ln.startswith("@@") and path:
            old = int(re.match(r"@@ -(\d+)", ln).group(1))
        elif path and ln.startswith("-") and not ln.startswith("---"):
            lines.setdefault(path, []).append(old)
            old += 1
        elif path and ln.startswith("+") and not ln.startswith("+++"):
            lines.setdefault(path, []).append(max(old - 1, 1))
        elif path and ln.startswith(" "):
            old += 1
    return lines
