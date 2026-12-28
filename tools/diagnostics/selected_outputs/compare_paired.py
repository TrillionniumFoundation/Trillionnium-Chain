"""Compare one or more shared-encoder runs against an ordinary native control."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_observations import compare, fixed, items, need

OPS = (1, 2, 3, 12, 4)
INDEX = (0, 1, 2, 2, 0)


def extract(text, reference):
    need(len(reference) == 3, "reference for parent and both children")
    inputs = [items(s)["input"] for s in text.splitlines() if s.startswith("LOCAL_USE ")]
    need(len(inputs) == 4 and len(set(inputs)) == 1, "released feature batch")
    need(all(fixed(ref["input"], 32) == fixed(inputs[0], 32) for ref in reference),
         "same features in independent comparison")
    keep = []
    reads = []
    observed = []
    for line in text.splitlines():
        if "PEN_REPLAY " in line:
            reads.append(int(items("PEN_REPLAY " + line.split("PEN_REPLAY ", 1)[1])["op"]))
        if not line.startswith("PAIR_SHADOW "):
            keep.append(line)
            continue
        i = len(observed)
        need(i < len(OPS) and tuple(reads) == OPS[:i + 1], "shadow after its read")
        op = OPS[i]
        raw = items(line)
        need(set(raw) == {"op", "rows", "native", "adjusted"}, "comparison fields")
        need(raw["op"] == str(op) and raw["rows"] == "8", "operation and batch")
        expected = reference[INDEX[i]]
        for key in ("native", "adjusted"):
            need(fixed(raw[key], 32) == fixed(expected[key], 32), key)
        observed.append(op)
    need(tuple(observed) == tuple(reads) == OPS, "all reads and comparisons")
    return "\n".join(keep)


def check(control, candidates, reference):
    need(candidates and "PAIR_SHADOW " not in control, "ordinary control and paired replay")
    checked = [extract(text, reference) for text in candidates]
    result = compare(control, checked)
    result.update(paired_runs=len(checked), compared_rows=len(checked) * 8 * len(OPS))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("control", type=Path)
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    output = check(args.control.read_text(), [p.read_text() for p in args.runs],
                   json.loads(args.reference.read_text()))
    print(json.dumps(output, sort_keys=True))
