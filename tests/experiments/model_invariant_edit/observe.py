"""Recheck a matched pair of two-owner histories against the exact common parent."""
import json

from learn import HERE, ROOT, PANEL, dump, sha, check, evo, manifest
from measure import frozen
import native
from verify import inputs, verify_round, SUPPORT, eq


def pair(data, folder):
    plan = data["models"]
    schedule = native.order(data)
    eq(len(schedule), 2, "paired runs")
    receipts = json.loads((folder / "receipts.json").read_bytes())
    eq(receipts["helper"], inputs(ROOT, SUPPORT), "original build inputs")
    eq(receipts["driver"], sha((PANEL / "native.py").read_bytes()), "native driver")
    common = (SUPPORT / "observer.rs").read_text()
    pre = common[:common.index("const KEYS:")] + common[common.index("fn open("):common.index("fn main()")]
    expected = "#![allow(dead_code)]\n" + pre + (PANEL / "window.rs").read_text()
    eq(receipts["rust_source"], sha(expected.encode()), "native observer")
    eq(receipts["plan"], sha(dump(data).encode()), "model and score pin")
    baseline = json.loads((PANEL / "observations/trial-0.json").read_bytes())
    vector = evo.vector()
    signer = bytes.fromhex(vector["author"])
    seen, elapsed = [], []
    for i, ((owner, name), row) in enumerate(zip(schedule, receipts["runs"], strict=True)):
        trace = (folder / f"trial-{i}.json").read_bytes()
        eq((row["stdout"], row["exit"]), (sha(trace), 0), "process receipt")
        event = json.loads(trace)
        check(0 < event["elapsed_ns"] < row["process_ns"], "execution time")
        elapsed.append(event["elapsed_ns"])
        eq((event["producer"], event["strategy"]), (owner, name), "order")
        for field in ("network", "genesis", "packet_bytes"):
            eq(event[field], baseline[field], "same context " + field)
        first, last = event["rounds"]
        eq(first, baseline["rounds"][0], "same first release")
        verify_round(0, first, plan["parent"], vector["context"]["params"]["factor_genesis_artifact"],
                     data["roots"][0], event["genesis"], signer)
        verify_round(1, last, plan[name], first["release"], data["roots"][1], first["end_tip"], signer)
        seen.append(last)
    eq(seen[0], seen[1], "shared successor")
    return dict(trials=2, blocks=380, distinct_histories=1, reopened_pairs=4,
                parent=first["release"], child=last["release"], observed=last["observations"],
                score=last["evidence"][4], bytes_per_history=event["packet_bytes"], elapsed_ns=elapsed)


def fresh(data, out):
    native.execute(ROOT, PANEL, SUPPORT, data, manifest()[0], out)


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    arg = argparse.ArgumentParser()
    arg.add_argument("--out", type=Path, required=True)
    fresh(frozen()[0], arg.parse_args().out.resolve())
