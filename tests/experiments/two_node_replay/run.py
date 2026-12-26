#!/usr/bin/env python3
"""Build and measure two native development nodes without changing the workspace."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MANIFEST = ROOT / "trillionnium/Cargo.toml"
LOCK = MANIFEST.with_name("Cargo.lock")
SIZES = (1, 16, 64, 256)
LIBRARIES = ("trnm_protocol", "trnm_crypto_primitives", "trnm_pon_node", "hex", "tempfile")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def build(tmp, offline):
    # Use Cargo's artifact stream for this build only. Never glob an old target.
    env = os.environ.copy()
    env.setdefault("CARGO_TARGET_DIR", str(tmp / "target"))
    rustc = env.get("RUSTC", "rustc")
    command = ["cargo", "test", "--manifest-path", str(MANIFEST), "--locked",
               "--no-run", "--message-format=json-render-diagnostics",
               "-p", "trnm-pon-node", "--test", "native_demand_evidence",
               "--test", "release_finality_v2"]
    if offline:
        command.append("--offline")
    output = subprocess.check_output(command, cwd=ROOT, env=env, text=True)
    libraries = {name: set() for name in LIBRARIES}
    for line in output.splitlines():
        message = json.loads(line)
        name = message.get("target", {}).get("name")
        if message.get("reason") == "compiler-artifact" and name in libraries:
            libraries[name].update(Path(f) for f in message["filenames"] if f.endswith(".rlib"))
    require(all(len(paths) == 1 for paths in libraries.values()), "ambiguous native libraries")
    artifacts = {name: next(iter(paths)) for name, paths in libraries.items()}
    deps = {p.parent for p in artifacts.values()}
    require(len(deps) == 1, "native dependency directories differ")
    program = tmp / "two_node_replay"
    command = [rustc, "--edition", "2021", "-C", "opt-level=3",
               "-L", "dependency=" + str(next(iter(deps)))]
    for name, path in artifacts.items():
        command.extend(["--extern", f"{name}={path}"])
    subprocess.run(command + [str(HERE / "replay.rs"), "-o", str(program)],
                   cwd=ROOT, check=True, env=env)
    return program, subprocess.check_output([rustc, "-V"], text=True, cwd=ROOT).strip()


def measure(program, out, index):
    order = SIZES if index % 2 else SIZES[::-1]
    csv_file = out / f"run-{index}.csv"
    with csv_file.open("x") as log:
        result = subprocess.run([str(program), *map(str, order)], check=True,
                                stdout=log, stderr=subprocess.PIPE, text=True)
    with csv_file.open(newline="") as log:
        raw = list(csv.DictReader(log))
    require(len(raw) == 16 * len(SIZES), "incomplete block sequence")
    batches = {}
    for size in order:
        rows = [r for r in raw if int(r["batch"]) == size]
        require([int(r["height"]) for r in rows] == list(range(1, 17)), "height sequence")
        require([int(r["submitted"]) for r in rows] == [size] * 10 + [0] * 6, "submitted")
        require([int(r["confirmed"]) for r in rows] == [0] * 6 + [size] * 10, "confirmed")
        require(len({r["tip"] for r in rows}) == 16, "duplicate tip")
        marker = f"batch={size} confirmed={10*size} state_equal_after_reopen=true"
        require(marker in result.stderr.splitlines(), "missing follower reopen result")
        elapsed = int(rows[-1]["elapsed_ns"]) / 1e9
        require(elapsed > 0, "invalid duration")
        batches[size] = {
            "confirmed": 10 * size,
            "mean_loaded_packet_bytes": sum(int(r["packet_bytes"]) for r in rows[:10]) / 10,
            "all_packet_bytes": sum(int(r["packet_bytes"]) for r in rows),
            "wall_seconds_including_tail": elapsed,
            "local_confirmed_per_wall_second": 10 * size / elapsed,
            "logical_transactions_per_second_including_tail": size / 16,
            "follower_state_equal_after_reopen": True,
        }
    return {"order": order, "csv_sha256": digest(csv_file), "batches": batches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new result directory")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    args.out.mkdir(parents=True, exist_ok=False)
    files = (MANIFEST, LOCK, HERE / "replay.rs", HERE / "run.py")
    before = {p.name: digest(p) for p in files}
    with tempfile.TemporaryDirectory(prefix="trnm-two-node-") as temp:
        program, version = build(Path(temp), args.offline)
        runs = [measure(program, args.out, i + 1) for i in range(args.runs)]
    require(before == {p.name: digest(p) for p in files}, "source or lock changed")
    speed = {}
    for size in SIZES:
        values = [r["batches"][size]["local_confirmed_per_wall_second"] for r in runs]
        speed[size] = {"min": min(values), "median": median(values), "max": max(values)}
    report = {
        "schema": "trnm-local-two-node-replay-v1",
        "scope": "one process, two temporary SQLite nodes, in-memory packets, logical clock",
        "rustc": version,
        "files_sha256": before,
        "runs": runs,
        "local_confirmed_per_wall_second": speed,
        "wan_tps": None,
        "production_activation": False,
    }
    with (args.out / "summary.json").open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(speed, sort_keys=True))


if __name__ == "__main__":
    main()
