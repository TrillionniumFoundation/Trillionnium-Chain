"""Read only the fixed public aggregate panel. Never propose or pay for work."""
from fractions import Fraction
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "formal" / "pon-nakamoto-v1"))
import evaluation

CONTROLS = ("local", "rewired", "dense", "ridge", "nearest", "adam", "bp")
ARMS = (*CONTROLS, "graph")
REVISION = "b454845e9fe4f1263f4f304e6e2e31a00a6dbc87"
PINS = {
    "freeze.json": "47b300a254e39d8cd56a522f604de695892689b7798c7142cdfafda526d9b4a9",
    "panel.json": "39a1e422bfc9406c0a590ad7c7f88900fedee33e36cc630d187f9c74c5cc7258",
    "times.json": "38a7f65e5eebb4baac9b49e07703f03f5a71b67d90d06a91023e99fdedf89101",
    "repeat_times.json": "d5723ca38e7bf4b692d247c72d6fb600bb7bc64502a97a99523534750426ff92",
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def bounded(x, maximum):
    return type(x) is int and 0 <= x <= maximum


def read(folder):
    for name, pin in PINS.items():
        raw = (Path(folder)/name).read_bytes()
        require(sha256(raw).hexdigest() == pin, "observation identity")
        yield json.loads(raw)


def paired(gains):
    plus, minus = sum(x > 0 for x in gains), sum(x < 0 for x in gains)
    n = plus+minus
    tail = Fraction(sum(comb(n, j) for j in range(plus, n+1)), 2**n)
    mean = sum(gains, Fraction(0))/len(gains)
    return dict(wins=plus, losses=minus, ties=len(gains)-n, mean=str(mean),
                upper_sign=str(tail), signal=bool(mean > 0 and tail <= Fraction(1, 60)))


def summarize(block, expected):
    groups = block["groups"]
    require(groups == expected and len(groups) == 40 and block["dialogs"] == 40, "group set")
    n = sum(t for _, t in groups)
    by_arm = block["correct"]
    require(set(by_arm) == set(block["diagnostics"]) == set(ARMS), "arm coverage")
    exact, macro, pooled, expanded = {}, {}, {}, {}
    rows = [{"source_group": str(g), "id": f"{g}/{j}", "label": 1}
            for g, total in groups for j in range(total)]
    for arm, counts in by_arm.items():
        require(len(counts) == len(groups), "counts")
        values, preds = [], []
        for hits, (_, total) in zip(counts, groups, strict=True):
            require(bounded(hits, total), "out of bounds")
            values.append(Fraction(hits, total))
            # Synthetic counts in canonical order preserve only group means.
            preds.extend([1]*hits + [0]*(total-hits))
        exact[arm] = values
        macro[arm] = sum(values)/len(values)
        pooled[arm] = str(Fraction(sum(counts), n))
        require(evaluation.macro_accuracy(rows, preds) == macro[arm], "macro mismatch")
        expanded[arm] = preds
        d = block["diagnostics"][arm]
        require(set(d) == {"first", "complete", "decisions", "timeouts"}, "diagnostics")
        require(bounded(d["first"], n) and d["first"] >= sum(counts), "first action")
        require(bounded(d["complete"], 40) and d["complete"] == values.count(1), "dialogues")
        require(bounded(d["timeouts"], n-sum(counts)), "timeouts")
        require(bounded(d["decisions"], 8*n), "decisions")
        if arm == "nearest":
            require(d["decisions"] == d["timeouts"] == 0, "retrieval")
        else:
            require(d["decisions"] >= n + 7*d["timeouts"], "decision coverage")
    return macro, pooled, exact, rows, expanded


def cost(clock):
    keys = {"input", "train_features", "examples", "cluster", "bank", "ridge",
            "adam", "bp", "cal_features", "select_edges", "test_features", "total"}
    keys.update(f"{phase}/{a}" for phase in ("cal", "test") for a in ARMS)
    require(set(clock) == keys, "cost coverage")
    for r in clock.values():
        require(set(r) == {"wall_ns", "cpu_ns"} and
                all(bounded(v, 2**63-1) and v for v in r.values()), "measurement")
    for key in ("wall_ns", "cpu_ns"):
        require(sum(v[key] for k, v in clock.items() if k != "total") <= clock["total"][key],
                "impossible timer sum")
    return clock["total"]


def check(freeze, panel, times, repeat):
    require(freeze["schema"] == "hepta.bfcl.freeze.v1" and
            panel["schema"] == "hepta.bfcl.panel.v1", "scope")
    require(panel["public_replay"] is True and panel["installation"] is False and
            panel["payment"] is False, "public only")
    raw = json.dumps(freeze, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    require(panel["lock"] == sha256(raw).hexdigest(), "freeze binding")
    splits = freeze["splits"]
    require([len(s) for s in splits] == [119, 40, 40] and
            [sum(n for _, n in s) for s in splits] == [437, 155, 142], "scope sizes")
    require(all(bounded(g, 198) and bounded(n, 734) and n for s in splits for g, n in s)
            and [g for s in splits for g, _ in s] == list(range(199)), "partition")
    cal = summarize(panel["calibration"], splits[1])[0]
    require({k: str(v) for k, v in cal.items()} == freeze["accuracy"], "calibration drift")
    ref = max(CONTROLS, key=cal.get)
    require(ref == freeze["reference"] == panel["reference"], "reference drift")
    scores, pooled, exact, rows, expanded = summarize(panel["test"], splits[2])
    comparisons = []
    for name in (ref, "local", "rewired"):
        delta = [a-b for a, b in zip(exact["graph"], exact[name], strict=True)]
        pair = paired(delta)
        # The actual production-facing reference has a different floor (4 tests).
        oracle = evaluation.assess(rows, expanded["graph"], expanded[name])
        require((pair["wins"], pair["losses"], pair["mean"]) ==
                (oracle["wins"], oracle["losses"], str(Fraction(
                    oracle["mean_gain_numerator"], oracle["mean_gain_denominator"]))),
                "paired discrepancy")
        require(oracle["public_reward_eligible"] is False, "scope escalation")
        comparisons.append(dict(control=name, **pair, separate_four_test_gate=oracle["cluster_gate"]))
    return dict(schema="chain.bfcl.public-replay.v1", upstream=REVISION, pins=PINS,
                frozen_reference=ref, macro={a: str(x) for a, x in scores.items()},
                per_turn=pooled, comparisons=comparisons, total_times=[cost(times), cost(repeat)],
                exploratory_signal=all(r["signal"] for r in comparisons),
                raw_predictions_replayed=False, verified_new_user_groups=0,
                authenticated_execution=False, installation=False,
                paid=False, consensus_admission=False)


if __name__ == "__main__":
    print(json.dumps(check(*read(sys.argv[1])), indent=2, sort_keys=True))
