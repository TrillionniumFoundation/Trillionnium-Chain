"""Independent functional replay, outside the performance pair.

Interrupt a lawful batch at each observed read callback, then retry on the same
tip. Repeat on the next tip. The original checks still run for all requests.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from pair_engine import HERE, ORDER, audit_streams, check, compact, fs, space, vp
from run_wait4 import measured
from rejected import STEP, restore

SNIPPET = r"""
                if request.height == 17 {
                    use trnm_pon_node::{Error, ErrorCode};
                    let mut schedule = Vec::new();
                    let mut baseline = || {
                        peer.confirmations_with_progress(&request.queries, view.now, &mut |point| {
                            schedule.push(point);
                            Ok(())
                        }).unwrap()
                    };
                    let preview = baseline();
                    assert_eq!(preview.ancestry_checked, h);
                    let expected = &item.controls[answers.len()];
                    assert_eq!(serde_json::to_vec(&preview).unwrap().as_slice(), expected.as_slice());
                    assert_eq!(schedule.last(), Some(&h));
                    let mut counts = Vec::new();
                    for stop in 1..=schedule.len() {
                        let mut seen = Vec::new();
                        let cancelled = peer.confirmations_with_progress(
                            &request.queries, view.now, &mut |point| {
                                seen.push(point);
                                if seen.len() == stop {
                                    return Err(Error::new(ErrorCode::LegacyRequestCancelled));
                                }
                                Ok(())
                            });
                        assert!(matches!(cancelled, Err(err) if err.is(ErrorCode::LegacyRequestCancelled)));
                        assert_eq!(seen, schedule[..stop]);
                        let retry = peer.confirmations(&request.queries, view.now).unwrap();
                        assert_eq!(serde_json::to_vec(&retry).unwrap().as_slice(), expected.as_slice());
                        counts.push(seen.len());
                    }
                    let sidecar = json!({"height":h,"origin":request.height,"callbacks":schedule,
                            "retry_sizes":counts,"answer":digest(expected),"size":request.queries.len(),
                            "all_confirmed":preview.observations.iter().all(|o|o.confirmed)});
                    std::fs::write(format!("probe-{}.json",h),serde_json::to_vec(&sidecar).unwrap()).unwrap();
                }
"""


def source():
    caller = vp.a.generate()
    anchor = "                check_response(&peer,request,&view,&item.controls,&mut answers,cfg);"
    check(vp.digest(caller) == vp.a.PIN and caller.count(anchor.encode()) == 1, "single insertion")
    return caller.replace(anchor.encode(), (SNIPPET + anchor).encode())


def run(source_root, work):
    space(work)
    check(fs(work) == "tmpfs", "working medium")
    helper = vp.a.previous.CALLER
    pin = helper.sources()["candidate"]
    helper.preflight(source_root, pin)
    pin["inputs"].update(vp.a.PATCHED)
    profiles = audit_streams(work)
    caller = source()
    dest = work / "probe"
    dest.mkdir(mode=0o700)
    for arm in ORDER["smoke"]:
        with tempfile.TemporaryDirectory(dir=dest) as td:
            scratch = Path(td)
            (scratch / "transfers.rs").write_bytes((vp.a.scaling.BASE / "transfers.rs").read_bytes())
            (scratch / "observer.rs").write_bytes(caller)
            helper.HERE = scratch
            stream = work / ("build-" + arm + ".jsonl")
            exe, build, libs = helper.build(work / "chain", stream, scratch / "build", pin)
            check(build["cargo_json"] == profiles["streams"][arm], "exact build")
            stage = vp.a.STAGES["smoke_native"]
            cmd = [exe, "256", "8", "legacy", "1", *map(str, stage)]
            p = measured(cmd, cwd=scratch, timeout=180, capture_output=True, stdin=subprocess.DEVNULL,
                         env={"LANG": "C", "TMPDIR": scratch, "RAYON_NUM_THREADS": "2"})
            if p.stderr:
                sys.stderr.buffer.write(p.stderr)
            check(p.returncode == 0 and not p.stderr, "original assertions")
            check(all(helper.sha(path) == build["linked"][name] for name, path in libs.items()),
                  "same linked libraries")
            sidecars = [json.loads((scratch / f"probe-{h}.json").read_bytes()) for h in (22, 23)]
            meta = dict(build=build, observer=vp.digest(caller), child=p.usage, probes=sidecars)
            (dest / (arm + ".json")).write_bytes(compact(meta))
            (dest / (arm + "-stdout.json")).write_bytes(p.stdout)
            print("completed", arm, len(p.stdout), flush=True)
    space(work)


def capture(work, dest):
    raw = work / "probe"
    dest.mkdir()
    for arm in ORDER["smoke"]:
        data = (raw / (arm + "-stdout.json")).read_bytes()
        meta = (raw / (arm + ".json")).read_bytes()
        check(b'"/' not in data + meta, "portable observations")
        (dest / (arm + ".json")).write_bytes(meta)
        for k in range(0, len(data), STEP):
            (dest / f"{arm}-{k//STEP:02d}.z64").write_bytes(vp.v.prior.encode(data[k:k+STEP]))
        check(restore(dest, arm) == data, "exact probe output")


def validate(probes, x):
    check(len(probes) == 2, "two consecutive tips")
    for k, p in enumerate(probes):
        h = 22 + k
        check((p["height"], p["origin"], p["size"]) == (h, 17, 256), "one 256-transfer batch")
        schedule = p["callbacks"]
        check(schedule[0] == 0 and schedule[-1] == h and sorted(schedule) == schedule,
              "complete progress sequence")
        check(p["retry_sizes"] == list(range(1, len(schedule)+1)), "every cancellation prefix")
        confirmed = k == 1
        check(p["all_confirmed"] is confirmed, "fresh depth and work")
        row = x["tail"]["trace"][h-17]
        hits = [r for r in row[16] if r[0] == 17]
        check(len(hits) == 1 and hits[0][1] == h and hits[0][3] is confirmed and
              hits[0][4] == 256 and hits[0][-1] == p["answer"], "returned control bytes")
    check(probes[0]["answer"] != probes[1]["answer"], "different generations")


def verify(dest):
    reference = HERE / "recheck/smoke"
    digests = []
    for arm in ORDER["smoke"]:
        meta = vp.v.prior.packed(dest / (arm + ".json"))
        main = vp.v.prior.packed(reference / (arm + "-receipt.json"))
        control = vp.v.prior.packed(reference / "base-receipt.json")
        base = vp.case("smoke_native", restore(reference, "base"), control)
        child = meta["child"]
        same = ("revision", "cargo_json", "linked", "profiles", "rustc")
        check(all(meta["build"][k] == main["build"][k] for k in same), "same native build")
        check(meta["observer"] == vp.digest(source()) and meta["build"]["binary"] != main["build"]["binary"],
              "distinct functional observer")
        raw = restore(dest, arm)
        obj = json.loads(raw)
        check(raw == compact(obj) and child["stdout"] == vp.digest(raw) and child["exit"] == 0 and
              child["scope"] == "exact-observer-child" and child["source"] == "wait4" and
              0 < child["maximum_kib"] < 2*1024**2, "functional run")
        x = obj["joining"]
        check(base["history"] == obj["history"] and vp.p.same(base["joining"]) == vp.p.same(x),
              "same complete schedule, receipts and rechecks")
        validate(meta["probes"], x)
        digests.append(meta["probes"])
    check(digests[0] == digests[1], "identical exact callback paths and outcomes")
    return digests[0]


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--run", type=Path, nargs=2, metavar=("SOURCE", "WORK"))
    cli.add_argument("--capture", type=Path)
    args = cli.parse_args()
    if args.run:
        run(*[v.resolve() for v in args.run])
    else:
        if args.capture:
            capture(args.capture, HERE / "probe")
        print(verify(HERE / "probe"))
