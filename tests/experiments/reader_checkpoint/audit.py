"""Reconcile the reader observer with the original retained full-review evidence."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/"paired_reader_recovery"
sys.path.insert(0, str(BASE))
import launch
import verify as prior

check = launch.check
STOPS = {1: "rows", 2: "pending", 3: "sink", 7: "rows", 8: "pending", 9: "sink",
         10: "journal", 11: "L", 12: "R", 13: "both", 14: "sink", 15: "journal", 16: "sink"}
MAIN = dict.fromkeys(range(7,17), "sink")
RAW = ("index.json", "paired.jsonl", "boundaries.json")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inputs():
    check(digest(BASE/"launch.py") ==
          "179d96c9c76a001d8076ad7cda00e7ff6cd5612203c598679d70aacc6003412b", "source runner")
    check(digest(BASE/"verify.py") ==
          "63f92f367088457ccc40eb1ec3c21e8f56bc84ae11f285237c48b0e9f5622a41", "original oracle")
    source, native, settings, archive = launch.inputs()
    check(digest(HERE/"receipt.json") ==
          "2e419a2f10efefd98aa464fc60bcb529e3296993addafbecd29b856f65f1711b", "record")
    meta = json.loads((HERE/"receipt.json").read_bytes())
    base_meta = json.loads((BASE/"receipt.json").read_bytes())
    for k in ("owner_sha256", "archive_sha256", "transfers_sha256", "flags", "rustc",
              "node_profile", "linked_sha256", "binary_sha256", "exit", "stderr_bytes"):
        check(meta[k] == base_meta[k], "controlled native program " + k)
    check(all(digest(HERE.parent/k) == v for k,v in meta["scripts_sha256"].items()), "scripts")
    raw = b"".join((HERE/k).read_bytes() for k in RAW)
    check(sha256(raw).hexdigest() == meta["stdout_sha256"], "native stdout")
    return raw, source, native, settings, archive


def evaluate(trial, planned, pair, enabled, prefixes):
    # A rollback of an uncommitted application transaction has the same external
    # boundary as the original journal-only stop. Keep the actual labels in evidence.
    stops = {h: "journal" if kind in ("rows","pending") else kind for h,kind in planned.items()}
    labels = [f"{k}{h}" for h,k in planned.items()]+["finish","inspect"]
    sessions = trial["episodes"]
    check([s["stop"] for s in sessions] == labels, "exact stops")
    mapped = [dict(s, stop=target[0]) for s,target in zip(sessions, prior.oracle(stops))]
    result = prior.compare({"episodes":mapped}, stops, prefixes)
    setup = trial["setup_ns"]
    check(type(setup) is int and (setup > 0 if enabled else setup == 0), "setup")
    result.update(setup=setup, total=result["wall"]+setup)
    if not enabled:
        check(all("checkpoint" not in s for s in sessions), "unmodified control")
        return result
    stats = dict(fast=0, full=0, b_journal=0, b_sink=0, fast_first=0, full_first=0)
    c = 0
    for i, s in enumerate(sessions):
        _, _, g, ack, count = s["start"]
        cp, out, sink, fast_ns, full_ns, first, c_end = s["checkpoint"]
        check(cp == c and ack <= c <= g and count == prior.total(c), "committed application")
        check(s["start_body_sha256"] == prefixes[count], "receipt prefix")
        check(first == int((pair in (1,4)) ^ bool(i%2)), "alternating review order")
        expected_out = 256*sum(h>6 for h in {cp,g})
        check(out == expected_out and sink == 256*(cp>6), "bounded reads")
        check(min(fast_ns,full_ns) > 0 and fast_ns+full_ns <= s["ns"]["review"], "nested timing")
        _, _, end_g, end_a, end_count = s["end"]
        c = end_g if s["stop"].startswith("sink") else end_a
        check(c_end == c and end_count == prior.total(c), "end checkpoint")
        if s["stop"] != "inspect":
            stats["fast"] += fast_ns
            stats["full"] += full_ns
            stats["b_journal"] += out
            stats["b_sink"] += sink
            stats["fast_first" if first else "full_first"] += fast_ns if first else full_ns
    check(c == 16, "all checkpoints")
    result.update(stats)
    return result


def validate(raw, source):
    prior_data = prior.validate(source)
    prefixes = prior_data["prefixes"]
    index, *lines = map(json.loads, raw.splitlines())
    check(index["index"] == json.loads(source.splitlines()[0])["index"], "fixed history")
    check(len(lines) == 5, "campaign size")
    data = []
    for pair, row in enumerate(lines[:4], 1):
        check(row["pair"] == pair, "pair index")
        a, b = row["trials"][::1 if pair%2 else -1]
        control = evaluate(a, MAIN, pair, False, prefixes)
        dual = evaluate(b, MAIN, pair, True, prefixes)
        for key in ("native_observations","journal_rereads","sink_rereads","retry_matches"):
            check(dual[key] == control[key], "same full work " + key)
        data.append((control, dual))
    return data, evaluate(lines[-1], STOPS, 0, True, prefixes)


def summary(observed):
    pairs, extra = observed
    def ms(x):
        return round(x/1e6, 3)
    return dict(
        control_ms=[ms(a["total"]) for a,b in pairs],
        dual_ms=[ms(b["total"]) for a,b in pairs],
        dual_over_control=round(median(b["total"]/a["total"] for a,b in pairs),4),
        paired_difference_ms=ms(median(b["total"]-a["total"] for a,b in pairs)),
        paired_review_ratio=round(median(b["full"]/b["fast"] for _,b in pairs),4),
        first_only_ratio=round(sum(b["full_first"] for _,b in pairs)
                               /sum(b["fast_first"] for _,b in pairs),4),
        dual_median_ms={k:ms(median(b[k] for a,b in pairs)) for k in
                        ("full","fast","setup","sink","audit")},
        control_sink_median_ms=ms(median(a["sink"] for a,_ in pairs)),
        main_reads={k:pairs[0][1][k] for k in ("journal_rereads","sink_rereads","b_journal","b_sink")},
        boundary_reads={k:extra[k] for k in ("journal_rereads","sink_rereads","b_journal","b_sink")},
        dual_extra_vs_control_ms=[ms(b["total"]-a["total"]) for a,b in pairs],
        dual_review_only_gap_ms=[ms(b["full"]-b["fast"]) for a,b in pairs])


if __name__ == "__main__":
    print(json.dumps(summary(validate(*inputs()[:2])), indent=2))
