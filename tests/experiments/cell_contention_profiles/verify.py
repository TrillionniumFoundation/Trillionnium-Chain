"""Verify the recorded schedule and public M09 ledgers, then summarize by condition."""
from argparse import ArgumentParser
from collections import Counter
import hashlib
from itertools import permutations
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
ARMS = ("baseline", "nodelay", "coalesced")
FULL = 2 << 20
LIMITED = 3 * 263119
CONDITIONS = ((2, FULL), (4, FULL), (4, LIMITED))
NETWORK = "dd82a7a03e3b64ec74929734d0a9cdc99af61da5e2d4cf2614a578c7b2374924"
COMBINED = "fa138f815b6a6adc81ce84c67a675521f5b622a286be07193c98d9f3e22a7131"
PERSISTENT = "0a5eb5aba7dc838a73fd05dafbd69412b08cd8347cd839398f74bb85e52adde4"
NODELAY = "9bded82cf8dd3db4703fd15001f9716515a4e0337413d656bdd99f906733bd69"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(header, capacity):
    if capacity:
        require(header["format"] == "M09 capacity control v1", "wrong header")
        probe = (HERE / "contention.rs").read_bytes().split(b"fn main() {")[0]
        probe = probe[:probe.index(b"const CONDITIONS")] + probe[probe.index(b"const SHORT"):]
        probe += (HERE / "capacity.rs").read_bytes().replace(b"//!", b"//")
        if "rlib_sha256" in header:
            hashes = header["rlib_sha256"]
            require(set(hashes) == set(ARMS) | {"serde_json", "tempfile"}
                    and len(set(hashes.values())) == 5
                    and all(len(x) == 64 and x == bytes.fromhex(x).hex() for x in hashes.values()),
                    "bad library identities")
    else:
        probe = (HERE / "contention.rs").read_bytes()
        require(header["format"] == "M09 four-client bursts v1", "wrong header")
    require(header["probe_sha256"] == hashlib.sha256(probe).hexdigest(),
            "probe does not match")
    require(header["cargo_lock_sha256"] == "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e",
            "unreviewed lockfile")
    require(header["patch_sha256"] == {
        "nodelay": "bef30a0519774a3eedcb08e2ac8dd83704197347069ee9bf10ee536073b513fe",
        "coalesced": "0a62fdc918bcfc39a8d5aef88018b25a836ad525a38d2c6a6a5f71c1a73d46da",
    }, "candidate patch mismatch")
    require(header["network_sha256"] == dict(zip(ARMS, (NETWORK, NETWORK, COMBINED))),
            "wrong response code")
    require(header["persistent_sha256"] == dict(zip(ARMS, (PERSISTENT, NODELAY, PERSISTENT))),
            "wrong persistent transport")
    binaries = header["binary_sha256"]
    require(set(binaries) == set(ARMS) and len(set(binaries.values())) == 3
            and all(len(x) == 64 and x == bytes.fromhex(x).hex() for x in binaries.values()),
            "missing build identities")


def schedule(capacity=False):
    orders = list(permutations(ARMS))
    variants = list(permutations(CONDITIONS))
    for rnd in range(12):
        for arm in orders[rnd % 6]:
            for profile in ((2, 3) if rnd % 2 == 0 else (3, 2)):
                limited = [(3, LIMITED), (4, LIMITED)]
                if rnd % 4 >= 2:
                    limited.reverse()
                for workers, budget in (limited if capacity else variants[(rnd // 2 + 1) % 6]):
                    yield rnd, arm, profile, workers, budget


def bounded(value, low, high):
    return type(value) is int and low <= value <= high


def check(row, expected):
    key = ("round", "arm", "profile", "workers", "budget")
    require(tuple(row[k] for k in key) == expected, "unexpected burst order")
    clients = row["clients"]
    require([c["id"] for c in clients] == list(range(4)), "missing or reordered client")
    require(min(c["start_ns"] for c in clients) == 0, "invalid gate origin")
    require(bounded(row["accepted"], 0, 64) and bounded(row["overloaded"], 0, row["accepted"]),
            "connection bounds")
    admitted = row["accepted"] - row["overloaded"]
    require(bounded(row["peak"], 0, min(admitted, row["workers"])), "worker bound")
    require(bounded(row["read_slots"], 0, min(128, admitted * 32)), "read slot bounds")
    require(bounded(row["completed"], max(0, row["read_slots"] - admitted), row["read_slots"]),
            "read slots differ by more than one terminal slot per admitted socket")
    require(bounded(row["sent"], 0, row["budget"]), "response budget")
    minimum_sent, minimum_complete, published, received = 0, 0, 0, 0
    for client in clients:
        require(bounded(client["start_ns"], 0, 2**64) and bounded(client["elapsed_ns"], 1, 2**64),
                "invalid client timestamps")
        manifest, chunks = client["manifest"], client["chunks"]
        require(type(manifest) is bool and bounded(chunks, 0, 16) and (manifest or not chunks),
                "cache contents")
        credited = int(manifest) * 820 + chunks * 16393
        minimum_complete += int(manifest) + chunks
        receipt = client["receipt"]
        if client["result"] == "published":
            published += 1
            require(manifest and chunks == 16, "incomplete publication")
            require(bounded(receipt["dials"], 1, 64) and bounded(receipt["requests"], 17, 64)
                    and bounded(receipt["rejected"], 0, 64), "client attempt bounds")
            require(bounded(receipt["rx"], credited, FULL), "successful response bounds")
            if not receipt["rejected"]:
                frames, volume = (17, 263108) if row["profile"] == 2 else (18, 263119)
                require((receipt["requests"], receipt["rx"], receipt["dials"]) == (frames, volume, 1),
                        "successful transfer differs from the cold probe")
                minimum_complete += frames - 17
            minimum_sent += receipt["rx"]
            received += receipt["rx"]
        else:
            require(client["result"] in ("io", "unavailable", "local_budget") and receipt is None,
                    "unexpected failure or fabricated client counters")
            minimum_sent += credited
    require(published <= admitted and minimum_complete <= row["completed"], "completion bounds")
    require(minimum_sent <= row["sent"], "cache contents exceed the sender ledger")
    if published == 4:
        require(received == row["sent"], "fully successful byte ledgers disagree")


def records(path, capacity):
    if path is not None:
        with path.open("rb") as stream:
            yield from stream
        return
    stem, count, digest = (
        ("capacity", 2, "2d7c61f16e69a18f61f8bbddb5c2daed77f9c041485538ffb5e974367578d8d8")
        if capacity else
        ("bursts", 3, "37c8607a652a3e691ba15b6365ed42e6785cd2f43c0020dfb69e0de3a19592bd")
    )
    checksum = hashlib.sha256()
    for i in range(1, count + 1):
        with (HERE / f"{stem}-{i:02d}.jsonl").open("rb") as stream:
            for line in stream:
                # Git clients may normalize LF to CRLF in local text checkouts.
                checksum.update(line.replace(b"\r\n", b"\n"))
                yield line
    require(checksum.hexdigest() == digest, "recorded stream differs from the reference run")


def read(path=None, capacity=False):
    stream = records(path, capacity)
    identity(json.loads(next(stream)), capacity)
    rows = [json.loads(line) for line in stream]
    require(len(rows) == (144 if capacity else 216), "incomplete burst count")
    for idx, (row, expected) in enumerate(zip(rows, schedule(capacity))):
        try:
            check(row, expected)
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError(f"burst {idx} {expected} failed verification") from exc
    return rows


def times(values):
    ordered = sorted(values)
    if not ordered:
        return None
    return {
        "n": len(ordered), "median_ns": median(ordered),
        "nearest_rank_p95_ns": ordered[(95 * len(ordered) - 1) // 100], "max_ns": ordered[-1],
    }


def progress(row):
    values = [c["chunks"] for c in row["clients"]]
    denom = 4 * sum(v * v for v in values)
    return sum(values) ** 2 / denom if denom else None


def aggregate(rows, capacity=False):
    for profile in (2, 3):
        for workers, budget in ([(3, LIMITED), (4, LIMITED)] if capacity else CONDITIONS):
            for arm in ARMS:
                group = [r for r in rows if (r["arm"], r["profile"], r["workers"], r["budget"])
                         == (arm, profile, workers, budget)]
                require(len(group) == 12, "incomplete group")
                clients = [c for r in group for c in r["clients"]]
                successes = [c for c in clients if c["result"] == "published"]
                failures = [c for c in clients if c["result"] != "published"]
                outcomes = [sum(c["result"] == "published" for c in r["clients"]) for r in group]
                fairness = [x for x in map(progress, group) if x is not None]
                burst_ns = [max(c["start_ns"] + c["elapsed_ns"] for c in r["clients"]) for r in group]
                sent = sum(r["sent"] for r in group)
                published_bytes = len(successes) * 262144
                yield {
                    "profile": profile, "workers": workers, "budget": budget, "arm": arm,
                    "published": len(successes), "attempted": len(clients),
                    "success_by_client_slot": [sum(c["id"] == i for c in successes) for i in range(4)],
                    "bursts_by_publications": {str(i): outcomes.count(i) for i in range(5)},
                    "failures": dict(Counter(c["result"] for c in failures)),
                    "published_latency": times(c["elapsed_ns"] for c in successes),
                    "failed_latency": times(c["elapsed_ns"] for c in failures),
                    "burst_elapsed": times(burst_ns),
                    "published_mib_per_timed_second": published_bytes * 1e9 / (sum(burst_ns) * 2**20),
                    "published_payload_per_response_byte": published_bytes / sent if sent else None,
                    "start_skew": times(max(c["start_ns"] for c in r["clients"]) for r in group),
                    "server_totals": {k: sum(r[k] for r in group)
                                      for k in ("accepted", "overloaded", "completed", "read_slots", "sent")},
                    "peak_workers": max(r["peak"] for r in group),
                    "bursts_at_budget": sum(r["sent"] == budget for r in group),
                    "manifests": sum(c["manifest"] for c in clients),
                    "cached_chunks": sum(c["chunks"] for c in clients),
                    "failed_cached_chunks": sum(c["chunks"] for c in failures),
                    "jain_median": median(fairness) if fairness else None,
                    "jain_defined_bursts": len(fairness),
                }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("observations", nargs="?", type=Path)
    parser.add_argument("--capacity", action="store_true")
    config = parser.parse_args()
    path = config.observations
    print(json.dumps(list(aggregate(read(path, config.capacity), config.capacity)), indent=2))
