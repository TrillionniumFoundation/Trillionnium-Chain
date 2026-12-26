"""Independently reconcile the 216 observations against the original probe."""
import argparse
import itertools
import json
from pathlib import Path
from statistics import median

ARMS = ("baseline", "nodelay", "coalesced")
# Native counters recorded by the original two-arm probe, in the order
# (connections, complete responses, bytes sent on fully successful transfers).
EXPECTED = {
    (16384, 1): (17, 17, 263108),
    (16384, 2): (1, 17, 263108),
    (16384, 3): (1, 18, 263119),
    (65536, 1): (5, 5, 262568),
    (65536, 2): (1, 5, 262568),
    (65536, 3): (1, 6, 262578),
}


def verify(report):
    if report["probe_sha256"] != "6ed6adde1b29db746d672dc1354f665dacb0095e4e60204f7c11c8070fe0c17d":
        raise ValueError("unexpected benchmark")
    if report["cargo_lock_sha256"] != "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e":
        raise ValueError("unexpected Cargo.lock")
    if set(report["binary_sha256"]) != set(ARMS) or len(set(report["binary_sha256"].values())) != 3:
        raise ValueError("expected three binary identities")
    rows = report["samples"]
    if len(rows) != 216 or len(report["summary"]) != 6:
        raise ValueError("incomplete report")
    arms = list(itertools.permutations(ARMS))
    profiles = list(itertools.permutations((1, 2, 3)))
    durations = {pair: {a: [] for a in ARMS} for pair in EXPECTED}
    for index, row in enumerate(rows):
        rnd, position = divmod(index, 18)
        build, offset = divmod(position, 6)
        arm = arms[rnd % 6][build]
        size = (16384, 65536)[(rnd + offset // 3) % 2]
        profile = profiles[rnd % 6][offset % 3]
        if (row["round"], row["arm"], row["chunk_bytes"], row["profile"]) != (rnd, arm, size, profile):
            raise ValueError(f"sample {index} violates the scheduled order")
        counters = (row["connections"], row["responses"], row["response_bytes"])
        if row["payload_bytes"] != 262144 or counters != EXPECTED[size, profile]:
            raise ValueError(f"sample {index} changes the workload or transfer counts")
        ns = row["native_fetch_publish_ns"]
        if type(ns) is not int or ns <= 0:
            raise ValueError(f"sample {index} has invalid timing")
        durations[size, profile][arm].append(ns)
    for (size, profile), record in zip(EXPECTED, report["summary"]):
        observed = durations[size, profile]
        medians = {arm: median(times) for arm, times in observed.items()}
        differences = {
            arm: [a - b for a, b in zip(observed[arm], observed["coalesced"])]
            for arm in ARMS[:2]
        }
        wins = {arm: sum(d > 0 for d in vals) for arm, vals in differences.items()}
        counts = (record["connections"], record["responses"], record["response_bytes"])
        if ((record["chunk_bytes"], record["profile"]) != (size, profile)
                or record["payload_bytes"] != 262144 or counts != EXPECTED[size, profile]
                or record["median_ns"] != medians or record["coalesced_lower_count"] != wins):
            raise ValueError("summary differs from the observations")
        values = [f"{medians[a] / 1e6:.3f}" for a in ARMS]
        deltas = [f"{median(differences[a]) / 1e6:+.3f}" for a in ARMS[:2]]
        print(size // 1024, "TCQ" + str(profile), *values, *wins.values(), *deltas)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", nargs="?", type=Path, default=Path(__file__).with_name("three.json"))
    print("KiB profile original_ms nodelay_ms coalesced_ms wins_original wins_nodelay "
          "paired_original_minus_coalesced_ms paired_nodelay_minus_coalesced_ms")
    verify(json.loads(parser.parse_args().report.read_text(encoding="utf-8")))
