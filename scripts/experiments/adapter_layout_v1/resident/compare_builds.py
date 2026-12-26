"""Compare two complete captures, using each V1 profile as a same-row control."""
from hashlib import sha256
import json
from statistics import median

from socket_results import HERE, read, stable
from summarize import PROFILES, require, unique

FRESH = "48fe72a049217351fa223ea3867603b56ecd9ea3ea072e5e3716489c29df1a42"


def load(capture):
    result = read(capture)
    table = {}
    for line in capture.read_text().splitlines():
        record = json.loads(line, object_pairs_hook=unique)
        row = record["observation"]
        key = (row["index"], row["profile"], record["arm"])
        require(key not in table, "repeated trial")
        table[key] = row
    require(len(table) == 256, "incomplete capture")
    return result, table


def fraction(rows, i, profile, phase):
    return rows[i, profile, "original"][phase]["us"] / rows[i, profile, "nodelay"][phase]["us"]


def paired_adjusted(table):
    result = {}
    for profile in (2, 3):
        scores = {}
        for phase in ("cold", "update"):
            values = [fraction(table, i, profile, phase) / fraction(table, i, profile-2, phase)
                      for i in range(32)]
            scores[phase] = dict(minimum=min(values), median=median(values),
                                 above_one=sum(v > 1 for v in values))
        result[PROFILES[profile]] = scores
    return result


def compare(first, second):
    require(first.keys() == second.keys() and len(first) == 256, "cell population")
    require(all(stable(first[k]) == stable(second[k]) for k in first), "different observations")
    return [paired_adjusted(t) for t in (first, second)]


def report():
    fresh = HERE / "fresh13.jsonl"
    require(sha256(fresh.read_bytes()).hexdigest() == FRESH, "rebuild capture changed")
    first, a = load(HERE / "paired.jsonl")
    second, b = load(fresh)
    return dict(controls=compare(a, b), runs=[first, second], distinct_candidates=32,
                different_hosts=False, deterministic_non_time_fields=True)


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, allow_nan=False))
