"""Compare target and case transitions from public extracts of the two runs."""
from collections import Counter
import json
import re

from reduce import TAGS, digest, require
from scope import HERE, validate

PINS = {
    "roster14read.jsonl": "743fa1d3cdd1c567e38848148920fc030f06a22b60047467601769c270160ab1",
    "independent14.jsonl": "0e28296f6e58218f6dc76531781cf4f62b2cc9aecc06177aef9b99b256dc14aa",
    "names31.jsonl": "4208adf2240032bf3be23d9b05d93f27f67121975df819190b9dc13e9ce4bdee",
    "scoped.json": "3ecb6c69c5e7ae4afe30a0a5b4526ba3612e1c0a43919bc21dea74e96e7fa492",
}
COUNTS = "passed failed ignored measured nested_summaries".split()


def read(name):
    raw = (HERE / name).read_bytes()
    require(digest(raw) == PINS[name], name)
    if name.endswith(".jsonl"):
        return [json.loads(row) for row in raw.splitlines()]
    return json.loads(raw)


def index(rows, col):
    result = {r[col]: r for r in rows}
    require(len(rows) == len(result) == 458, "incomplete roster")
    return result


def compare(cargo, direct, info):
    base = index(cargo, "path")
    rerun = index(direct, "index")
    names = index(info, "index")
    require(set(names) == set(rerun) == set(range(458)), "range")
    require(set(base) == set(index(direct, "path")), "combined paths")
    require(len({r["sha256"] for r in direct}) == 458, "independent executables")
    tagged = {"cargo": Counter(), "direct": Counter()}
    targets, cases = Counter(), Counter()
    for i in sorted(names):
        r, n = rerun[i], names[i]
        path = r["path"]
        b = base[path]
        require(re.fullmatch(r"trillionnium/crates/[\w/-]+\.rs", path), "source path")
        require(re.fullmatch("[0-9a-f]{64}", r["sha256"])
                and re.fullmatch("[0-9a-f]{64}", n["name_sha256"]), "digest")
        require(r["exit_code"] == (101 if r["failed"] else 0) and r["elapsed_ns"] > 0, "execution")
        require(n["ignored"] == sorted(set(n["ignored"])), "repeated skip")
        require(b["ignored"] == r["ignored"] == len(n["ignored"]), "ignored")
        total = b["passed"] + b["failed"]
        require(total == r["passed"] + r["failed"], "run count")
        if not total:
            targets["none_ran"] += 1
            if not n["ignored"]:
                targets["empty"] += 1
                require(n["name_sha256"] == digest(b""), "empty list")
        for key, x in (("cargo", b), ("direct", r)):
            require(all(type(x[k]) is int and x[k] >= 0 for k in COUNTS) and not x["measured"], "counts")
            require(len(n[key]) == x["failed"] and set(n[key]).isdisjoint(n["ignored"]), "case")
            require(all(re.fullmatch(r"[:\w]+", t) for t in [*n["ignored"], *n[key]]), "name")
            for flags in n[key].values():
                require([t for t in TAGS if t in flags] == flags, "markers")
                tagged[key][" + ".join(flags) or "unclassified"] += 1
            require(any(TAGS[0] in z for z in n[key].values()) == x["parent_refusal"], "target flag")
        p, q = set(n["cargo"]), set(n["direct"])
        require(len(p | q) <= total, "overfull union")
        cases["fail_fail"] += len(p & q)
        cases["fail_pass"] += len(p - q)
        cases["pass_fail"] += len(q - p)
        cases["pass_pass"] += total - len(p | q)
        targets[("fail" if p else "clear") + "_" + ("fail" if q else "clear")] += 1
    totals = {name: {k: sum(x[k] for x in rows) for k in COUNTS}
              for name, rows in (("cargo", cargo), ("direct", direct))}
    return dict(totals=totals, targets=dict(targets), executed_cases=dict(cases),
                case_markers=tagged, direct_sum_elapsed_ns=sum(x["elapsed_ns"] for x in direct))


def observations():
    validate(read("scoped.json"))
    return compare(*(read(f) for f in PINS if f.endswith(".jsonl")))


if __name__ == "__main__":
    print(json.dumps(observations(), sort_keys=True, indent=2))
