"""Recompute application-level waiting time from a pinned 2-process run."""
import csv
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "two_process_pipeline"
OBS = PRIOR / "observations"
sys.path.insert(0, str(PRIOR))
import run as pipeline


def measure(blocks, window):
    require = pipeline.require
    require(len(blocks) == 16 and window in (1, 4), "schedule")
    p = [int(r["posted_ns"]) for r in blocks]
    a = [int(r["observed_ns"]) for r in blocks]
    size = [int(r["packet_bytes"]) + 4 for r in blocks]
    require(0 < p[0] and all(x < y for x, y in zip(p, p[1:])), "posts")
    require(all(x < y for x, y in zip(a, a[1:])), "replies")
    require(all(x <= y for x, y in zip(p, a)), "time order")
    require(all(0 < b <= 131076 for b in size), "frame size")
    require(all(p[i] > a[i-window] for i in range(window, len(p))), "excess credit")
    # Occupancy intervals are half-open [post, observation).
    events = sorted([(t, 1, b) for t, b in zip(p, size)] +
                    [(t, -1, -b) for t, b in zip(a, size)])
    intervals = [int(y) - int(x) for x, y in zip(p, a)]
    outstanding = byte_count = high = area = byte_area = last = 0
    for stamp in sorted(set(x for x, _, _ in events)):
        area += outstanding * (stamp - last)
        byte_area += byte_count * (stamp - last)
        for t, n, b in events:
            if t == stamp:
                outstanding += n
                byte_count += b
        require(0 <= outstanding <= window and byte_count >= 0, "queue")
        high = max(high, byte_count)
        last = stamp
    require(outstanding == byte_count == 0, "undrained")
    require(area == sum(intervals), "area")
    require(byte_area == sum(t * b for t, b in zip(intervals, size)), "byte area")
    # Six further blocks are needed. Query replies h=7..16 cover h=1..10.
    lag = [a[i+6] - p[i] for i in range(10)]
    return dict(first_confirmation_ns=a[6], median_ack_ns=median(intervals),
                maximum_ack_ns=max(intervals), median_confirmation_ns=median(lag),
                maximum_confirmation_ns=max(lag), outstanding_mean=area / a[-1],
                peak_pending_framed_bytes=high, total_wall_ns=a[-1])


def analyze():
    # Verify hashes and all of the prior experiment's original checks first.
    subprocess.run([sys.executable, "-B", str(PRIOR / "run.py"), "--verify", "--out", str(OBS)],
                   check=True, stdout=subprocess.PIPE)
    summary = (OBS / "summary.json").read_bytes()
    pipeline.require(len(json.loads(summary)["files"]) == 8, "expected eight rounds")
    ref = pipeline.reference()
    series = {}
    for i in range(8):
        with (OBS / f"run-{i+1}.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        pipeline.verify(rows, i, ref)
        for k, key in enumerate(pipeline.schedule(i)):
            series.setdefault(key, []).append(measure(rows[k*16:k*16+16], key[1]))
    cases = {}
    for size in (64, 256):
        one, four = series[size, 1], series[size, 4]
        result = {}
        for key in one[0]:
            a = [r[key] for r in one]
            b = [r[key] for r in four]
            result[key] = dict(one=median(a), four=median(b),
                               four_lower=sum(x < y for x, y in zip(b, a)),
                               tied=sum(x == y for x, y in zip(b, a)))
        cases[str(size)] = dict(metrics=result, one=one, four=four)
    return dict(summary_sha256=hashlib.sha256(summary).hexdigest(),
                blocks=512, confirmed_batches=320, runs_per_arm=8, cases=cases,
                network_round_trip_ns=None, wan_tps=None, production_activation=False)


if __name__ == "__main__":
    print(json.dumps(analyze(), indent=2, sort_keys=True))
