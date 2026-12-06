#!/bin/bash
# Apply the reference implementation.
set -e
cd /app
git apply --whitespace=nowarn "$(dirname "$0")/patch.diff"
