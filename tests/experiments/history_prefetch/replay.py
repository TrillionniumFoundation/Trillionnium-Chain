"""Reproduce development histories on Linux. Verify public inputs offline."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = HERE.parent/"business_liveness"
HISTORY = HERE.parent/"two_node_replay/observations/run-1.csv"
TRACES = (HERE/"trace-64.json", HERE/"trace-256.json")
PINS = {
    HISTORY: "4f078066ead2edf48aa9b0dbc56217a905647d0850750d5770d98b56c94a3663",
    BASE/"native.py": "88f27569581ce8ef444c2e3238dd2548782dcca3d5b1dc537c0a4cacd0f0a88b",
    BASE/"bounds.py": "fffcd0ec03fded4b8f0cbe18d83e8960720b7d5259f0597d08bf0fb23a139d48",
    HERE/"receipt.json": "0f137d2cd11138a0be2f430f6bb2fe73964fb66eef2189cce0ea75c588662cbf",
}
ORDERS = ((1,2,4), (4,2,1), (2,4,1), (1,4,2), (4,1,2), (2,1,4))


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def inputs():
    check(all(hashlib.sha256(p.read_bytes()).hexdigest() == h for p,h in PINS.items()), "pins")
    sys.path.insert(0, str(BASE))
    import native
    prior, _ = native.inputs()
    record = json.loads((HERE/"receipt.json").read_bytes())
    for k in ("flags", "rustc", "linked_sha256", "node_profile"):
        check(prior[k] == record[k], "original library details")
    check(native.sha(HERE/"observer.rs") == record["observer_sha256"], "observer")
    check(native.digest(native.tx_source()) == record["transfers_sha256"], "signing fixture")
    check(record["exit"] == record["stderr_bytes"] == 0, "native observer exit")
    check(native.digest(b"".join(p.read_bytes() for p in TRACES)) == record["stdout_sha256"],
          "two native output lines")
    return native, prior


def marks(segment, n, extra, w):
    rows, discard = segment["rows"], segment["discard"]
    check(len(rows) == n and len(discard) == extra, "segment length")
    seq = rows+discard
    for i, row in enumerate(seq):
        check(len(row) == (8 if i<n else 3), "stage count")
        check(all(type(t) is int and t >= 0 for t in row) and row == sorted(row), "stage order")
        check(row[2] > row[0], "source service")
        if i:
            check(row[0] >= seq[i-1][2], "serial read")
        if i >= w:
            check(row[0] >= rows[i-w][7], "credit release")
        if i < n:
            check(row[7] > row[3], "consumer service")
            if i:
                check(row[3] >= rows[i-1][7], "ordered consumer")


def validate(obj, batch):
    with HISTORY.open() as f:
        old = [x for x in csv.DictReader(f) if int(x["batch"]) == batch]
    check(obj["batch"] == batch and len(old) == 16, "history length")
    check(obj["ids"] == [x["tip"] for x in old], "all block IDs")
    check(obj["sizes"] == [int(x["packet_bytes"]) for x in old], "all packet sizes")
    check(sum(int(x["confirmed"]) for x in old) == 10*batch, "confirmation count")
    check(len(obj["trials"]) == 18 and len(obj["pauses"]) == 3, "trial count")
    for pos, (r, w, trial, confirmed) in enumerate(obj["trials"]):
        check(r == pos//3+1 and w == ORDERS[r-1][pos%3], "trial order")
        check(confirmed == 10*batch, "trial completion")
        marks(trial, 16, 0, w)
    for expected, (w, first, second, confirmed) in zip((1, 2, 4), obj["pauses"]):
        check(w == expected and confirmed == 10*batch, "resume completion")
        marks(first, 7, w-1, w)
        marks(second, 9, 0, w)


def fresh(deps, out):
    check(sys.platform == "linux", "Linux reference host")
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    native, prior = inputs()
    with tempfile.TemporaryDirectory(prefix="archive-") as name:
        tmp = Path(name)
        (tmp/"observer.rs").write_bytes((HERE/"observer.rs").read_bytes())
        (tmp/"transfers.rs").write_bytes(native.tx_source())
        if deps:
            exe = native.cached(tmp, deps.resolve(), prior)
        else:
            sys.path.insert(0, str(native.PRIOR))
            from run import build
            os.environ["CARGO_TARGET_DIR"] = str(tmp/"target")
            exe, _ = build(ROOT, HERE, tmp)
        result = subprocess.run([exe], cwd=tmp, env={**os.environ, "TMPDIR": name},
                                check=True, capture_output=True)
        check(not result.stderr, "unexpected diagnostics")
        lines = result.stdout.splitlines()
        check(len(lines) == 2, "two histories")
        for line, batch in zip(lines, (64, 256)):
            validate(json.loads(line), batch)
        if out:
            with out.open("xb") as f:
                f.write(result.stdout)
        print("Reproduced native membership, confirmation and restart checks. Timings vary.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cached-deps", type=Path, help="optional exact prebuilt artifacts")
    cli.add_argument("--out", type=Path, help="new file for both fresh JSON lines")
    args = cli.parse_args()
    fresh(args.cached_deps, args.out)
