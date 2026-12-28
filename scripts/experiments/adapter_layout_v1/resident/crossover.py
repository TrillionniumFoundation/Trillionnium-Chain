"""Paired local TCP run in a caller-created disposable Git archive."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

CTRL = Path("trillionnium/crates/trnm-data-availability/src/cell/network/persistent.rs")
CASE = Path("trillionnium/crates/trnm-data-availability/tests/resident_warm_v1.rs")
EXPERIMENT = Path("scripts/experiments/adapter_layout_v1/resident")
OLD = "0a5eb5aba7dc838a73fd05dafbd69412b08cd8347cd839398f74bb85e52adde4"
NEW = "5b5fc9c6c32cfa8b2ce534a7b16802c777e6f66f41e6da28d14af4baa73d9f1e"
FIXTURE = "0d9b77f77ef4a24ab008cc4db6fc69ad88b836d8307843aeac5e45ea484fabc8"
CODE = b"""    // This protocol has one in-flight request and writes the small header
    // and payload separately. Do not delay the second write for a header ACK.
    // A failed option affects only this connection. No request is read.
    if stream.set_nodelay(true).is_err() {
        return 0;
    }
"""


def check(ok, label):
    if not ok:
        raise ValueError(label)


def pair(wire):
    # Require byte identity of each arm, even when starting from the successor.
    mark = b'    let (max_requests, profile) = request_profile;'
    check(wire.count(mark) == 1, "frame loop")
    old = wire.replace(CODE+mark, mark)
    new = old.replace(mark, CODE+mark)
    check(sha256(old).hexdigest() == OLD and sha256(new).hexdigest() == NEW, "socket owner identity")
    return old, new


def build(out, name, body):
    CTRL.write_bytes(body)
    target = out / name
    args = ["cargo", "+1.95.0", "test", "--release", "--locked", "--manifest-path",
            "trillionnium/Cargo.toml", "-p", "trnm-data-availability", "--test", "resident_warm_v1",
            "--no-run", "--message-format=json"]
    result = subprocess.run(args, check=True, stdout=subprocess.PIPE)
    reports = list(map(json.loads, result.stdout.splitlines()))
    tests = [r["executable"] for r in reports if r.get("reason") == "compiler-artifact"
             and r["target"]["name"] == "resident_warm_v1" and r["profile"]["test"]]
    check(len(tests) == 1 and not target.exists(), "binary identity")
    shutil.copy2(tests[0], target)
    return sha256(target.read_bytes()).hexdigest()


def main(out):
    check(not Path(".git").exists() and not CASE.exists(), "requires a new archive")
    check(out.is_absolute() and not out.exists(), "fresh output required")
    out.mkdir()
    script = (EXPERIMENT / CASE.name).read_bytes()
    check(sha256(script).hexdigest() == FIXTURE, "workload identity")
    marker = b"    for i in 0..32 {"
    check(script.count(marker) == 1, "trial loop")
    CASE.write_bytes(script.replace(marker, b"""    let row_index:usize=std::env::var("TRNM_TRIAL_ROW").unwrap().parse().unwrap();
    assert!(row_index<32);
    for i in row_index..row_index+1 {"""))
    arms = pair(CTRL.read_bytes())
    binaries = {key: build(out, key, body) for key, body in zip(["original", "nodelay"], arms, strict=True)}
    check(len(set(binaries.values())) == 2, "distinct programs")
    (out / "binaries.json").write_text(json.dumps(binaries)+"\n")
    with (out / "paired.jsonl").open("x") as dest:
        for i in range(32):
            # ABBA balances both conditions. Each run rotates the same four transports.
            order = ("original", "nodelay") if i % 4 in (0, 3) else ("nodelay", "original")
            for pos, arm in enumerate(order):
                run = subprocess.run([str(out / arm), "--exact", "complete_read", "--nocapture"],
                                     env={**os.environ, "TRNM_TRIAL_ROW": str(i)}, check=True,
                                     capture_output=True, timeout=100, text=True)
                (out / f"{i}-{arm}.log").write_text(run.stdout+run.stderr)
                check("test result: ok. 1 passed; 0 failed; 0 ignored;" in run.stdout, "trial failed")
                records = [json.loads(s.partition("RAMCASE")[2]) for s in run.stdout.splitlines()
                           if "RAMCASE{" in s]
                check(len(records) == 4 and all(r["index"] == i for r in records), "trial count")
                for row in records:
                    dest.write(json.dumps(dict(arm=arm, position=pos, observation=row), separators=(",", ":"))+"\n")
                dest.flush()
    for arm, digest in binaries.items():
        check(sha256((out / arm).read_bytes()).hexdigest() == digest, "binary changed")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
