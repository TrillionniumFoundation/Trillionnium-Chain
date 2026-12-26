"""Reconstruct mixed and uniform schedules against the prior independent Python model."""
from collections import Counter
from functools import lru_cache
import csv
import json
from pathlib import Path
from statistics import median
import sys

from run import HERE, ROOT, FIXTURE, LIBS, ORDER, OWNERS, inputs, digest, dump, require, sha
from volume import VOLUME_ORDER, caller

sys.path.insert(0, str(ROOT / "tests/experiments/confirmation_schedule"))
import schedule as model  # noqa: E402

MIXED = ("early", "w0", "w1", "w2", "w3", "back2")
VOLUME = ("w0", "w3")


def is_id(value):
    return len(value) == 64 and bytes.fromhex(value).hex() == value


def csv_rows(raw):
    return list(csv.reader(raw.decode("ascii").splitlines()))


@lru_cache(None)
def expected(volume):
    counts = [volume] * 64 if volume else [1, 2, 4, 8] * 16
    labels = VOLUME if volume else MIXED
    included = [i for i, n in enumerate(counts, 1) for _ in range(n)]
    plans = {}
    seen = {}
    for name in labels:
        if name == "early":
            plan = [model.Batch(t + 5, (t + 6,) * n) for t, n in enumerate(counts, 1)]
        elif name == "back2":
            plan = model.offline(counts, 2)
        else:
            plan = model.online(counts, int(name[-1]))
        batches = {}
        heights = []
        start = 0
        for batch in plan:
            end = start + len(batch.eligible)
            require(0 < end - start <= 256 and batch.height not in batches, "batch shape")
            require(tuple(t + 6 for t in included[start:end]) == batch.eligible, "batch order")
            batches[batch.height] = (start, end, len(set(batch.eligible)))
            heights.extend([batch.height] * (end - start))
            start = end
        require(start == len(included), "predicted coverage")
        plans[name] = batches
        seen[name] = heights
    return counts, included, plans, seen


def check_items(raw):
    rows = csv_rows(raw)
    _, included, plans, seen = expected(0)
    require(len(rows) == len(included) == 240, "item count")
    unique = set()
    for i, row in enumerate(rows):
        require(len(row) == 10 and row[:3] == ["i", str(i), str(included[i])], "item order")
        require(is_id(row[3]) and row[3] not in unique, "transaction identity")
        unique.add(row[3])
        require(list(map(int, row[4:])) == [seen[name][i] for name in plans], "item heights")


def p95(values):
    return sorted(values)[(95 * len(values) - 1) // 100]


def validate(raw, owner, rotation, volume=0):
    rows = csv_rows(raw)
    pos = 0
    prior = 0
    counted_cpu = 0

    def take(tag, width):
        nonlocal pos
        require(pos < len(rows) and len(rows[pos]) == width and rows[pos][0] == tag, tag)
        pos += 1
        return rows[pos - 1][1:]

    def account(cpu, wall, end):
        nonlocal prior, counted_cpu
        require(cpu > 0 and wall > 0 and prior <= end - wall, "interval accounting")
        counted_cpu += cpu
        prior = end

    require(take("p", 3) == [owner, str(rotation)], "process identity")
    counts, included, plans, seen = expected(volume)
    labels = tuple(plans)
    costs = {name: Counter() for name in labels}
    lag = {name: [] for name in labels}
    phases = Counter()
    tips = []
    activated = {}
    for h in range(1, 73):
        block = take("b", 10)
        count = counts[h - 1] if h <= 64 else 0
        require(block[:2] == [str(h), str(count)], "height or arrivals")
        tip = block[2]
        require(is_id(tip) and tip not in tips, "tip identity")
        tips.append(tip)
        size, make, make_wall, admit, admit_wall, end = map(int, block[3:])
        require(size == 49508 + 201 * count and min(make, make_wall, admit, admit_wall) > 0,
                "packet or block measurements")
        account(make + admit, make_wall + admit_wall, end)
        activated[h] = end
        phases.update(make_cpu_ns=make, make_wall_ns=make_wall, admit_activate_cpu_ns=admit,
                      admit_activate_wall_ns=admit_wall, packet_bytes=size)
        for offset in range(len(labels)):
            name = labels[(rotation + offset + h - 1) % len(labels)]
            if h not in plans[name]:
                continue
            first, stop, bodies = plans[name][h]
            confirmed = 0 if name == "early" else stop - first
            q = take("q", 11)
            require(q[0] == name and list(map(int, q[1:7])) ==
                    [h, first, stop, h, bodies, confirmed], "query or order")
            cpu, wall, end = map(int, q[7:])
            account(cpu, wall, end)
            costs[name].update(calls=1, items=stop - first, links=h, body_checks=bodies,
                               confirmed=confirmed, cpu_ns=cpu, wall_ns=wall)
            lag[name].extend(end - activated[t] for t in included[first:stop])
        if h % 16 == 0 or h == 72:
            height, cpu, wall, end = map(int, take("r", 5))
            require(height == h, "reopen")
            account(cpu, wall, end)
            phases.update(reopen_cpu_ns=cpu, reopen_wall_ns=wall, reopens=1)
    total_cpu, total_wall = map(int, take("e", 3))
    require(total_cpu >= counted_cpu and total_wall >= prior, "process totals")
    phases.update(loop_cpu_ns=total_cpu, loop_wall_ns=total_wall,
                  other_cpu_ns=total_cpu - counted_cpu)
    id_digest = None
    if volume:
        n, count, id_digest = take("v", 4)
        require(int(n) == volume and int(count) == len(included) and is_id(id_digest),
                "volume identities")
    require(pos == len(rows), "trailing rows")
    labels_out = {}
    for name, measures in costs.items():
        delays = [10 * (a - t) for a, t in zip(seen[name], included, strict=True)]
        require(len(lag[name]) == len(included) and min(lag[name]) > 0, "latency coverage")
        fixed = {k: measures[k] for k in ("links", "calls", "items", "confirmed", "body_checks")}
        fixed.update(mean_logical_s=round(sum(delays) / len(delays), 3),
                     p95_logical_s=p95(delays), max_logical_s=max(delays))
        labels_out[name] = dict(fixed=fixed, cpu_ns=measures["cpu_ns"], wall_ns=measures["wall_ns"],
                                mean_activation_to_return_ns=sum(lag[name]) / len(lag[name]),
                                p95_activation_to_return_ns=p95(lag[name]))
    return dict(owner=owner, rotation=rotation, tips_sha256=digest("".join(tips).encode()),
                volume_tx_digest=id_digest, phases=dict(phases), schedules=labels_out)


def check_build(meta, volume):
    sources = inputs(ROOT, HERE)
    if volume:
        sources["volume.py"] = sha(HERE / "volume.py")
        require(meta["caller_sha256"] == digest(caller(HERE).encode()), "volume caller")
    require(meta["source_sha256"] == sources, "source digests")
    fixture = (ROOT / FIXTURE).read_text()
    transfers = fixture[fixture.index("fn transfers("):fixture.index("fn run(size:")]
    require(meta["transfer_source_sha256"] == digest(transfers.encode()), "public fixture")
    profile = meta["node_profile"]
    require(profile["opt_level"] == "3" and profile["debug_assertions"] is True and
            profile["overflow_checks"] is True and profile["test"] is False, "build profile")
    require(is_id(meta["binary_sha256"]) and set(meta["linked_sha256"]) == set(LIBS) and
            all(is_id(v) for v in meta["linked_sha256"].values()), "artifact identifiers")
    require(meta["cargo"] == ["cargo", "build", "--manifest-path", "trillionnium/Cargo.toml",
            "--locked", "--offline", "--profile", "test", "-p", "trnm-pon-node", "--lib",
            "--message-format=json-render-diagnostics"], "build command")


def read_receipts(directory, volume=False):
    meta = json.loads((directory / "receipts.json").read_text())
    check_build(meta, volume)
    suffix = b"" if volume else (directory / "items.csv").read_bytes()
    if not volume:
        check_items(suffix)
    order = VOLUME_ORDER if volume else ORDER
    require(len(meta["runs"]) == len(order), "run count")
    rows = []
    for trial, (order_item, receipt) in enumerate(zip(order, meta["runs"], strict=True), 1):
        parameter, rotation = order_item
        amount = parameter if volume else 0
        owner = "legacy" if volume else parameter
        require((receipt["owner"], receipt["rotation"], receipt["trial"], receipt["exit"],
                 receipt["stderr_bytes"], receipt.get("volume", 0)) ==
                (owner, rotation, trial, 0, 0, amount), "receipt")
        raw = (directory / f"run-{trial:02}.csv").read_bytes()
        require(digest(raw + suffix) == receipt["stdout_sha256"], "stdout digest")
        run = validate(raw, owner, rotation, amount)
        require(receipt["process_wall_ns"] >= run["phases"]["loop_wall_ns"], "outer time")
        run["volume"] = amount
        rows.append(run)
    return meta, rows


def interval(values, scale=1):
    return [round(f(values) / scale, 6) for f in (min, median, max)]


def cohort(rows):
    require(len({r["tips_sha256"] for r in rows}) == 1, "branch identity")
    require(len({r["volume_tx_digest"] for r in rows}) == 1, "volume transaction identity")
    phases = {k[:-3] + "_ms": interval([r["phases"][k] for r in rows], 1e6)
              for k in rows[0]["phases"] if k.endswith("_ns")}
    result = {}
    for name in rows[0]["schedules"]:
        group = [r["schedules"][name] for r in rows]
        require(all(x["fixed"] == group[0]["fixed"] for x in group), "cost mismatch")
        result[name] = dict(group[0]["fixed"])
        result[name].update({k[:-3] + "_ms": interval([r[k] for r in group], 1e6)
                             for k in group[0] if k.endswith("_ns")})
    pairs = {}
    for left, right in [("w3", "w0"), ("back2", "w2")]:
        if left not in result:
            continue
        ratios = [r["schedules"][left]["cpu_ns"] / r["schedules"][right]["cpu_ns"]
                  for r in rows]
        pairs[left + "_over_" + right] = dict(cpu_ratio=interval(ratios),
                                             lower_cpu=sum(x < 1 for x in ratios))
    return dict(runs=len(rows), tips_sha256=rows[0]["tips_sha256"],
                volume_tx_digest=rows[0]["volume_tx_digest"], phases=phases, schedules=result,
                packet_bytes=rows[0]["phases"]["packet_bytes"], paired=pairs)


def summarize(path):
    model.check_inputs(ROOT)
    base, mixed = read_receipts(path / "mixed")
    other, uniform = read_receipts(path / "uniform", True)
    for field in ("linked_sha256", "node_profile", "rustc", "flags", "transfer_source_sha256"):
        require(base[field] == other[field], "different build inputs")
    require(len({r["tips_sha256"] for r in mixed}) == 1, "mixed branch")
    return {
        "scope": "local development fixture, one owner per run, shared query timing",
        "statistics": "minimum, median, maximum over process totals or per-process summaries",
        "production_activation": False, "execution_authority": False, "finality": False,
        "node_library_sha256": base["linked_sha256"]["trnm_pon_node"],
        "mixed": {k: cohort([r for r in mixed if r["owner"] == k]) for k in OWNERS},
        "uniform_legacy": {str(n): cohort([r for r in uniform if r["volume"] == n])
                           for n in (96, 256)},
    }


if __name__ == "__main__":
    if len(sys.argv) == 1:
        output = dump(summarize(HERE / "observations"))
        require(output == (HERE / "summary.json").read_text(), "stale summary")
        print("PASS. Twelve mixed and four uniform process receipts match the fixed-branch model.")
    elif len(sys.argv) == 2:
        print(dump(summarize(Path(sys.argv[1]))), end="")
    else:
        raise SystemExit("verify.py [NEW_RESULTS_DIRECTORY]")
