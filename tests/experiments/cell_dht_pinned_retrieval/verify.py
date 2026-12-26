"""Read-only offline consistency checks for the recorded native loopback runs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics

from fixture import fixture, pieces

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXPECTED = {
    "trnm_data_availability": "54e5b0d859e35b72c23244274600e5eb227f395e12481e00b2b30ccb0dd0dbf4",
    "serde_json": "5a8c9a8e92c2d270ba418dc3c1b7e3e2b9b3669b0ee5b95aca2d8b132ca3cf6e",
    "hex": "056c999745597dbe470696374934a2b0a184d6c59bbb8375ad07b85896f2a1eb",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(meta):
    check(meta["base"] == "660e56ddb933c9a30740599d86ea932d07dc6f5e", "source label")
    check(meta["libraries"] in (EXPECTED, None), "retained libraries")
    check(meta["probe"] == {p:digest(HERE / p) for p in ("run.py","fixture.py","retrieve.rs")},
          "observation probe sources")
    check(len(bytes.fromhex(meta["binary"])) == 32 and bool(meta["rustc"]), "build record")
    check(meta["lock"] == "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e",
          "lock identity")
    root = ROOT / "trillionnium"
    if not root.exists():
        print("No checkout found, skipping comparison against the native source files.")
        return
    check(digest(root / "Cargo.lock") == meta["lock"], "local Cargo.lock")
    directory = root / "crates/trnm-data-availability/src/cell"
    names = ("bep52.rs", "bep52_peer.rs", "bep52_peer/dht.rs",
             "bep52_peer/dht/lookup.rs", "version.rs", "version_content.rs")
    check(meta["native"] == {n:digest(directory / n) for n in names}, "native source files")


def state(files, roles):
    unique = {chunk for role in roles for chunk in pieces(files[role]["data"])}
    size = sum(32 + len(part) for part in unique)
    size += sum(32 + len(files[r]["wire"]) for r in roles)
    return {"files":len(roles), "chunks":len(unique), "logical":size}


def verify_trial(trial, order, files, owners):
    check(trial["order"] == order, "balanced order")
    seeds, route, events = trial["seeds"], trial["udp"], trial["events"]
    check(set(seeds) == set(files) and len(route) == 2, "participants")
    check([len(hop) for hop in events] == [3, 3], "one lookup per missing member")
    ports = route + [seed["port"] for seed in seeds.values()]
    check(len(set(ports)) == 5 and all(1 <= p <= 65535 for p in ports), "closed scope")
    for role, seed in seeds.items():
        check(seed["id"] == files[role]["key"].hex() and seed["magnet"] == files[role]["magnet"],
              "seed identity")
        check(seed["cas"] == state(files, {role}), "dedicated seed CAS")
    check(len(trial["live"]) == len(trial["offline"]) == 2, "live and offline pairs")
    cursor, existing, cached = 0, set(), set()
    totals = Counter()
    observed = []
    for i, row in enumerate(trial["live"] + trial["offline"]):
        owner = owners[order[i % 2]]
        check(row["before"] == state(files, existing), "CAS before")
        check((row["tcv1"],row["tcv2"]) == (owner["tcv1"], owner["tcv2"]), "pinned version")
        check(row["scan"] == {"attempts":1,"bytes":49170,"chunks":5}, "one complete scan")
        check(0 < row["elapsed_ns"] < 10**10, "deadline")
        check([m["id"] for m in row["members"]] == sorted(owner["roles"]), "complete coverage")
        usage = dict(complete=2, udp=0, tcp=0, rx=0, tx=0, rx_msg=0, tx_msg=0)
        payload = 0
        for member in row["members"]:
            role = owner["roles"][member["id"]]
            seed = seeds[role]
            check((member["role"],member["uri"]) == (role,seed["magnet"]), "magnet and role")
            chunks = pieces(files[role]["data"])
            missing = [part for part in chunks if part not in cached]
            received = sum(map(len,missing))
            check(member["cached"] == len(chunks)-len(missing) and member["downloaded"] == len(missing)
                  and member["payload"] == received, "payload accounting")
            check(0 <= member["lookup_ns"] <= row["elapsed_ns"], "lookup interval")
            payload += received
            cached.update(chunks)
            existing.add(role)
            if not missing:
                check(member["route"] == [] and member["supplier"] is None, "cached peer access")
                continue
            check(i < 2 and member["route"] == route and member["supplier"] == seed["port"],
                  "two-hop routing and chosen supplier")
            for hop, target in enumerate([route[1],seed["port"]]):
                event = events[hop][cursor]
                check(event == dict(topic=seed["magnet"][-64:-24], target=target,
                                    rx=108, tx=(109,90)[hop]), "BEP5 query and compact target")
                usage["udp"] += 1
                usage["rx"] += event["tx"]
                usage["tx"] += event["rx"]
                usage["rx_msg"] += 1
                usage["tx_msg"] += 1
            cursor += 1
            server = seed["usage"]
            check(server["complete"] == server["udp"] == 0 and server["tcp"] == 1, "seed session")
            check(server["tx"] > received and server["rx"] > 0, "TCP payload and framing")
            usage["tcp"] += 1
            # read_frame charges before the final zero-byte EOF on each seed.
            check((server["rx_msg"], server["tx_msg"]) == (5+len(missing), 4+len(missing)),
                  "frame attempts including the closing read")
            usage["rx"] += server["tx"]
            usage["tx"] += server["rx"]
            usage["rx_msg"] += server["tx_msg"]
            usage["tx_msg"] += server["rx_msg"] - 1
        check(row["usage"] == usage, "client vs opposite socket counters")
        check(usage["udp"] + usage["tcp"] <= 6, "one shared operation budget")
        check(row["after"] == state(files, existing), "CAS after")
        check(payload == [49170,16385,0,0][i], "byte conservation by phase")
        check((usage["rx"],usage["tx"]) == [(50293,795),(16940,389),(0,0),(0,0)][i],
              "native profile wire totals")
        totals.update(usage)
        totals.update(payload=payload, version_reads=1, scan_bytes=row["scan"]["bytes"])
        observed.append(row["elapsed_ns"])
    check(cursor == 3 and len(cached) == 7 and existing == set(seeds), "shared CAS union")
    return totals, observed


def verify(path):
    record = json.loads(path.read_text(encoding="utf-8"))
    source(record["meta"])
    files, owners = fixture()
    check(owners["a"]["tcv2"] != owners["b"]["tcv2"], "distinct owner pins")
    check(len(record["trials"]) == 6, "all rounds")
    total, times = Counter(), []
    for trial, order in zip(record["trials"], ["ab","ba"]*3):
        counts, durations = verify_trial(trial, order, files, owners)
        total.update(counts)
        times.append(durations)
    medians = [round(statistics.median(col)/1e6, 3) for col in zip(*times)]
    print(json.dumps({"rounds":6, "status":"PASS", "totals":dict(total),
                      "first_second_offline1_offline2_median_ms":medians}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", nargs="?", type=Path, default=HERE / "observations.json")
    parser.add_argument("--serial-log", type=Path, help="optional original M09 serial log")
    args = parser.parse_args()
    if args.serial_log:
        excerpt = json.loads((HERE / "native-tests.json").read_text())
        check(excerpt["log_sha256"] == digest(args.serial_log), "original serial log identity")
        lines = args.serial_log.read_text().splitlines()
        check(all(lines[int(i)-1] == text for i,text in excerpt["lines"].items()), "native excerpt")
        print("Serial M09 log digest and selected lines match.")
    verify(args.record)
