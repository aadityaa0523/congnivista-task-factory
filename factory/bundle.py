"""Assemble the submission folder + zip with only what should ship (no staging packages)."""
import shutil
from pathlib import Path

from . import config

SHIP = ["README.md", "TECHNICAL.md", "REPORT.md", "REPEATABILITY.md", "repeatability.json", "DEEP_MUTATION.md", "deep_mutation.json", "DIFFICULTY.md", "difficulty.json", "pyproject.toml", "uv.lock", "pipeline_run.json",
        "factory", "tests", "scripts", "generated_tasks", "trajectory", "evidence"]
RUN_FILES = ["calls.jsonl", "proposals.json", "novelty_gate.json"]


def build(run_id, team="CONGNIVISTA", out=None):
    src = Path(out or config.OUT)
    dest = config.ROOT / "dist" / f"{team}_Track1"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    for name in SHIP:
        p = src / name if (src / name).exists() else config.ROOT / name
        if p.is_dir():
            shutil.copytree(p, dest / name, ignore=ignore)
        elif p.exists():
            shutil.copy2(p, dest / name)
    rd = dest / "runs" / run_id
    rd.mkdir(parents=True)
    for f in RUN_FILES:
        if (config.RUNS / run_id / f).exists():
            shutil.copy2(config.RUNS / run_id / f, rd / f)
    for f in sorted((config.RUNS / run_id).glob("failed-*.txt")):
        shutil.copy2(f, rd / f.name)
    zip_path = shutil.make_archive(str(dest), "zip", dest.parent, dest.name)
    return dest, Path(zip_path)
