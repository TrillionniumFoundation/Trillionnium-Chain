"""Check retained M06 standard output and compare paired builds on one shared host."""
from base64 import b64decode
from gzip import decompress
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "formal" / "throughput-v1"))
import whole_block_cost_metrics as metrics

ORIGINAL = "caabe97b8d4c63edfdec84bb4ce515f43dcc642123f606d58ccc0ad3bacde688"
READER = "bfb080d22d3d6765f210730e6f0bb46e5c0d198864c6710796777bd319283a52"
PILOT_DRIVER = "9961257640f37b96e1978803d769a1750117df46d6b209a3994c270bb2c7c7a0"
AB = ["main", "v10b"]
BA = AB[::-1]
ORDERS = [AB, BA, BA, AB] * 2


def require(ok, name):
    if not ok:
        raise ValueError(name)


def check_builds(obj):
    require(obj["orders"] == ORDERS, "block order")
    require(obj["profile"] == dict(opt_level="3", debuginfo=0, debug_assertions=False,
                                   overflow_checks=False, test=True), "profile")
    require(set(obj["stdout"]) == set(obj["binaries"]) == set(AB), "build roster")
    binaries = obj["binaries"]
    require(len(set(binaries.values())) == 2 and
            all(len(bytes.fromhex(x)) == 32 for x in binaries.values()), "binary identities")
    digests = sum((obj["stdout"][k] for k in AB), [])
    require(len(set(digests)) == 16 and all(len(obj["stdout"][s]) == 8 for s in AB),
            "all runs required")


def observation(name, digest, folder="records"):
    encoded = (HERE / folder / (name + ".b64")).read_bytes()
    require(encoded.endswith(b"\n") and len(encoded) <= 8000, "archive")
    raw = decompress(b64decode(encoded[:-1], validate=True))
    require(sha256(raw).hexdigest() == digest, "stdout pin")
    parsed = metrics.parse_stdout(raw)
    return metrics.summarize(parsed, original_stdout_sha256=digest)


def ratios(x):
    require(len(x) == 8 and all(value > 0 for value in x), "eight positive ratios")
    earlier = [v for order, v in zip(ORDERS, x) if order == BA]
    later = [v for order, v in zip(ORDERS, x) if order == AB]
    loo = [median(x[:i] + x[i + 1:]) for i in range(8)]
    return dict(median=round(median(x), 5), earlier=round(median(earlier), 5),
                later=round(median(later), 5), lower=sum(t < 1 for t in x),
                leave_one_out=[round(min(loo), 5), round(max(loo), 5)],
                matched=[round(t, 5) for t in x])


def aligned(histories):
    require(len(histories) == 21, "5 pilot and 16 paired files")
    require(len({h["original_stdout_sha256"] for h in histories}) == 21, "unique records")
    for i, n in enumerate(metrics.SENDERS):
        rows = [a["cohorts"][i] for a in histories]
        require(all(r["senders"] == n for r in rows) and
                len({r["canonical_root"] for r in rows}) == 1, "same cohort and root")
    require(all(a["observed_records"] == 84 and a["recorded_warmup_records"] == 12
                and a["native_process_success"] is None and a["qualified_confirmed_tps"] is None
                for a in histories), "component scope only")


def report(repeat=False):
    sources = [(Path(metrics.__file__), READER),
               (ROOT / "formal/throughput-v1/run_component_observations.py", ORIGINAL),
               (HERE.parent / "m06_paired/paired_m06.py", PILOT_DRIVER)]
    for src, pin in sources:
        require(sha256(src.read_bytes()).hexdigest() == pin, "original driver and readers")
    manifest = json.loads((HERE / "builds.json").read_bytes())
    check_builds(manifest)
    if repeat:
        extra = json.loads((HERE / "repeat.json").read_bytes())
        require(extra["binaries"] == manifest["binaries"], "same binaries")
        require(extra["orders"] == ORDERS, "same orders")
        require(not (set(sum(extra["stdout"].values(), [])) &
                     set(sum(manifest["stdout"].values(), []))), "new observations")
        manifest["stdout"] = extra["stdout"]
        check_builds(manifest)
    pilot = json.loads((HERE / "pilot.json").read_bytes())
    require(pilot["binary_sha256"] == manifest["binaries"]["v10b"], "pilot binary")
    hist = {rev: [observation(f"{rev}-{i}", d,
                              "repeat" if repeat and rev != "pilot" else "records") for i, d in enumerate(digests)]
            for rev, digests in {**manifest["stdout"], "pilot": pilot["original_stdout_sha256"]}.items()}
    aligned(sum(hist.values(), []))
    require(len(hist["pilot"]) == 5 and pilot["observed_records"] == 420
            and pilot["recorded_warmups"] == 60 and pilot["qualification"] == "HOLD_NO_GO"
            and not pilot["production_activation"], "separate pilot")
    output = {}
    for i, count in enumerate(metrics.SENDERS):
        cohorts = {k: [q["cohorts"][i] for q in seq] for k, seq in hist.items()}
        lines = {}
        for tag, sequence in cohorts.items():
            pairs = [p for entry in sequence for p in entry["pairs"]]
            each = [p["candidate_over_reference_wall_ratio"] for p in pairs]
            stats = dict(pairs=len(pairs), candidate_faster=sum(x < 1 for x in each),
                         paired_ratio_median=median(each), senders=count,
                         per_process_paired_ratio_medians=[r["paired_wall_ratio_median"] for r in sequence],
                         candidate_median_ns=median(p["candidate_wall_ns"] for p in pairs),
                         reference_median_ns=median(p["reference_wall_ns"] for p in pairs))
            if tag == "pilot":
                require(stats == pilot["cohorts"][i], "pilot recheck")
            else:
                lines[tag] = stats
        comparison = {}
        for field in ["candidate_wall_median_ns", "reference_wall_median_ns", "paired_wall_ratio_median"]:
            comparison[field] = ratios([b[field] / a[field] for a, b in
                                        zip(cohorts["main"], cohorts["v10b"])])
        output[count] = dict(by_revision=lines, v10b_over_main=comparison)
    return dict(cohorts=output, matched_processes=16, paired_records=1344, paired_warmups=192,
                pilot_records=420, trials_independent=False, confirmed_tps=None,
                production_activation=False, host_exit_verified_offline=False)


if __name__ == "__main__":
    print(json.dumps({"first": report(), "repeat": report(True)}, sort_keys=True, indent=2))
