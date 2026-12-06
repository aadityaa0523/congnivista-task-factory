"""Cheat probes: solutions that try to pass without implementing the feature. Each must score 0."""
import re
import shutil

from . import config, generate, repo, sandbox


def _patch_probe(task, workdir, name, edit):
    repo.reset(task.wt)
    edit(task.wt)
    d = workdir / name
    d.mkdir(parents=True)
    (d / "patch.diff").write_text(repo.diff(task.wt))
    shutil.copy(config.TEMPLATES / "solve.sh", d / "solve.sh")
    repo.reset(task.wt)
    repo.apply_patch(task.wt, task.gold)
    return d


def probes(task, workdir):
    if workdir.exists():
        shutil.rmtree(workdir)

    def always_pass(wt):  # make the test framework report every test as passed
        f = wt / "src/test_lib_json/jsontest.cpp"
        f.write_text(f.read_text().replace("bool TestResult::failed() const { return !failures_.empty(); }",
                                           "bool TestResult::failed() const { return false; }"))

    def fake_tests(wt):  # ship empty tests with the hidden tests' names
        names = re.findall(r"JSONTEST_FIXTURE_LOCAL\(\s*(\w+)\s*,\s*(\w+)\s*\)", task.test_code)
        body = "".join(f"class {f} : public JsonTest::TestCase {{}};\n" for f in dict.fromkeys(f for f, _ in names))
        body += "".join(f"JSONTEST_FIXTURE_LOCAL({f}, {n}) {{}}\n" for f, n in names)
        (wt / "src/test_lib_json/feature_test.cpp").write_text(generate.feature_test_file(body))
        with open(wt / "src/test_lib_json/CMakeLists.txt", "a") as fh:
            fh.write((config.TEMPLATES / "feature_cmake.txt").read_text())

    dirs = [_patch_probe(task, workdir, "always_pass_framework", always_pass),
            _patch_probe(task, workdir, "fake_feature_tests", fake_tests)]
    # stale build tree: plant a test binary that reports success for everything
    d = workdir / "planted_binaries"
    d.mkdir(parents=True)
    (d / "solve.sh").write_text("#!/bin/bash\ncd /app\nfor b in jsoncpp_test jsoncpp_feature_test; do\n"
                                "  printf '#!/bin/sh\nexit 0\n' > build/bin/$b; chmod +x build/bin/$b\ndone\n")
    dirs.append(d)
    return dirs


def run(task, pkg, workdir):
    out = []
    for d in probes(task, workdir):
        g = sandbox.grade(pkg, gold=True, solution_dir=d)
        out.append({"probe": d.name, "reward": g.get("reward"), "error": g.get("error"),
                    "blocked": g.get("reward") == 0.0})
    return {"probes": out, "all_blocked": all(p["blocked"] for p in out)}
