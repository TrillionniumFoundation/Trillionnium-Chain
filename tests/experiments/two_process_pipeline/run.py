"""Local two-process transfer replay, keeping the unmodified Rust ledger libraries."""
import argparse
import csv
import importlib.util
import json
from pathlib import Path
import statistics as stats
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "two_node_replay"
spec = importlib.util.spec_from_file_location("local_replay", PRIOR / "run.py")
common = importlib.util.module_from_spec(spec)
spec.loader.exec_module(common)
# Use the same build recipe and source name, with this observer in place of the old one.
common.HERE = HERE
require, digest = common.require, common.digest
FIELDS = "batch,window,height,packet_bytes,posted_ns,observed_ns,confirmed,tip".split(",")
REFERENCE = PRIOR / "observations/run-1.csv"
INPUTS = (HERE / "run.py", HERE / "replay.rs", PRIOR / "run.py", REFERENCE)


def schedule(index):
    order = [(64, 1), (64, 4), (256, 1), (256, 4)]
    return (order, order[::-1], order[2:] + order[:2], order[1::-1] + order[:1:-1])[index % 4]


def verify(rows, index, ref):
    require(len(rows) == 64, "need 64 blocks")
    rates = {}
    for k, (size, window) in enumerate(schedule(index)):
        posted = observed = 0
        stamps = []
        for h, r in enumerate(rows[k * 16:k * 16 + 16], 1):
            require(set(r) == set(FIELDS), "fields")
            require([int(r[f]) for f in FIELDS[:3]] == [size, window, h], "order")
            require((r["tip"], r["packet_bytes"]) == ref[size, h], "reference")
            require(int(r["confirmed"]) == max(0, h - 6) * size, "depth")
            p, a = int(r["posted_ns"]), int(r["observed_ns"])
            require(posted < p <= a and observed < a, "timestamps")
            if h > window:
                require(p > stamps[h-window-1], "credit exceeded")
            stamps.append(a)
            posted, observed = p, a
        rates[size, window] = 10 * size * 1e9 / observed
    return rates


def reference():
    with REFERENCE.open() as f:
        return {(int(r["batch"]), int(r["height"])): (r["tip"], r["packet_bytes"])
                for r in csv.DictReader(f)}


def summarize(data):
    result = {}
    for s in (64, 256):
        series = [[d[s, w] for d in data] for w in (1, 4)]
        ratios = [b / a for a, b in zip(*series)]
        result[s] = dict(median_local_confirmed_per_wall_second=list(map(stats.median, series)),
                         rate_by_window=series, paired_rate_ratios=ratios,
                         median_paired_ratio=stats.median(ratios), faster=sum(x > 1 for x in ratios),
                         pairs=len(ratios), logical_confirmed_per_second=s / 16)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--runs", type=int, default=8)
    p.add_argument("--verify", action="store_true", help="read retained data without Cargo")
    a = p.parse_args()
    ref = reference()
    source_hash = {str(x.relative_to(HERE.parent)): digest(x) for x in INPUTS}
    dest = a.out / "summary.json"
    if a.verify:
        record = json.loads(dest.read_text())
        require(record["sources"] == source_hash and record["lock"] == digest(common.LOCK), "source")
        require(record["production_activation"] is False, "scope")
        require(sorted(a.out.glob("run-*.csv")) ==
                sorted(a.out / file for file in record["files"]), "inventory")
        results = []
        for i in range(len(record["files"])):
            file = a.out / f"run-{i + 1}.csv"
            require(digest(file) == record["files"][file.name], "csv digest")
            with file.open() as fp:
                results.append(verify(list(csv.DictReader(fp)), i, ref))
        require(json.loads(json.dumps(summarize(results))) == record["results"], "summary")
        print("verified", 64 * len(results), "blocks")
        return
    require(a.runs > 0, "runs")
    a.out.mkdir(parents=True, exist_ok=False)
    lock = digest(common.LOCK)
    data, files = [], {}
    with tempfile.TemporaryDirectory() as tmp:
        program, tool = common.build(Path(tmp), a.offline)
        binary = digest(program)
        for i in range(a.runs):
            outfile = a.out / f"run-{i + 1}.csv"
            with outfile.open("x") as f:
                f.write(",".join(FIELDS) + "\n")
                f.flush()  # Child processes append directly through the file descriptor.
                for size, w in schedule(i):
                    done = subprocess.run([str(program), str(size), str(w)], stdout=f, text=True,
                                          stderr=subprocess.PIPE, timeout=180)
                    require(done.returncode == 0, done.stderr)
                    require(done.stderr.strip() == "verified height=16 both_reopened=true", "reopen")
            with outfile.open() as f:
                data.append(verify(list(csv.DictReader(f)), i, ref))
            files[outfile.name] = digest(outfile)
            print("pair", i + 1, data[-1], flush=True)
        require(digest(program) == binary and digest(common.LOCK) == lock, "binary or lock")
        require(source_hash == {str(x.relative_to(HERE.parent)): digest(x) for x in INPUTS}, "inputs")
    result = dict(files=files, sources=source_hash, lock=lock, tool=tool, binary=binary,
                  scope="two processes, same host, synthetic devnet transfers, test-profile libraries",
                  production_activation=False, results=summarize(data))
    dest.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
