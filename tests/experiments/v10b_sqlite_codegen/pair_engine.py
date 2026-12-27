"""Run the same native reader twice, with distinct Cargo streams."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from build_engine import HERE, check, space
import engine_witness
sys.path.insert(0, str(HERE.parent / 'v10b_dependency_profile'))
from pair_profile import manifest
KIT = HERE.parent / "v10b_live_leases_tmpfs"
sys.path.insert(0, str(KIT))
import verify_tmpfs as q
import diagnostic as d
from verify_tmpfs import vp, compact

ORDER = {"smoke": ["base", "opt"], "dense": ["opt", "base"]}


def fs(p):
    return subprocess.check_output(["stat", "-f", "-c", "%T", p], text=True).strip()


def profile_change(base, opt):
    expected = []
    changed = []
    for name, target, kind, features, cfg in base:
        if name == "libsqlite3-sys@0.39.1":
            check(cfg == dict(opt_level="0", debuginfo=0, debug_assertions=True,
                              overflow_checks=True, test=False), "default package profile")
            cfg = dict(cfg, opt_level="2")
            changed.append(target)
        expected.append([name, target, kind, features, cfg])
    check(len(base) >= 100 and sorted(changed) == ["build-script-build", "libsqlite3_sys"],
          "exact dependency targets")
    check(sorted(expected, key=compact) == opt, "all other features, profiles and targets")
    return changed


def audit_streams(work):
    inventories = {}
    streams = {}
    native = {}
    for arm in ORDER["smoke"]:
        path = work / ("build-" + arm + ".jsonl")
        inventories[arm] = manifest(path)
        streams[arm] = vp.digest(path.read_bytes())
        native[arm] = engine_witness.native(work, arm, vp.digest)
    profile_change(inventories["base"], inventories["opt"])
    print(engine_witness.review(native, vp.a.previous.valid), flush=True)
    return dict(inventories=inventories, streams=streams, native=native)


def pair(source, work, stage, *, repeat=False):
    space(work)
    check(fs(work) == "tmpfs", "same private medium")
    proof = audit_streams(work)
    out = (work / "recheck" if repeat else work) / stage
    order = ORDER[stage][::-1] if repeat else ORDER[stage]
    out.mkdir(mode=0o700, parents=True)
    (out / "profiles.json").write_bytes(compact(proof))
    record = dict(stage=stage, filesystem=fs(out), order=order, runs=[], interval_ns=1_000_000_000)
    for arm in order:
        space(work)
        check(fs(out) == "tmpfs", "same local filesystem")
        stream = work / ("build-" + arm + ".jsonl")
        env = dict(os.environ, TMPDIR=str(work))
        cmd = [sys.executable, "-B", str(KIT / "run_wait4.py"), "--root", str(work / "chain"),
               "--reference", str(source), "--cargo-json", str(stream),
               "--out", str(out / arm), "--stage", stage + "_native"]
        print("start", stage, arm, flush=True)
        with (out / (arm + ".log")).open("xb") as log:
            proc = subprocess.Popen(cmd, cwd=out, env=env, stdin=subprocess.DEVNULL,
                                    stdout=log, stderr=log)
            samples = []
            while proc.poll() is None:
                du = subprocess.run(["du", "-sk", work.parent], capture_output=True)
                if du.returncode == 0:
                    samples.append(int(du.stdout.split()[0]))
                if samples and samples[-1] > 2816 * 1024:
                    proc.terminate()
                    proc.wait()
                    raise RuntimeError("space limit")
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    pass
        record["runs"].append(dict(arm=arm, exit=proc.returncode, sampled_kib=samples))
        (out / "medium.json").write_bytes(compact(record))
        print("finished", stage, arm, proc.returncode, flush=True)
    check(all(r["exit"] == 0 for r in record["runs"]), "both complete")
    space(work)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("stage", choices=list(ORDER))
    args = parser.parse_args()
    pair(args.source.resolve(), args.work.resolve(), args.stage)
