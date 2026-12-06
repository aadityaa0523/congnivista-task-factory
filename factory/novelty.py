"""Novelty gate: a feature's identifiers must not exist at base, on upstream master, in any
commit after base, or in any upstream pull request (open, merged or closed)."""
import json
import re
import time
import urllib.request

from . import config, repo

PR_CACHE = config.CACHE / "upstream_prs.json"


def upstream_prs(max_age_h=24):
    if PR_CACHE.exists() and time.time() - PR_CACHE.stat().st_mtime < max_age_h * 3600:
        return json.loads(PR_CACHE.read_text())
    prs, page = [], 1
    while True:
        url = f"https://api.github.com/repos/{config.REPO}/pulls?state=all&per_page=100&page={page}"
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": "task-factory"})
        batch = json.load(urllib.request.urlopen(req, timeout=60))
        if not batch:
            break
        prs += [{"number": p["number"], "title": p["title"], "state": p["state"],
                 "merged": bool(p.get("merged_at")), "body": (p.get("body") or "")[:2000]}
                for p in batch]
        page += 1
    PR_CACHE.write_text(json.dumps(prs))
    return prs


def pr_titles_for_prompt():
    prs = upstream_prs()
    open_ = [p for p in prs if p["state"] == "open"]
    recent = [p for p in prs if p["state"] != "open"][:300]
    fmt = lambda p: f"#{p['number']} [{'open' if p['state'] == 'open' else 'merged' if p['merged'] else 'closed'}] {p['title']}"
    return "\n".join(fmt(p) for p in open_ + recent)


def check(terms):
    """Returns {term: [where it was found]}; an empty dict means novel."""
    hits = {}
    prs = upstream_prs()
    after_base = f"{config.BASE_COMMIT}..origin/master"
    for term in terms:
        if len(term) < 5:
            continue
        where = []
        rx = re.compile(re.escape(term), re.I)
        if repo.git("grep", "-i", "-l", "-F", term, config.BASE_COMMIT, "--", "src", "include",
                    check=False).strip():
            where.append("base tree")
        if repo.git("grep", "-i", "-l", "-F", term, "origin/master", "--", "src", "include",
                    check=False).strip():
            where.append("upstream master")
        if repo.git("log", "--format=%h", "-i", f"-S{term}", after_base, check=False).strip():
            where.append("commit after base")
        if repo.git("log", "--format=%h", "-i", "-F", f"--grep={term}", after_base, check=False).strip():
            where.append("commit message after base")
        for p in prs:
            if rx.search(p["title"]) or rx.search(p["body"]):
                where.append(f"PR #{p['number']}")
        if where:
            hits[term] = where
    return hits
