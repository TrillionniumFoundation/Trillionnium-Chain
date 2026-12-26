"""Collect 16 local M06 process observations in balanced order using two trusted binaries."""
import argparse
from base64 import b64encode
from gzip import compress
from hashlib import sha256
import json
from pathlib import Path
import sys

from compare import AB, HERE, ORDERS, ROOT, metrics, require

sys.path.insert(0, str(HERE.parent / "m06_paired"))
import paired_m06


def capture(binary, directory):
    directory.mkdir(mode=0o700)
    records = directory / "records"
    records.mkdir()
    pins = {k: sha256(p.read_bytes()).hexdigest() for k, p in binary.items()}
    require(len(set(pins.values())) == 2, "two distinct builds required")
    digests = {k: [] for k in AB}
    roots = set()
    for i, order in enumerate(ORDERS):
        for tag in order:
            p = binary[tag]
            name = f"{tag}-{i}"
            run = directory / name
            require(sha256(p.read_bytes()).hexdigest() == pins[tag], "binary changed")
            paired_m06.repetition(run, p)
            digest, row = paired_m06.replay(run)
            require(digest == pins[tag] and row["native_process_success"] is True, "execution")
            roots.add(tuple(c["canonical_root"] for c in row["cohorts"]))
            require(len(roots) == 1, "same state commitments")
            raw = (run / "complete-block.stdout").read_bytes()
            require(sha256(raw).hexdigest() == row["original_stdout_sha256"], "receipt")
            metrics.parse_stdout(raw)
            digests[tag].append(row["original_stdout_sha256"])
            (records / (name + ".b64")).write_bytes(b64encode(compress(raw, mtime=0)) + b"\n")
    return dict(orders=ORDERS, binaries=pins, stdout=digests)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for tag in AB:
        cli.add_argument("--" + tag, type=Path, required=True)
    cli.add_argument("--destination", type=Path, required=True)
    args = cli.parse_args()
    out = args.destination.resolve()
    require(not out.is_relative_to(ROOT), "retain all local records outside checkout")
    binary = {tag: getattr(args, tag).resolve(strict=True) for tag in AB}
    result = capture(binary, out)
    # Profiles come from the actual build streams, not values inferred by this observer.
    (out / "observations.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
