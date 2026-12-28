"""Independently replay TCM1 identities, counters and query sizes for this cohort."""

import hashlib
import json
import statistics
import struct
import sys
from collections import defaultdict
from pathlib import Path

SIZES = (52, 1028, 3084, 3644, 7756, 16384, 70000, 524288)
ARMS = (0, 1, 2, 4)
CHUNK = 16384
SIGNATURE = 3309
RECORD = 291 + SIGNATURE
LOOKUP_RESPONSE = 28 + 1 + RECORD + SIGNATURE
ANNOUNCE_RESPONSE = 28 + 32 + SIGNATURE
LOOKUP_REQUEST = 319
ANNOUNCE_REQUEST = LOOKUP_REQUEST + RECORD + SIGNATURE
RAW = Path(__file__).with_name("measured.jsonl")
MEASURED = "46bc56fdbb9bb0f6cad6f07fad1ddfc77e24663a58ef42474c2ce1f7e0f4d817"


def check(condition, name):
    if not condition:
        raise ValueError(name)


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "duplicate field")
    return obj


def sha(data):
    return hashlib.sha256(data).digest()


def payload(size):
    return (bytes(range(251)) * ((size + 250) // 251))[:size]


def manifest(size):
    data = payload(size)
    pieces = [data[i:i + CHUNK] for i in range(0, size, CHUNK)]
    check(len(set(pieces)) == len(pieces), "fixture requires distinct chunks")
    family = b"auth-discovery-v3"
    wire = (b"TCM1" + bytes([len(family)]) + family
            + b"".join(bytes([field]) * 32 for field in range(5, 10))
            + struct.pack(">Q32sII", size, sha(data), CHUNK, len(pieces))
            + b"".join(struct.pack(">I32s", len(p), sha(p)) for p in pieces))
    return sha(b"trnm.cell-manifest.v1\0" + wire).hex(), len(wire), len(pieces)


def schedule():
    for rep in range(4):
        for i, size in enumerate(SIZES):
            for position in range(4):
                yield (rep, size, position, ARMS[(i + rep + position) % 4])


def counter_types(x):
    if isinstance(x, list):
        return all(counter_types(y) for y in x)
    return type(x) is int and 0 <= x < 2**64


def parse(data):
    return [json.loads(line, object_pairs_hook=unique) for line in data.splitlines()]


def read(path):
    data = path.read_bytes()
    if path.resolve() == RAW.resolve():
        check(sha(data).hex() == MEASURED, "frozen run")
    return parse(data)


def analyze(rows):
    check(len(rows) == 128, "incomplete roster")
    lookup = {size: manifest(size) for size in SIZES}
    samples = defaultdict(list)
    total = defaultdict(int)
    for row, (rep, size, position, sources) in zip(rows, schedule(), strict=True):
        check(isinstance(row, dict) and set(row) == {
            "size", "sources", "rep", "position", "manifest", "reads", "announce", "service"
        }, "fields")
        check(all(counter_types(v) for k, v in row.items() if k != "manifest"), "counters")
        check([row[k] for k in ("rep", "size", "position", "sources")] ==
              [rep, size, position, sources], "order or source count")
        identity, length, n = lookup[size]
        check(row["manifest"] == identity, "manifest")
        check(row["service"] == [[3, 7, 3]] * sources, "directory observations")
        check(len(row["announce"]) == sources, "announcement count")
        for costs, micros in row["announce"]:
            check(costs == [1, ANNOUNCE_RESPONSE, 3, 1] and type(micros) is int, "announce")
            total["announces"] += 1
            total["announce_responses"] += costs[1]
            total["inferred_announce_requests"] += ANNOUNCE_REQUEST
        check(len(row["reads"]) == 2, "read pair")
        for warm, (received, discover, micros) in enumerate(row["reads"]):
            check(type(micros) is int, "time")
            check(discover == [sources, sources * LOOKUP_RESPONSE, 2 * sources, 0], "lookup")
            # The total already includes the discovery subset. TCS1 sends
            # one nine-byte header each for the manifest and each new chunk.
            objects = 0 if warm else 1 + n
            data_bytes = 0 if warm else size + length + 9 * objects
            check(received == [objects + sources, data_bytes + discover[1],
                               0 if warm else size, n if warm else 0,
                               0 if warm else n, 0 if warm else 1], "total")
            total["reads"] += 1
            total["fetch_responses"] += received[1]
            total["fetch_connections"] += received[0]
            total["included_discovery_responses"] += discover[1]
            total["downloaded_payload"] += received[2]
            total["inferred_fetch_requests"] += objects * 37 + sources * LOOKUP_REQUEST
            samples[(size, sources, warm)].append(micros)
    return dict(total), samples


def summary(rows):
    total, samples = analyze(rows)
    table = []
    for size in SIZES:
        for d in ARMS:
            times = [statistics.median(samples[(size, d, w)]) for w in (0, 1)]
            table.append([size, d, *times])
    return {"scope": "single TCM1 loopback", "counts": total,
            "columns": ["payload", "directories", "cold_median_us", "warm_median_us"],
            "medians": table}


if __name__ == "__main__":
    print(json.dumps(summary(read(Path(sys.argv[1]) if len(sys.argv) > 1 else RAW)),
                     sort_keys=True))
