#!/usr/bin/env bash
# One-time WSL setup: Harbor 0.25 on Python 3.12 (run as the normal user).
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
uv tool install -q --python 3.12 "harbor==0.25.*"
harbor --version
