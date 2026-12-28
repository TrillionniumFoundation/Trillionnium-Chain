"""Compare successful native pen replay logs for the same fixture on Linux."""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / "formal/pon-nakamoto-v1")]
from observe import fields
from inference_receipt import receipt, verify


def need(value, reason):
    if not value:
        raise ValueError(reason)


def fixed(text, size):
    need(re.fullmatch(r"[0-9a-f]+", text) and len(text) == 2 * size, "hex field")
    return bytes.fromhex(text)


def items(line):
    parts = line.split()[1:]
    result = dict(x.split("=", 1) for x in parts)
    need(len(result) == len(parts), "field count")
    return result


def observation(row, number, selected):
    need(set(row) == {"generation", "pin", "head", "input", "output", "encoded", "digest", "units"},
         "local observation fields")
    need(row["generation"] == selected["generation"] == str(number), "ordered generation")
    need(row["output"] == selected["combined"] and row["units"] == "8", "released batch")
    pin = fixed(row["pin"], 64)
    head = fixed(row["head"], 32)
    features = fixed(row["input"], 32)
    scores = fixed(row["output"], 32)
    expected = fields(number, pin, head, features, scores)
    raw = receipt(expected)
    need(row["encoded"] == str(len(raw)), "receipt length")
    need(fixed(row["digest"], 32) == verify(raw, expected), "receipt for this registry head")
    return (number, pin, features, scores, len(raw), expected["units"])


def parse(text):
    lines = [line for line in text.splitlines() if line.strip()]
    results = [s for s in lines if s.startswith("test result:")]
    need(len(results) == 1 and results[0].startswith("test result: ok. 1 passed; 0 failed;"),
         "successful single test")
    selected = [items(s) for s in lines if s.startswith("SELECT_NEW ")]
    uses = [items(s) for s in lines if s.startswith("LOCAL_USE ")]
    need(len(selected) == len(uses) == 4, "four batches")
    stable = [observation(u, n, s) for n, (u, s) in enumerate(zip(uses, selected), 1)]
    for name, count in (("pin", 3), ("head", 4), ("input", 1), ("output", 3), ("digest", 4)):
        need(len({x[name] for x in uses}) == count, name)
    need(stable[0][1:] == stable[3][1:], "republished parent")
    for marker in ("SELECT_CLOSE blocked=1 discarded=1 drained=1",
                   "REVOCATION count=4 generation=5", "SELECT_DURABLE revoked=4 closed=1"):
        need(lines.count(marker) == 1, marker)
    others = [s for s in lines if not s.startswith(("LOCAL_USE ", "test result:"))]
    need(sum("PEN_REPLAY " in s for s in others) == 5, "five reads")
    need(sum(s.startswith("METER ") for s in others) == 5, "five meter groups")
    return stable, others, uses


def compare(control, candidates):
    stable, others, reference = parse(control)
    reports = []
    for text in candidates:
        observed, extra, current = parse(text)
        need(stable == observed and extra == others, "same fixture and results")
        same = [u["head"] == r["head"] for u, r in zip(current, reference)]
        for match, u, r in zip(same, current, reference):
            if match:
                need(u == r, "same release")
        reports.append({"matched_batches": len(current), "same_heads": sum(same),
                        "recomputed": len(current), "other_equal_lines": len(extra)})
    return {"controls": 1, "checked_receipts": 4 * (1 + len(reports)), "runs": reports}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("replays", type=Path, nargs="+")
    args = parser.parse_args()
    print(json.dumps(compare(args.reference.read_text(), [p.read_text() for p in args.replays]),
                     sort_keys=True))
