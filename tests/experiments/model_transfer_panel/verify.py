"""Bind local Node results and independent paired classifications to the two prior records."""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

from fit import HERE, ROOT, check, design, dump, evo, sha
from native import order
from extra import compute, locked
from contract_wire import H

SUPPORT = HERE.parent / "model_chain_replay"
sys.path.insert(0, str(SUPPORT))
from run import inputs


def eq(a, b, msg):
    check(dump(a) == dump(b), msg)


def ident(s):
    check(isinstance(s, str) and re.fullmatch("[0-9a-f]{64}", s), "reference")
    return bytes.fromhex(s)


def verify_round(r, item, model, parent, root, start, author):
    eq([item["parent"], item["artifact"], item["start_tip"]], [parent, model["artifact"], start],
       "branch and model")
    for k in ("transaction", "end_tip"):
        ident(item[k])
    score = model["score"]
    cid = ident(item["candidate"])
    total = struct.pack("<Q", score)
    leaf = H("allocation-leaf", cid, author, total)
    expected = H("release", ident(parent), cid, struct.pack("<Q", 1000), leaf, total)
    eq(expected.hex(), item["release"], "native release reference")
    ev = item["evidence"]
    eq(ev[:5], [root, model["previous"], model["current"], model["strongest"], score], "task window evidence")
    eq(len(ev), 6, "evidence length")
    ident(ev[5])
    b = 128 * r
    h, tip, through, digest, block, ok, actual = item["closure"]
    for k in (tip, digest, block):
        ident(k)
    eq([h, through, ok, actual], [b + 54, b + 48, True, score], "closure readback")
    obs = item["observations"]
    eq(len(obs), 3, "observation count")
    for depth, point in zip([0, 5, 6], obs):
        now = b + 56 + depth
        ident(point[1])
        eq(point, [now, point[1], now, depth, 2 * depth, 12, depth == 6], "confirmation")
    if r == 1:
        eq(item["end_tip"], obs[-1][1], "last observed tip")


def readback(data, path):
    schedule = order(data)
    p = data
    meta = json.loads((path / "receipts.json").read_text())
    eq(inputs(ROOT, SUPPORT), meta["helper"], "helper sources")
    code = (SUPPORT / "observer.rs").read_text()
    prefix = code[:code.index("const KEYS:")] + code[code.index("fn open("):code.index("fn main()")]
    source = "#![allow(dead_code)]\n" + prefix + (HERE / "window.rs").read_text()
    eq(sha(source.encode()), meta["rust_source"], "compiled source")
    eq(sha((HERE / "native.py").read_bytes()), meta["driver"], "launcher")
    eq(sha(dump(data).encode()), meta["plan"], "materialized controls")
    eq(len(meta["runs"]), len(schedule), "run count")
    vector = evo.vector()
    first = None
    by_name = {}
    clocks = []
    for i, ((owner, arm), record) in enumerate(zip(schedule, meta["runs"])):
        raw = (path / f"trial-{i}.json").read_bytes()
        eq([sha(raw), record["exit"]], [record["stdout"], 0], "receipt")
        d = json.loads(raw)
        eq([d["producer"], d["strategy"]], [owner, arm], "execution order")
        for k in ("genesis", "network"):
            ident(d[k])
        check(d["network"] != vector["context"]["network"], "different genesis context")
        check(0 < d["elapsed_ns"] < record["process_ns"], "clock")
        clocks.append(d["elapsed_ns"])
        packet_bytes = 190 * 49508 + 1965 + 1443 + 255 * 4 + 327 * 4 + 344 * 2 + 24
        eq(d["packet_bytes"], packet_bytes, "packet accounting")
        old, new = d["rounds"]
        author = ident(vector["author"])
        verify_round(0, old, p["models"]["parent"], vector["context"]["params"]["factor_genesis_artifact"],
                     p["roots"][0], d["genesis"], author)
        verify_round(1, new, p["models"][arm], old["release"], p["roots"][1], old["end_tip"], author)
        anchor = [d["network"], d["genesis"], old]
        first = anchor if first is None else first
        eq(first, anchor, "shared first release")
        eq(by_name.setdefault(arm, new), new, "backend equivalence")
    eq(len(by_name), len(design.ARMS), "all scheduled")
    # Distinct training procedures can emit identical candidate bytes.
    for a in design.ARMS:
        for b in design.ARMS:
            identical = p["models"][a]["model"] == p["models"][b]["model"]
            eq(by_name[a] == by_name[b], identical, "equivalent records")
            for k in ("transaction", "candidate", "artifact", "release", "end_tip"):
                eq(by_name[a][k] == by_name[b][k], identical, "same " + k)
    eq(len(set(row["release"] for row in by_name.values())), 3, "distinct successors")
    return dict(trials=len(clocks), schedules=[list(x) for x in schedule], blocks=len(clocks) * 190,
                independent_histories=None, distinct_histories=3, reopened_pairs=2 * len(clocks),
                first_release=first[2]["release"], genesis=first[1], network=first[0],
                successor_releases={k: v["release"] for k, v in by_name.items()}, elapsed_ns=clocks,
                bytes_per_trial=packet_bytes)


def join(data, path):
    chain = readback(data, path)
    panel = compute(data)
    checks = panel["candidate_metrics"]
    results = {}
    for name in design.ARMS:
        confirmed = name in chain["successor_releases"] and all(
            [owner, name] in chain["schedules"] for owner in ("legacy", "authenticated_v1"))
        results[name] = dict(both_confirmed=confirmed, accuracy_conditions=checks[name]["accuracy_conditions"],
                             pass_panel=confirmed and checks[name]["accuracy_conditions"],
                             improvement_over_rule=checks[name]["beats_rule"])
    return dict(native=chain, panel=panel["panel"], primary=panel["primary"], decisions=results,
                detail_digest=sha(dump(panel).encode()), independent_gain=None, final_use=None,
                production_activation=False, verified_training_earning=None), panel


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", nargs="?", type=Path, default=HERE / "observations")
    args = parser.parse_args()
    result, detail = join(locked(), args.records)
    eq(detail, json.loads((HERE / "extra.json").read_bytes()), "paired panel")
    if args.records.resolve() == (HERE / "observations").resolve():
        eq(result, json.loads((HERE / "summary.json").read_bytes()), "readback")
    print(dump(result), end="")
