#!/usr/bin/env python3
"""Grade the /app tree: reset test paths, apply the test patch, run the suite, score.

Reward: any P2P failing -> 0.0; all F2P passing -> 1.0; else f2p_passed / f2p_total.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = "/app"
OUT = "/logs/verifier"
sys.path.insert(0, HERE)
from parser import parse  # noqa: E402

# The test framework, the existing suite and the build scripts are always graded from base,
# so edits to them (by a solver or a gold) can never make a test pass.
PROTECTED = ["src/test_lib_json", "test", "CMakeLists.txt", "cmake", "src/CMakeLists.txt"]


def sh(cmd, **kw):
    return subprocess.run(cmd, cwd=APP, shell=isinstance(cmd, str), capture_output=True, text=True, **kw)


def patch_paths(diff):
    paths = set()
    for line in open(diff, encoding="utf-8", errors="replace"):
        m = re.match(r"^(?:\+\+\+ b/|--- a/)(.+?)\s*$", line)
        if m:
            paths.add(m.group(1))
    return sorted(paths)


def main():
    os.makedirs(OUT, exist_ok=True)
    test_patch = os.path.join(HERE, "test_patch.diff")
    notes = []

    # 1. reset protected dirs and every test-patch path to base
    for p in PROTECTED + patch_paths(test_patch):
        tracked = sh(["git", "ls-files", "--error-unmatch", p]).returncode == 0
        if tracked:
            sh(["git", "checkout", "HEAD", "--", p])
        if os.path.isdir(os.path.join(APP, p)):
            sh(["git", "clean", "-fdq", "--", p])
        elif not tracked and os.path.exists(os.path.join(APP, p)):
            os.remove(os.path.join(APP, p))

    # 2. apply the test patch
    r = sh(["git", "apply", "--whitespace=nowarn", test_patch])
    if r.returncode != 0:
        notes.append("test patch failed to apply: " + r.stderr.strip())

    # 3. run the suite
    r = sh(["bash", os.path.join(HERE, "run_script.sh")], timeout=3000)
    open(os.path.join(OUT, "stdout.log"), "w").write(r.stdout)
    open(os.path.join(OUT, "stderr.log"), "w").write(r.stderr)
    results = parse(r.stdout)

    # 4. score
    f2p = json.load(open(os.path.join(HERE, "fail_to_pass.json")))
    p2p = json.load(open(os.path.join(HERE, "pass_to_pass.json")))
    f2p_passed = sum(results.get(t) == "PASSED" for t in f2p)
    p2p_passed = sum(results.get(t) == "PASSED" for t in p2p)
    if p2p_passed < len(p2p):
        reward = 0.0
    elif f2p_passed == len(f2p):
        reward = 1.0
    else:
        reward = f2p_passed / len(f2p)

    details = {
        "reward": reward,
        "resolved": reward == 1.0,
        "f2p_passed": f2p_passed, "f2p_total": len(f2p),
        "p2p_passed": p2p_passed, "p2p_total": len(p2p),
        "f2p_failed": [t for t in f2p if results.get(t) != "PASSED"],
        "p2p_failed": [t for t in p2p if results.get(t) != "PASSED"],
        "notes": notes,
    }
    json.dump({"reward": reward}, open(os.path.join(OUT, "reward.json"), "w"))
    json.dump(details, open(os.path.join(OUT, "grading_details.json"), "w"), indent=2)
    print(json.dumps(details, indent=2))


if __name__ == "__main__":
    main()
