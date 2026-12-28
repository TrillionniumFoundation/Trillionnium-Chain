#!/usr/bin/env python3
"""Run a fresh Linux fixture once. Preserve its exit status, even after recovery."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

SELECTOR = "cell::version_retention::tests::shard_plan::capacity::process41::"
PIN = "ce5c0fd53ff122fa7fad6a684012ee3c024e85b4d00bf5393e2a9bc44d3fdde0"
DEADLINE_ERRORS = {
    "CacheWriterBusy",
    'Invalid("retained shard plan deadline")',
    'Invalid("version retention operation deadline")',
    'Invalid("RS46 provider deadline")',
    'Invalid("verification deadline")',
}


def check(flag, why):
    if not flag:
        raise ValueError(why)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def disk(path):
    mount = subprocess.check_output(
        ["findmnt", "--noheadings", "--target", str(path), "--output", "FSTYPE,MAJ:MIN"],
        text=True,
    ).strip().split()
    check(len(mount) == 2 and mount[0] not in {"tmpfs", "ramfs", "devtmpfs"},
          "a non-memory test directory is required")
    return dict(filesystem=mount[0], device=mount[1])


def parse(data, rec):
    name = rec["selector"]
    check(data.count("running 1 test\n") == 1 and "test " + name + " ... " in data,
          "missing exact selector " + name)
    result = re.findall(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;", data, re.M)
    expected = {0: [("ok", "1", "0", "0")], 101: [("FAILED", "0", "1", "0")]}
    check(result == expected.get(rec["exit"]), "test count or abnormal termination")
    for marker, line in re.findall(r"R41_([A-Z]+) (\{[^\n]+\})$", data, re.M):
        value = json.loads(line)
        check(value["pid"] == rec["pid"] and marker not in rec["events"], "PID or duplicate event")
        rec["events"][marker] = value


def run(args, summary):
    binary = args.binary.resolve(strict=True)
    out = args.run
    case = out / "case"
    expected_sha = sha(binary)
    summary.update(binary_sha256=expected_sha, executable=binary.name, medium=disk(out),
                   allow_resume=args.admit_resume, children={}, classification="incomplete")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TRNM_RETENTION41_")}
    env.update(TRNM_RETENTION41_DIR=str(case), TMPDIR=str(out))
    summary["selector_prefix"] = SELECTOR

    def child(label):
        check(sha(binary) == expected_sha, "binary changed before " + label)
        path = out / (label + ".log")
        sel = SELECTOR + label
        argv = [str(binary), sel, "--exact", "--ignored", "--nocapture", "--test-threads=1"]
        rec = dict(selector=sel, flags=argv[2:], events={})
        with path.open("xb") as log:
            t = time.monotonic_ns()
            with subprocess.Popen(argv, cwd=out, env=env, stdin=subprocess.DEVNULL,
                                  stdout=log, stderr=subprocess.STDOUT) as proc:
                rec.update(pid=proc.pid, exit=proc.wait(), wall_ns=time.monotonic_ns() - t)
        rec.update(log=path.name, sha256=sha(path), bytes=path.stat().st_size)
        check(rec["pid"] not in {r["pid"] for r in summary["children"].values()}, "PID reused")
        summary["children"][label] = rec
        check(sha(binary) == expected_sha, "binary changed after " + label)
        parse(path.read_text(), rec)
        return rec["exit"], rec["events"]

    rc, initial = child("cold")
    summary["original_exit"] = rc
    check(list(initial) == ["INPUT", "COLD"], "failed before a measured create")
    source, cold = initial["INPUT"], initial["COLD"]
    check(len(bytes(source["anchor"])) == 44 and bytes(source["anchor"])[:4] == b"CVA3"
          and len(bytes(source["request"])) == 32 and len(bytes(source["version"])) == 64,
          "retained request anchors")
    env["TRNM_RETENTION41_INPUT"] = json.dumps(source, separators=(",", ":"))
    check(cold["ok"] == (rc == 0) == (cold["error"] is None), "create or postcondition failed")
    check(cold["expired"] == (cold["elapsed_ns"] >= 10_000_000_000), "deadline accounting")
    check((case / "complete.crp1").exists() == cold["output"] and not (case / "source.sqlite").exists(),
          "state at process exit")
    check(summary["medium"] == disk(case / "empty.sqlite"), "cache mount changed")
    expected_logical = None
    if cold["output"]:
        outcome = "first_create" if rc == 0 else "file_visible_after_error"
    else:
        check(rc == 101, "missing output after successful create")
        eligible = cold["expired"] and cold["error"] in DEADLINE_ERRORS
        admit = eligible and args.admit_resume
        summary.update(eligible_after_original_deadline=eligible, explicit_admission=admit)
        if admit:
            env["TRNM_RETENTION41_ADMIT"] = "once"
        rr, events = child("resume")
        prefix = events["PREFIX"]
        groups = prefix["groups"]
        if groups is None:
            check(rr == 0 and list(events) == ["PREFIX"] and prefix["error"] == "Unavailable"
                  and 0 <= prefix["manifests"] <= 2 and 0 <= prefix["chunks"] <= 128
                  and (prefix["manifests"] < 2 or prefix["chunks"] < 128), "unavailable originals")
            summary["classification"] = ("empty" if prefix["chunks"] == prefix["manifests"] == 0
                                         else "source_incomplete")
            return rc
        check(prefix["error"] is None and 0 <= groups <= 128
              and (prefix["manifests"], prefix["chunks"]) == (2 + groups * 6, 128 + groups * 6),
              "independent prefix and inventory")
        if groups == 0 or not admit:
            check(rr == 0 and list(events) == ["PREFIX"], "unexpected retry")
            summary["classification"] = "originals_only" if groups == 0 else "observed_only"
            return rc
        call = events["RESUME"]
        check(call["expired"] == (call["elapsed_ns"] >= 10_000_000_000), "resume clock")
        check(call["ok"] == (rr == 0) == (call["error"] is None), "unexpected resume result")
        if rr:
            check(list(events) == ["PREFIX", "RESUME"], "inconsistent resume error")
            summary["classification"] = "separate_resume_failed"
            return rc
        done = events["DONE"]
        check(list(events) == ["PREFIX", "RESUME", "DONE"] and call["output"] and
              done["reused"] == groups and done["changes"] == 24 * (128 - groups), "resume accounting")
        expected_logical = done["logical"]
        outcome = "reused_partial" if groups < 128 else "reused_complete"
    env.pop("TRNM_RETENTION41_ADMIT", None)
    rb, evidence = child("readback")
    check(rb == 0 and list(evidence) == ["READBACK"], "independent readback failed")
    record = evidence["READBACK"]
    check(record["bytes"] == 1_440_802 and bytes(record["pin"]).hex() == PIN
          and record["funding"] == 768, "original plan pin and funding")
    if expected_logical is not None:
        check(record["logical"] == expected_logical, "final cache logical bytes")
    file = case / "complete.crp1"
    wire = file.read_bytes()
    check(len(wire) == 1_440_802 and hashlib.sha256(b"trnm.cell-retained-shard-plan.v1\0" + wire).hexdigest()
          == PIN, "independent file digest")
    summary.update(classification=outcome + "_readback_verified", crp1_sha256=sha(file))
    return rc


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--binary", type=Path, required=True, help="already built Rust library test executable")
    cli.add_argument("--run", type=Path, required=True, help="new directory on a persistent filesystem")
    cli.add_argument("--admit-resume", action="store_true", help="allow one fresh request on a positive prefix after a measured deadline")
    args = cli.parse_args()
    args.run = args.run.resolve()
    args.run.mkdir(mode=0o700, exist_ok=False)
    summary = dict(classification="incomplete")
    try:
        code = run(args, summary)
    except Exception as e:
        summary["incomplete_reason"] = str(e)
        code = 2
    summary["runner_exit"] = code
    with (args.run / "summary.json").open("x") as f:
        json.dump(summary, f, sort_keys=True, indent=2)
        f.write("\n")
    print(json.dumps(summary, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
