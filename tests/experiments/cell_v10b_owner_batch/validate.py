"""Read-only V3 experiment verifier, with an optional in-memory patch replay."""
import argparse
import base64
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from statistics import median
import sys
import zlib

from build import BASE, PREV, ROOT, FLAGS, OPTS, LIB, TARGETS, inputs
from native import TESTS
from study import helpers, require, sha, source
from oracle import SIZE, cache, fixture
from audit import NATIVE, MIB, NS
sys.path.insert(0, str(PREV))
from check import FULL, network, check_wire, check_receipt, verify as verify_shared

TOTAL = [4, 4, 2*FULL, 14]
PREFIX = [1, 1, 68, 2]
BUDGET = "cell: BEP52 content remaining member-work budget"
EXHAUST = [BUDGET, "cell: BEP52 content remaining full readback budget"]
NO_BYTES = "cell: BEP52 storage pinned chunks unavailable"
ARMS = ["original-v3", "experimental-v3", "experimental-tail", "experimental-all"]


def patch_in_memory(candidate, patch, meta):
    parts = patch.split("--- a/")[1:]
    for name, part in zip(TARGETS, parts, strict=True):
        lines = part.splitlines(keepends=True)
        require(lines[:2] == [name+"\n", "+++ b/"+name+"\n"], "hunk files")
        before = (candidate/name).read_text().splitlines(keepends=True)
        out, pos, i = [], 0, 2
        while i < len(lines):
            hit = re.fullmatch(r"@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n", lines[i])
            require(hit, "hunk header")
            old, n, new, m = map(int, hit.groups())
            require(pos <= old-1, "ordered hunks")
            out.extend(before[pos:old-1])
            require(len(out) == new-1, "target position")
            pos = old-1
            i += 1
            while i < len(lines) and not lines[i].startswith("@@"):
                line = lines[i]
                require(line[0] in " +-", "diff line")
                if not line.startswith("+"):
                    require(line[1:] == before[pos], "context or deletion")
                    pos += 1
                if not line.startswith("-"):
                    out.append(line[1:])
                i += 1
            require(pos == old-1+n and len(out) == new-1+m, "exact hunk lengths")
        out.extend(before[pos:])
        for tree, text in (("original", before), ("experimental", out)):
            require(sha("".join(text).encode()) == meta[tree]["sources"][name], "file receipt")


def observations(args):
    d = args.records
    m = json.loads((d/"metadata.json").read_bytes())
    patch = (ROOT/"entry.patch").read_bytes()
    require(m["source"] == NATIVE and m["flags"] == OPTS and m["driver_flags"] == FLAGS
            and m["rustc"].startswith("rustc 1.95.0 ") and m["smoke"] is False, "baseline")
    require(m["patch"] == sha(patch) and m["build"] == sha((ROOT/"build.py").read_bytes()),
            "build sources")
    require(m["experiment"] == {k: sha((ROOT/k).read_bytes()) for k in
            ["overlap.rs", "controls.rs", "run.py"]}, "trial sources")
    require(sha((PREV/"check.py").read_bytes()) ==
            "adfce76367bcd0d44231b5e455979077220e6a10b04eb24649d25c64d1f756e6"
            and sha((BASE/"oracle.py").read_bytes()) ==
            "d4deef90a7f160a88af3e4c056330b10c19b77988eedca9059da4dea18a29710",
            "independent fixture and wire checks")
    for file, data in inputs().items():
        require(m["support"][file] == sha(data), "fixture scripts")
    variants = m["variants"]
    require(set(variants) == {"original", "experimental"} and variants["original"]["cfg"] == []
            and variants["experimental"]["cfg"] == ["--cfg", "owner_batch"], "driver arms")
    report = json.loads((args.native or d/"native.json").read_bytes())
    require(report["sources"] == variants["experimental"]["sources"]
            and report["rustc"] == m["rustc"] and report["rust_files"] == 255
            and report["script"] == sha((ROOT/"native.py").read_bytes())
            and report["test_exit"] == report["lint_exit"] == 0
            and len(report["fixtures"]) == 8, "native check inputs")
    require(sorted(n.split("::")[-1] for n in report["selected"]) == sorted(TESTS) and
            all(f"test {test} ... ok" in report["log"] for test in report["selected"])
            and "10 passed; 0 failed" in report["log"][-1], "retained library tests")
    if args.native and args.work:
        require(sha((args.native.parent/"unit").read_bytes()) == report["unit_binary"],
                "retained test binary")
    if args.candidate:
        require(source(args.candidate) == NATIVE and
                m["support"] == {k: sha(b) for k, b in (helpers(args.candidate) | inputs()).items()},
                "M09 plus Cargo inputs and helper fragments")
        patch_in_memory(args.candidate, patch.decode(), variants)
    if args.work:
        for tree, data in variants.items():
            path = args.work/tree
            require(sha((path/f"lib{LIB}.rlib").read_bytes()) == data["library"]
                    and sha((d/tree).read_bytes()) == data["binary"], "actual binaries")
            for name in TARGETS:
                require(sha((path/name).read_bytes()) == data["sources"][name], "built sources")
    if args.deps:
        for name, digest in m["rlibs"].items():
            require(Path(name).name == name and sha((args.deps/name).read_bytes()) == digest,
                    "linked dependencies")
    names = {f"trial-{k}.txt" for k in range(5)}
    require(names == set(m["files"]) == {p.name for p in d.glob("trial-*.txt")}, "all rounds")
    ranks = Counter()
    for k in range(5):
        name = f"trial-{k}.txt"
        raw = (d/name).read_bytes()
        require(sha(raw) == m["files"][name], name)
        rows = json.loads(zlib.decompress(base64.b64decode(raw.strip(), validate=True)))
        require(len(rows) == (16 if k < 4 else 8), "planned denominators")
        seen = set()
        for i, row in enumerate(rows):
            require(row["exit"] == 0 and row["record"]["experimental"] == (row["tree"] == "experimental"),
                    "driver identity")
            key = (row["tree"], row["mode"], row["delay"])
            require(key not in seen, "duplicate observation")
            seen.add(key)
            if k < 4:
                layout, mode, state = row["mode"].split("-")
                require(row["tree"]+"-"+mode in ARMS and row["delay"] in (0, 20)
                        and layout in ("paired", "independent") and state == "live", "matched case")
                ranks[key, i % 4] += 1
            yield row
        if k == 4:
            expected = {(tag, f"norules-{how}-live", delay) for tag, how in
                        [("original", "v3"), ("experimental", "v3"), ("experimental", "one")]
                        for delay in (0, 20)}
            expected |= {(tag, "control", 0) for tag in variants}
            require(expected == seen, "control cases")
    require(len(ranks) == 64 and set(ranks.values()) == {1}, "balanced mode positions")


def warm(r, identity):
    require(r["pin"] == identity["v3"] and r["prefix"] == PREFIX and r["terminal"] == TOTAL and
            r["wire"] == [0]*6+[4] and r["readback"] == [1, 1, FULL, 7], "warm ledger")
    require(r["depleted"] == BUDGET and
            r["cancelled"] == ["cell: BEP52 operation cancelled", [0]*4, [0]*7], "owner controls")
    if r["experimental"]:
        require(r["denied"] == BUDGET and r["preserved"] == PREFIX, "atomic admission")
    for index, member in zip([1, 0, 2, 3], [r["first"]]+r["remaining"], strict=True):
        file = identity["members"][index]
        require(member == {"manifest": file[0], "digest": file[4],
                "pieces": [1 if index else 4, 0, 0, 0], "peak": [0, 0]}, "warm member")


def refusal(r, identity):
    require(r["removed"] and r["initial"] == [0]*3 and r["content"] == identity["v3"]
            and r["transport"] == identity["v2"], "original identities")
    have, sessions, metrics = network(r, identity, ["0", "1", "0", "1", "0", "1", ""], "live")
    require(have == [True]*6+[False] and metrics[-1] == FULL-59, "missing rules only")
    require(r["scans"] == [4, 3, 2*FULL, 14] and
            r["readback"] == [1, 0, FULL, 7] and r["exhaustion"] == EXHAUST, "retained charges")
    require(r["remaining"] == [[True, [0, 1, 2, 3]], [True, [0]], [True, [0]], [True, []]] and
            r["final"] == cache(FULL-59, 6, [f[5] for f in identity["members"]]), "retained CAS")
    require("compute" not in r and r["failure"] == "cell: no configured peer supplied the pinned bytes",
            "incomplete release")
    attempts = r["attempts"]
    require(attempts[-1]["error"] == NO_BYTES and attempts[-1]["scans"] == r["scans"] and
            attempts[-1]["wire"] == r["client"], "failed acquisition")
    check_wire([0, 1, 2], [True]*3, r["client"], sessions, [0]*7)
    if r["mode"] == "norules-v3-live":
        require(len(attempts) == 4 and attempts[-1]["receipt"] is None, "serial failure")
        for i, a in enumerate(attempts[:3]):
            check_receipt(i, a["receipt"], sessions, identity["members"])
    else:
        require(len(attempts) == 1 and "members" not in attempts[0], "failed batch returns no report")
    require(0 < r["fetch_ns"] <= r["transfer_ns"] < r["complete_ns"] < 60*NS, "refusal timing")
    return r["client"][:3], metrics[-1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=ROOT/"records")
    for key in ("candidate", "work", "deps", "native"):
        p.add_argument("--"+key, type=Path)
    args = p.parse_args()
    identity, reference = fixture()
    groups = defaultdict(list)
    partial, local = [], []
    for row in observations(args):
        r = row["record"]
        if row["mode"] == "control":
            warm(r, identity)
            local.append(row)
            continue
        if row["mode"].startswith("norules-"):
            partial.append(refusal(r, identity))
            continue
        # Shared network, canonical release, typed output and elapsed checks.
        result = verify_shared(row, identity, reference)
        require(result["ok"] and r["scans"] == TOTAL and r["exhaustion"] == EXHAUST, "V3 owner")
        layout, mode, _ = row["mode"].split("-")
        if mode in ("tail", "all"):
            expected = ([[1, 1, 2*SIZE, 8], TOTAL] if mode == "tail" else [TOTAL])
            require([c["scans"] for c in r["attempts"]] == expected, "V3 batch debits")
        groups[row["delay"], layout, row["tree"]+"-"+mode].append(result)
    print("delay layout arm n | median fetch complete CPU process ms | throughput MiB/s | "
          "paired median fetch complete ratios and wins vs original | observed active peers")
    for delay in (0, 20):
        for layout in ("paired", "independent"):
            for arm in ARMS:
                rows = groups[delay, layout, arm]
                require(len(rows) == 4, "balanced observations")
                print(delay, layout, arm, len(rows), end=" | ")
                for key in ("fetch", "complete", "cpu", "wall"):
                    print(f"{median(r[key] for r in rows)/1e6:.2f}", end=" ")
                print(f"| {4*FULL*NS/MIB/sum(r['complete'] for r in rows):.2f}", end=" | ")
                if arm != ARMS[0]:
                    for key in ("fetch", "complete"):
                        pairs = zip(groups[delay, layout, ARMS[0]], rows, strict=True)
                        ratios = [a[key]/b[key] for a, b in pairs]
                        print(f"{median(ratios):.3f}x({sum(x>1 for x in ratios)}/4)", end=" ")
                print(dict(Counter(tuple(r["active"]) for r in rows)))
    all_rows = [r for cohort in groups.values() for r in cohort]
    require(len(all_rows) == 64 and len(local) == 2 and len(partial) == 6, "all trials")
    for delay in (0, 20):
        for layout in ("paired", "independent"):
            serial = groups[delay, layout, "experimental-v3"]
            batch = groups[delay, layout, "experimental-all"]
            tail = groups[delay, layout, "experimental-tail"]
            ratios = [a["complete"]/b["complete"] for a, b in zip(serial, batch, strict=True)]
            print(delay, layout, "same-build paired median complete speedup and wins",
                  f"{median(ratios):.3f}x({sum(x>1 for x in ratios)}/4)",
                  "dependency medians ms serial and tail",
                  *(f"{median(x['tail'] for x in g)/1e6:.2f}" for g in (serial, tail)))
    require(all((r["wire"], r["cost"], r["staged"]) ==
                ([5, 16792344, 18129], (14, 117440512, 184680416), 8*MIB)
                for r in all_rows), "matched delivered costs")
    print("matching wire, source work, staged bytes",
          Counter((tuple(r["wire"]), r["cost"], r["staged"]) for r in all_rows))
    print("incomplete wire and verified payload", Counter((tuple(w), n) for w, n in partial))
    print("peak live process MiB", round(max(r["memory"] for r in all_rows)/1024, 2))
    print("PASS 64 cold deliveries, 6 incomplete releases refused, 2 warm controls")


if __name__ == "__main__":
    main()
