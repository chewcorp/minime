#!/usr/bin/env python3
"""Starter report script. Copy, fill check(), print JSON. Never write files.

python3 report-template.py           # built-in sample
python3 report-template.py FILE      # JSON object from FILE
python3 report-template.py -         # JSON object from stdin
"""
import json
import re
import sys
from pathlib import Path

SAMPLE = {"text": "alpha 12 beta 7", "pattern": r"\d+"}


def check(data):
    """Return a report for `data`. Replace this body. Do not write files."""
    text = data.get("text", "")
    pattern = data.get("pattern", "")
    if not isinstance(text, str) or not isinstance(pattern, str):
        raise ValueError("text and pattern must be strings")
    matches = re.findall(pattern, text) if pattern else []
    numbers = [int(m) for m in matches if isinstance(m, str) and m.isdecimal()]
    return {
        "ok": True,
        "summary": f"{len(matches)} matches, sum {sum(numbers)}",
        "findings": [{"kind": "match", "value": m} for m in matches],
        "proposed_edits": [],
    }


def load(argv):
    if len(argv) < 2 or argv[1] == "--sample":
        return SAMPLE
    raw = sys.stdin.read() if argv[1] == "-" else Path(argv[1]).read_text(encoding="utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("input must be a JSON object")
    return data


def report_error(message):
    return {
        "ok": False,
        "summary": message,
        "findings": [{"kind": "error", "value": message}],
        "proposed_edits": [],
    }


def main(argv):
    try:
        report = check(load(argv))
        if not isinstance(report, dict):
            raise ValueError("check() must return a dict")
        for key in ("ok", "summary", "findings", "proposed_edits"):
            if key not in report:
                raise ValueError(f"check() report missing {key}")
    except (OSError, ValueError, json.JSONDecodeError, re.error) as exc:
        report = report_error(str(exc))
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
