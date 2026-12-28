"""Verify the frozen CPU observation and keep optional hardware evidence separate."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from cpu import evaluate, require
from online import report, score
from segments import run

HERE = Path(__file__).resolve().parent
COLD = "0d79ab0e06d7817462b94498d040c1c309bc0843402f6de997549fa3ad4b4190"
SCORES = "aef9d8da68a1c98a75a2fd4d17985187377e836e18acf4b7ccd7004816acee31"


def read(path, expected):
    raw = (HERE / path).read_bytes()
    require(sha256(raw).hexdigest() == expected, "observation digest")
    return json.loads(raw)


def replay():
    record = read("segments.json", COLD)
    require(record["engine"] == "CPU segmented OR", "scope")
    fresh = json.loads(json.dumps(run()))
    expected, windows = evaluate()
    for name in expected:
        require(expected[name] == fresh[name] == record[name], name)
    print("Two CPU counters agree on", windows.size//3, "interval triples")
    rows = score(windows)
    require(rows == read("scores.json", SCORES), "scores")
    report(rows)


if __name__ == "__main__":
    require(len(sys.argv) == 1, "no arguments")
    replay()
