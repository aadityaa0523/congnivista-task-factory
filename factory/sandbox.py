"""Run a package in the base image exactly as Harbor's verifier does (no network)."""
import json
import subprocess

from . import config


def ensure_image():
    if subprocess.run(["docker", "image", "inspect", config.BASE_IMAGE], capture_output=True).returncode == 0:
        return
    subprocess.run(["docker", "build", "-q", "-t", config.BASE_IMAGE, "-f",
                    str(config.TEMPLATES / "Dockerfile"), str(config.TEMPLATES)], check=True)


def grade(pkg, gold=True, solution_dir=None, timeout=2400):
    """Grade package dir `pkg`. gold=True applies solution/solve.sh first (oracle), else nop.
    `solution_dir` overrides the solution (used for mutants). Returns grading_details or
    {'error': ...} when the run produced no grade."""
    sol = solution_dir or (pkg / "solution")
    script = ("set -e; " + ("bash /solution/solve.sh; " if gold else "")
              + "bash /tests/test.sh > /dev/null; cat /logs/verifier/grading_details.json; "
              + "echo; echo @@LOG; grep -v ' PASSED$' /logs/verifier/stdout.log | tail -120")
    cmd = ["docker", "run", "--rm", "--network", "none", "-e", "PYTHONDONTWRITEBYTECODE=1",
           "-v", f"{pkg / 'tests'}:/tests:ro", "-v", f"{sol}:/solution:ro",
           config.BASE_IMAGE, "bash", "-c", script]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"error": "timeout"}
    out, _, log = r.stdout.partition("@@LOG")
    try:
        details = json.loads(out[out.index("{"):])
    except ValueError:
        return {"error": (r.stderr or r.stdout)[-3000:]}
    details["log"] = log.strip()
    details["build_failed"] = [ln.split()[1] for ln in log.splitlines() if ln.startswith("BUILD_FAILED")]
    return details


def run_in_base(script, mounts=(), timeout=3600):
    """Run a bash script in a throwaway base container; mounts = [(host, container)]."""
    cmd = ["docker", "run", "--rm", "--network", "none"]
    for host, cont in mounts:
        cmd += ["-v", f"{host}:{cont}"]
    cmd += [config.BASE_IMAGE, "bash", "-c", script]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
