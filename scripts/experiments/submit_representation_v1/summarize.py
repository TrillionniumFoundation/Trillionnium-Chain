"""Check complete local session trials and report bytes separately from time."""
import argparse
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
SOURCE = "c1ec1964bced32270108417e10f0a5a33b937502031360af6a24f21a2c1ae831"
CAPTURES = [
    "ac47d30e0629b6a5e149eb89ff10a1ecb7fb5fc3c6d518804e3ea07b10b144f2",
    "2529c7ce3f7ba8082ffe223a619544dd4d10e7440cfeeba021ca82e6811c097f",
    "928c00504d8c38e4b4ecd379929c6a8eb058edb5880f0ef49328afdd4799c19b",
]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def positive(values):
    require(all(type(v) is int and v > 0 for v in values), "invalid measurement")


def check(row, index):
    require(row["rep"] == index and row["same_state"] is True, "run identity or cold state")
    require(all(row[k] == 16 for k in ("handshakes", "records", "inbound_signatures")), "node counters")
    obs = row["observations"]
    require([x["height"] for x in obs] == list(range(1, 17)), "height coverage")
    require([(x["height"], c["kind"], c["checks"]) for x in obs for c in x["commands"]]
            == [(1, 18, 1), (2, 21, 2), (3, 6, 1), (16, 14, 1)], "changed command profile")
    for j, x in enumerate(obs):
        require(x["identity"] is True and x["sent_original"] is True, "no original submission")
        require(x["start"] == (j+index) % 3 and len(x["pack_ns"]) == 3, "comparison order")
        positive(x["pack_ns"])
        positive([x[n] for n in ("packet_B", "request_B", "packed_B", "reply_B", "check_ns",
                                 "prepare_ns", "exchange_ns", "expand_ns")])
        require(x["packed_B"] == x["packet_B"]+3499 and x["request_B"] == 2*x["packet_B"]+3522,
                "unexpected frame expansion")
    require([g["per_session"] for g in row["grid"]] == [1, 4, 16], "grid coverage")
    for g in row["grid"]:
        require(g["sessions"]*g["per_session"] == 16, "wrong session count")
        require(len(g["elapsed_ns"]) == 2 and len(g["bytes"]) == 2, "missing comparison arm")
        positive(g["elapsed_ns"])
        for mode, key in enumerate(("request_B", "packed_B")):
            arm = g["bytes"][mode]
            require(len(arm) == 4, "missing byte component")
            positive(arm)
            require(arm[2] > sum(x[key] for x in obs), "missing framing")
        require(g["bytes"][0][3] == g["bytes"][1][3], "different acknowledgment bytes")


def timing(values):
    values = sorted(values)
    return {"median_us": median(values)/1000, "p95_us": values[ceil(.95*len(values))-1]/1000}


def summarize(folder, archived):
    require(sha256((HERE/"submit_observation_v1.rs").read_bytes()).hexdigest() == SOURCE,
            "measurement source differs")
    runs = []
    for i, pin in enumerate(CAPTURES, 1):
        data = (folder/f"measure{i}.jsonl").read_bytes()
        if archived:
            require(sha256(data).hexdigest() == pin, "archived observation bytes changed")
        batch = [json.loads(line) for line in data.splitlines()]
        require(len(batch) == 6, "incomplete set")
        for index, row in enumerate(batch):
            check(row, index)
        runs.extend(batch)
    packets = [x for row in runs for x in row["observations"]]
    times = {label: timing(x["pack_ns"][i] for x in packets)
             for i, label in enumerate(("decode_hex", "reencode_known", "lookup_known"))}
    for name in ("expand", "check", "exchange"):
        times[name] = timing(x[name + "_ns"] for x in packets)
    sizes = {name: median(sum(x[name] for x in r["observations"]) for r in runs)
             for name in ("packet_B", "request_B", "packed_B", "reply_B")}
    grid = []
    for i, capacity in enumerate((1, 4, 16)):
        arm = [r["grid"][i] for r in runs]
        pairs = [[sum(x) for x in g["bytes"]] for g in arm]
        delta = [g["elapsed_ns"][1]-g["elapsed_ns"][0] for g in arm]
        grid.append(dict(per_session=capacity,
                         original_bytes=median(p[0] for p in pairs),
                         compact_bytes=median(p[1] for p in pairs),
                         median_fraction_saved=median(1-b/a for a, b in pairs),
                         original_ms=median(g["elapsed_ns"][0] for g in arm)/1.e6,
                         compact_ms=median(g["elapsed_ns"][1] for g in arm)/1.e6,
                         paired_delta_ms=median(delta)/1.e6,
                         compact_faster_pairs=sum(x < 0 for x in delta)))
    return dict(schema="submit-representation-observation-v1", archived=archived,
                campaigns=3, paired_trials=len(runs), original_node_packets=len(packets),
                median_original_series=sizes, packet_timing=times, private_socketpair=grid,
                nodes_receive_compact=False, service_throughput_measured=False,
                model_gain_measured=False, production_activation=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fresh", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.fresh or HERE/"data", args.fresh is None), indent=2, allow_nan=False))
