#!/usr/bin/env python3
"""Read-only replay of recorded process41 logs, optionally with the retained plan bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parent
RUNNER = ROOT / "run.py"
SHA = "899b4ecd4bde2100ebc84e5342951409cece39fa7926d3d5eb6f59500509396a"
if hashlib.sha256(RUNNER.read_bytes()).hexdigest() != SHA:
    raise ValueError("wrong runner")
api = runpy.run_path(str(RUNNER))
check = api["check"]


def replay(path, require_wire=False):
    meta = json.loads((path / "summary.json").read_text())
    children = meta["children"]
    check(re.fullmatch(r"[0-9a-f]{64}", meta["binary_sha256"]), "binary digest")
    check(meta["selector_prefix"] == api["SELECTOR"], "selector prefix")
    check(set(children) <= {"cold", "resume", "readback"} and "cold" in children, "stages")
    check({p.name for p in path.glob("*.log")} == {name + ".log" for name in children}, "log set")
    check(len({v["pid"] for v in children.values()}) == len(children), "independent PIDs")
    check(meta["medium"]["filesystem"] not in {"tmpfs", "ramfs", "devtmpfs"}, "medium")
    decoded = {}
    for label, r in children.items():
        check(r["selector"] == api["SELECTOR"] + label and r["log"] == label + ".log", label)
        check(r["flags"] == ["--exact", "--ignored", "--nocapture", "--test-threads=1"], "flags")
        log = path / (label + ".log")
        check(api["sha"](log) == r["sha256"] and log.stat().st_size == r["bytes"], "raw output")
        obs = dict(r, events={})
        data = log.read_text()
        api["parse"](data, obs)
        check(obs["events"] == r["events"], "observation projection")
        for ek, event in obs["events"].items():
            if "elapsed_ns" in event:
                check(0 < event["elapsed_ns"] <= r["wall_ns"], "time bounds")
            if ek in {"COLD", "RESUME"}:
                check(event["expired"] == (event["elapsed_ns"] >= 10_000_000_000), "10 s")
                check((event["error"] is None) == event["ok"] == (r["exit"] == 0), "outcome")
                if r["exit"]:
                    check("on an " + chr(96) + "Err" + chr(96) + " value: " + event["error"] in data,
                          "denial not preserved")
        decoded[label] = obs["events"]
    rc = children["cold"]["exit"]
    check(rc == meta["original_exit"] == meta["runner_exit"], "original exit")
    check(list(decoded["cold"]) == ["INPUT", "COLD"], "cold stages")
    anchor = decoded["cold"]["INPUT"]
    check(len(bytes(anchor["anchor"])) == 44 and bytes(anchor["anchor"])[:4] == b"CVA3"
          and len(bytes(anchor["version"])) == 64 and len(bytes(anchor["request"])) == 32, "request")
    initial = decoded["cold"]["COLD"]
    result = dict(cold_exit=rc, cold_ns=initial["elapsed_ns"], cold_error=initial["error"],
                  source="retained process logs", checked_bytes=False)
    read_file = initial["output"]
    if read_file:
        check("resume" not in children, "existing file cannot be replaced")
        state = "first_create" if rc == 0 else "file_visible_after_error"
    else:
        check(rc == 101, "no file")
        eligible = initial["expired"] and initial["error"] in api["DEADLINE_ERRORS"]
        admit = eligible and meta["allow_resume"]
        check(meta["eligible_after_original_deadline"] == eligible and meta["explicit_admission"] == admit,
              "admission")
        second = decoded["resume"]
        p = second["PREFIX"]
        g = p["groups"]
        mr, cr = p["manifests"], p["chunks"]
        result.update(groups=g, before=[mr, cr, p["logical"]], prefix_ns=p["elapsed_ns"])
        if g is None:
            check(p["error"] == "Unavailable" and 0 <= mr <= 2 and 0 <= cr <= 128 and (mr, cr) != (2, 128),
                  "partial source")
            state = "empty" if mr == cr == 0 else "source_incomplete"
        else:
            check(p["error"] is None and 0 <= g <= 128 and (mr, cr) == (2 + 6*g, 128 + 6*g),
                  "prefix rows")
            state = "observed_only" if g else "originals_only"
        if not g or not admit:
            check(children["resume"]["exit"] == 0 and list(second) == ["PREFIX"], "observation only")
        else:
            rr = children["resume"]["exit"]
            call = second["RESUME"]
            result.update(resume_exit=rr, resume_ns=call["elapsed_ns"], resume_error=call["error"])
            if rr:
                check(list(second) == ["PREFIX", "RESUME"], "second refusal")
                state = "separate_resume_failed"
            else:
                check(list(second) == ["PREFIX", "RESUME", "DONE"] and call["output"], "second success")
                done = second["DONE"]
                check(done["reused"] == g and done["changes"] == 24 * (128 - g), "SQL changes")
                result.update(reused=g, changes=done["changes"])
                state = "reused_partial" if g < 128 else "reused_complete"
                read_file = True
    check(("readback" in children) == read_file, "readback eligibility")
    if read_file:
        check(children["readback"]["exit"] == 0 and list(decoded["readback"]) == ["READBACK"],
              "readback process")
        rb = decoded["readback"]["READBACK"]
        check(rb["bytes"] == 1_440_802 and bytes(rb["pin"]).hex() == api["PIN"] and rb["funding"] == 768,
              "canonical reference")
        if "resume" in decoded:
            check(decoded["resume"]["DONE"]["logical"] == rb["logical"], "logical inventory")
        plan = path / "case/complete.crp1"
        if require_wire or plan.exists():
            data = plan.read_bytes()
            check(len(data) == rb["bytes"] and hashlib.sha256(data).hexdigest() == meta["crp1_sha256"],
                  "CRP1 bytes")
            check(hashlib.sha256(b"trnm.cell-retained-shard-plan.v1\0" + data).hexdigest() == api["PIN"],
                  "CRP1 commitment")
            result["checked_bytes"] = True
        state += "_readback_verified"
    check(meta["classification"] == state, "classification")
    result["classification"] = state
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run", type=Path)
    cli.add_argument("--require-wire", action="store_true")
    args = cli.parse_args()
    print(json.dumps(replay(args.run, args.require_wire), sort_keys=True))
