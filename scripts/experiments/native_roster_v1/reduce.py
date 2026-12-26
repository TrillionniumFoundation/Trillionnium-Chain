"""Reduce trusted local Cargo/libtest logs to public counts and test identifiers."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

RUN = re.compile(r"^ +Running [^\n]*\(([^\n]+)\)$", re.M)
SUM = re.compile(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", re.M)
START = re.compile(r"^running (\d+) tests?$", re.M)
CASE = re.compile(r"test ([:\w]+)(?: - should panic)? \.\.\. ")
SKIP = re.compile(CASE.pattern + r"ignored")
FAIL = re.compile(r"^---- ([:\w]+) stdout ----$", re.M)
TAGS = ("PUBLIC_HOST_KERNEL_PARENT", "PUBLIC_HOST_PROCESS_CAPACITY",
        "Disk quota exceeded", "RESOURCE_OWNER_NODE_BUSY", "Disconnected")
COUNTS = ("passed", "failed", "ignored", "measured")


def require(valid, message):
    if not valid:
        raise ValueError(message)


def digest(blob):
    return sha256(blob).hexdigest()


def blocks(text):
    x = list(RUN.finditer(text))
    require(len(x) == len({m[1] for m in x}), "repeated executable")
    return {m[1]: text[m.end(): x[i+1].start() if i+1 < len(x) else None]
            for i, m in enumerate(x)}


def identify(text):
    start = START.search(text)
    results = list(SUM.finditer(text))
    require(start and results, "incomplete")
    last = results[-1]
    p, f, i, m, unused = map(int, last.groups()[1:])
    require(p + f + i == int(start[1]) and m == unused == 0, "counts")
    require(last[1] == ("FAILED" if f else "ok"), "verdict")
    names = set(CASE.findall(text))
    ignored = set(SKIP.findall(text))
    failed = FAIL.findall(text)
    require(len(names) == p+f+i and len(ignored) == i, "name accounting")
    require(len(set(failed)) == len(failed) == f and set(failed) <= names-ignored, "failures")
    if f:
        tail = text[:last.start()].rsplit("\nfailures:\n", 1)[-1]
        require(set(failed) == set(re.findall(r"^    ([:\w]+)$", tail, re.M)), "failure list")
    reasons = {}
    for name in failed:
        section = text.split("---- "+name+" stdout ----", 1)[1]
        section = section.split("\n---- ", 1)[0].split("\nfailures:")[0]
        reasons[name] = [tag for tag in TAGS if tag in section]
    return (dict(passed=p, failed=f, ignored=i, measured=m, nested_summaries=len(results)-1,
                 parent_refusal=bool(f and TAGS[0] in text)), names, ignored, reasons)


def analyze(where):
    source = json.loads((where/"roster14.json").read_bytes())
    first = blocks((where/"full14.log").read_text())
    require(len(first) == len(source) == 458 and {x["exe"] for x in source} == set(first), "roster")
    cargo = {x["path"]: first[x["exe"]] for x in source}
    base = {r["path"]: r for r in map(json.loads, (where/"roster14read.jsonl").read_text().splitlines())}
    again = where/"independent14"
    schedule = json.loads((again/"schedule.json").read_bytes())
    runs = {r["index"]: r for r in map(json.loads, (again/"outcomes.jsonl").read_text().splitlines())}
    require(len(schedule) == len(runs) == len(cargo) == len(base) == 458, "complete coverage")
    rows = []
    for i, entry in enumerate(schedule):
        path = entry["path"]
        require(re.fullmatch(r"trillionnium/crates/[\w/-]+\.rs", path), "source path")
        require(runs[i]["path"] == path and runs[i]["sha256"] == entry["sha256"], "schedule")
        left = cargo[path]
        right = (again/f"{i}.log").read_text()
        a, x, skipped, old = identify(left)
        b, y, ignored, new = identify(right)
        for data, actual in [(base[path], a), (runs[i], b)]:
            require(all(data[k] == v for k, v in actual.items()), "outcome cross-check")
        require(x == y and ignored == skipped, "different names " + path)
        ordered = "\n".join(sorted(x)) + ("\n" if x else "")
        rows.append(dict(index=i, name_sha256=digest(ordered.encode()), ignored=sorted(ignored),
                         cargo=old, direct=new))
    return rows


if __name__ == "__main__":
    for row in analyze(Path(sys.argv[1])):
        print(json.dumps(row, sort_keys=True, separators=(",", ":")))
