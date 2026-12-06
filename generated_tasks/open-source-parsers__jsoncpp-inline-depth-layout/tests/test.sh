#!/bin/bash
# Harbor verifier entry: grade the current /app tree and write /logs/verifier/reward.json.
mkdir -p /logs/verifier
python3 "$(dirname "$0")/grade.py"
