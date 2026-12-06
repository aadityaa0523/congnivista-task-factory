"""Record a real terminal command with per-line timestamps, for the video's live-run scene.
Usage (WSL): python submission/video/capture.py out.json -- harbor run -p <task> -a oracle"""
import json
import os
import subprocess
import sys
import time

out, cmd = sys.argv[1], sys.argv[sys.argv.index("--") + 1:]
env = dict(os.environ, NO_COLOR="1", TERM="dumb", COLUMNS="96", PYTHONUNBUFFERED="1")
t0 = time.time()
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, bufsize=1)
lines = [{"t": 0.0, "text": "$ " + " ".join(cmd)}]
for ln in p.stdout:
    lines.append({"t": round(time.time() - t0, 2), "text": ln.rstrip("\n")})
    print(ln, end="", flush=True)
p.wait()
json.dump({"cmd": cmd, "exit": p.returncode, "seconds": round(time.time() - t0, 1), "lines": lines},
          open(out, "w"), indent=1)
