"""Validate candidate identities, observed confirmation dates and cross-panel arithmetic."""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

from native import ORDER
from order import cap, exhaustive
from permutations_check import run as count_orders
from plan import ARMS, HERE, ROOT, check, evo, make, sha
from contract_wire import H

SUPPORT = HERE.parent / "model_chain_replay"
sys.path.insert(0, str(SUPPORT))
from run import inputs, dump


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
    score = 666666
    cid = ident(item["candidate"])
    total = struct.pack("<Q", score)
    leaf = H("allocation-leaf", cid, author, total)
    expected = H("release", ident(parent), cid, struct.pack("<Q", 1000), leaf, total)
    eq(expected.hex(), item["release"], "native release reference")
    ev = item["evidence"]
    eq(ev[:5], [root, (2, 0)[r], 6, 2, score], "task window evidence")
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


def run(data, path, rebuild=False):
    p = data
    meta = json.loads((path / "receipts.json").read_text())
    eq(inputs(ROOT, SUPPORT), meta["helper"], "helper sources")
    code = (SUPPORT / "observer.rs").read_text()
    prefix = code[:code.index("const KEYS:")] + code[code.index("fn open("):code.index("fn main()")]
    source = "#![allow(dead_code)]\n" + prefix + (HERE / "window.rs").read_text()
    eq(sha(source.encode()), meta["rust_source"], "compiled source")
    eq(sha((HERE / "native.py").read_bytes()), meta["driver"], "launcher")
    eq(sha(dump(data).encode()), meta["plan"], "materialized controls")
    eq(len(meta["runs"]), len(ORDER), "run count")
    vector = evo.vector()
    first = None
    by_name = {}
    clocks = []
    for i, ((owner, arm), record) in enumerate(zip(ORDER, meta["runs"])):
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
        verify_round(0, old, p["models"]["old72"], vector["context"]["params"]["factor_genesis_artifact"],
                     p["roots"][0], d["genesis"], author)
        verify_round(1, new, p["models"][arm], old["release"], p["roots"][1], old["end_tip"], author)
        anchor = [d["network"], d["genesis"], old]
        first = anchor if first is None else first
        eq(first, anchor, "shared first release")
        eq(by_name.setdefault(arm, new), new, "backend equivalence")
    for k in ("artifact", "transaction", "candidate", "release", "end_tip"):
        eq(len({by_name[name][k] for name in ARMS}), 3, "distinct " + k)
    eq(len({v["evidence"][-1] for v in by_name.values()}), 3, "distinct evidence")
    panels = {k: {f: v[f] for f in ("correct", "visits", "corrections", "artifact")}
              for k, v in p["models"].items()}
    historical_controls = max(p["controls"][c][0] for c in ("current", "best_single", "mean_merge", "pooled"))
    limits = [cap(25, historical_controls, n) for n in (3, 24, 25)]
    return dict(runs=len(ORDER), histories=len(by_name), shared_first_release=first[2]["release"],
                second_releases={k: v["release"] for k, v in by_name.items()}, packets_per_history=190,
                packet_bytes_per_history=packet_bytes, wall_ns=clocks, controls=p["controls"],
                models=panels, permutations=count_orders(rebuild), score_graphs=exhaustive(),
                historical_remaining_limits=limits, independent_gain=None, final_use=None,
                production_activation=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", nargs="?", type=Path, default=HERE / "observations")
    parser.add_argument("--rebuild", action="store_true", help="rerun independent C++ enumeration")
    args = parser.parse_args()
    summary = run(make(), args.observations, args.rebuild)
    if args.observations.resolve() == (HERE / "observations").resolve():
        eq(summary, json.loads((HERE / "summary.json").read_text()), "retained readback")
    print(dump(summary), end="")
