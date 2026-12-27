"""Run the same native reader twice, with distinct Cargo streams."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from build_profile import HERE, PACKAGES, check, space
KIT = HERE.parent / "v10b_live_leases_tmpfs"
sys.path.insert(0, str(KIT))
import verify_tmpfs as q
import diagnostic as d
from verify_tmpfs import vp, compact

ORDER = {"smoke": ["base", "opt"], "dense": ["opt", "base"]}


def manifest(path):
    entries = []
    for line in path.read_bytes().splitlines():
        data = json.loads(line)
        if data["reason"] != "compiler-artifact":
            continue
        p = data["package_id"]
        name = p.split("#")[-1]
        if p.startswith("path+"):
            name = Path(data["manifest_path"]).parent.name + "@" + name
        check("/" not in name, "package without filesystem information")
        target = data["target"]
        entries.append([name, target["name"], target["kind"], data["features"], data["profile"]])
    check(data["reason"] == "build-finished" and data["success"], "complete Cargo stream")
    return sorted(entries, key=compact)


def profile_change(before, after):
    check(len(before) == len(after) and len(before) > 60, "length of build inventory")
    expected = []
    changed = set()
    seen = set()
    for package, target, kind, features, profile in before:
        seen.add(target)
        cfg = profile.copy()
        name = package.split("@")[0]
        if name in PACKAGES:
            check(kind == ["lib"] or (name in ("serde", "serde_core") and kind == ["custom-build"]),
                  "exact package targets")
            check(cfg["debug_assertions"] and cfg["overflow_checks"] and cfg["opt_level"] == "0",
                  "source profile")
            cfg["opt_level"] = "3"
            changed.add(name)
        expected.append([package, target, kind, features, cfg])
    check({"libsqlite3_sys", "trnm_pon_node", "serde_json"} <= seen, "engine, node and JSON")
    check(changed == set(PACKAGES), "exact treatment")
    check(sorted(expected, key=compact) == after, "all target profiles and features")
    return sorted(changed)


def fs(p):
    return subprocess.check_output(["stat", "-f", "-c", "%T", p], text=True).strip()


def audit_streams(work):
    both = {}
    streams = {}
    engines = {}
    generated = {}
    for arm in ORDER["smoke"]:
        path = work / ("build-" + arm + ".jsonl")
        both[arm] = manifest(path)
        streams[arm] = vp.digest(path.read_bytes())
        archives = list((work / ("target-" + arm)).rglob("libsqlite3.a"))
        check(len(archives) == 1, "one SQLite static library")
        engines[arm] = vp.digest(archives[0].read_bytes())
        generated[arm] = {}
        build = work / ("target-" + arm) / "debug/build"
        for name in ("serde", "serde_core"):
            files = list(build.glob(name + "-*/out/private.rs"))
            check(len(files) == 1, "one generated source")
            generated[arm][name] = vp.digest(files[0].read_bytes())
    profile_change(both["base"], both["opt"])
    check(engines["base"] == engines["opt"] and generated["base"] == generated["opt"],
          "unchanged SQLite and generated sources")
    return dict(streams=streams, inventories=both, sqlite_archives=engines, generated=generated)


def pair(source, work, stage):
    space(work)
    check(fs(work) == "tmpfs", "same private medium")
    proof = audit_streams(work)
    out = work / stage
    out.mkdir(mode=0o700)
    (out / "profiles.json").write_bytes(compact(proof))
    record = dict(stage=stage, filesystem=fs(out), order=ORDER[stage], runs=[], interval_ns=1_000_000_000)
    for arm in ORDER[stage]:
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
                du = subprocess.run(["du", "-sk", work], capture_output=True)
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
