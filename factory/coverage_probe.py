#!/usr/bin/env python3
"""Runs INSIDE the base container. Builds jsoncpp with --coverage and records, for every
registered jsoncpp_test case, which library functions it executes. Prints one JSON object:
{"functions": {"file:func": [start, end]}, "tests": {"Fixture/name": ["file:func", ...]}}"""
import glob
import json
import os
import subprocess

B = "/cov"
LIB = ["json_reader.cpp", "json_value.cpp", "json_writer.cpp"]


def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)


r = sh(f"cmake -S /app -B {B} -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_FLAGS=--coverage "
       "-DJSONCPP_WITH_POST_BUILD_UNITTEST=OFF -DBUILD_SHARED_LIBS=OFF -DBUILD_STATIC_LIBS=ON "
       "-DBUILD_OBJECT_LIBS=OFF -DJSONCPP_WITH_PKGCONFIG_SUPPORT=OFF -DJSONCPP_WITH_CMAKE_PACKAGE=OFF"
       f" && cmake --build {B} --target jsoncpp_test -j$(nproc)")
assert r.returncode == 0, r.stderr[-2000:]
exe = f"{B}/bin/jsoncpp_test"
objdir = glob.glob(f"{B}/src/lib_json/CMakeFiles/jsoncpp_static.dir")[0]
tests = sh(f"{exe} --list-tests").stdout.split()

functions, per_test = {}, {}
for t in tests:
    for f in glob.glob(f"{B}/**/*.gcda", recursive=True):
        os.remove(f)
    sh(f"{exe} --test '{t}' --test-auto")
    gcdas = " ".join(f"{objdir}/{name}.gcda" for name in LIB if os.path.exists(f"{objdir}/{name}.gcda"))
    out = sh(f"cd {objdir} && gcov --json-format --stdout {gcdas}").stdout
    hit = set()
    for line in out.splitlines():
        if not line.startswith("{"):
            continue
        for fobj in json.loads(line).get("files", []):
            base = os.path.basename(fobj["file"])
            if not (base in LIB or fobj["file"].startswith("/app/include/json/")):
                continue
            rel = os.path.relpath(fobj["file"], "/app") if fobj["file"].startswith("/app") else base
            for fn in fobj.get("functions", []):
                key = f"{rel}:{fn['demangled_name']}"
                functions[key] = [fn["start_line"], fn["end_line"]]
                if fn["execution_count"] > 0:
                    hit.add(key)
    per_test[t] = sorted(hit)

print(json.dumps({"functions": functions, "tests": per_test}))
