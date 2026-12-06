"""Fixed settings for one factory run. Change here, nowhere else."""
import os
from pathlib import Path

# API keys: taken from the environment, else from ~/.config/cvf/.env (KEY=value lines,
# chmod 600). Never printed or logged; Harbor's benchmark agent inherits them from here.
_ENV_FILE = Path.home() / ".config" / "cvf" / ".env"
if _ENV_FILE.exists():
    for _line in _ENV_FILE.read_text().splitlines():
        _k, _, _v = _line.partition("=")
        if _k.strip() and _v.strip() and not os.environ.get(_k.strip()):
            os.environ[_k.strip()] = _v.strip()

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "factory" / "templates"
OUT = ROOT                                     # submission outputs root (dry runs redirect it)
OUT_TASKS = OUT / "generated_tasks"
RUNS = ROOT / "runs"
CACHE = Path.home() / ".cache" / "cvf"          # Linux-side clone + caches (LF line endings)
CLONE = CACHE / "jsoncpp"

REPO = "open-source-parsers/jsoncpp"
REPO_URL = f"https://github.com/{REPO}.git"
BASE_TAG = "1.9.8"
BASE_COMMIT = "8519b8381f3c741ad1421f88237b1deda0b11412"
LICENSE = "MIT"
ORG = "open-source-parsers"

BASE_IMAGE = "cvf-jsoncpp-base:1.9.8"

# Models (override with env CVF_GEN_MODEL / CVF_BENCH_MODEL).
GEN_MODEL = "claude-opus-5-5"
BENCH_MODEL = "anthropic/claude-haiku-5-5"   # the organizer's required benchmark model
BENCH_AGENT = "terminus-2"

# Pricing, USD per million tokens (input, output, cache read, cache write 5m).
PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}

N_TASKS = 5
MAX_REPAIRS = 4           # generate-and-check cycles per task before giving up
MAX_HARDEN = 1            # hardening rounds when the benchmark model solves a task (India judging has no difficulty criterion)
MUTANTS_PER_TASK = 12
MIN_MUTATION_SCORE = 0.8
P2P_MIN, P2P_MAX = 8, 40
