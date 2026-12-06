"""Write a Harbor 0.25 package in the organizer interface layout."""
import json
import shutil

from . import config, generate, repo

TASK_TOML = """[metadata]
name = "{iid}"
instance_id = "{iid}"
task = "swe-feature-implementation"
source_repo = "{repo}"
base_commit = "{base}"
license = "{license}"
programming_language = "cpp"
title = {title}
variation_axis = "{axis}"

[environment]
docker_image = ""
network_mode = "public"
build_timeout_sec = 1800.0

[agent]
timeout_sec = 3600.0

[verifier]
environment_mode = "shared"
timeout_sec = 1800.0
"""


def test_patch(task):
    wt = repo.worktree(task.slug + "-tests")
    (wt / "src/test_lib_json/feature_test.cpp").write_text(generate.feature_test_file(task.test_code))
    with open(wt / "src/test_lib_json/CMakeLists.txt", "a") as f:
        f.write((config.TEMPLATES / "feature_cmake.txt").read_text())
    patch = repo.diff(wt, ["src/test_lib_json"])
    repo.reset(wt)
    return patch


def write(task, dest, f2p, p2p):
    if dest.exists():
        shutil.rmtree(dest)
    for d in ("solution", "tests", "environment"):
        (dest / d).mkdir(parents=True)
    t = config.TEMPLATES
    shutil.copy(t / "Dockerfile", dest / "environment" / "Dockerfile")
    for f in ("test.sh", "grade.py", "run_script.sh", "parser.py"):
        shutil.copy(t / f, dest / "tests" / f)
    shutil.copy(t / "solve.sh", dest / "solution" / "solve.sh")
    (dest / "solution" / "patch.diff").write_text(task.gold)
    (dest / "tests" / "test_patch.diff").write_text(test_patch(task))
    (dest / "tests" / "fail_to_pass.json").write_text(json.dumps(f2p, indent=1) + "\n")
    (dest / "tests" / "pass_to_pass.json").write_text(json.dumps(p2p, indent=1) + "\n")
    (dest / "instruction.md").write_text(task.instruction.strip() + "\n")
    (dest / "task.toml").write_text(TASK_TOML.format(
        iid=task.iid, repo=config.REPO, base=config.BASE_COMMIT, license=config.LICENSE,
        title=json.dumps(task.title), axis=task.p["axis"]))
    for f in dest.rglob("*.sh"):
        f.chmod(0o755)
    return dest
