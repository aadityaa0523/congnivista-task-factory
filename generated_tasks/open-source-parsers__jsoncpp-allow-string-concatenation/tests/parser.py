#!/usr/bin/env python3
"""Parse run_script.sh output into {test_id: "PASSED" | "FAILED"}."""
import json
import re
import sys

LINE = re.compile(r"^RESULT (\S+) (PASSED|FAILED)$")


def parse(text):
    results = {}
    for line in text.splitlines():
        m = LINE.match(line.strip())
        if m:
            results[m.group(1)] = m.group(2)
    return results


if __name__ == "__main__":
    print(json.dumps(parse(open(sys.argv[1]).read()), indent=2))
