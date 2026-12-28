"""Generate a file-level, package-disjoint evaluation using actual tracked Rust files."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FORMAL = ROOT/"formal"/"pon-nakamoto-v1"/"experiments"
sys.path.insert(0,str(FORMAL))
import model_loop as reference

PLAN = "f3a476c57f5f82310c933c33c9625e8ebe57f2d67966f10f2adb2f676c78efbe"
LOOP = "aba522de7344ca3440f94ff5c2a06f28586e74516abb17b3a24addfecb1e4dcb"
INV = "e766e17c0b85a79066f09ba609beca4439e91bc66b3039fa7b10f3b00fa0b390"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def read(path, pin):
    raw = path.read_bytes()
    require(digest(raw) == pin, str(path))
    return json.loads(raw)


def git(*args):
    return subprocess.check_output(["git", "--no-lazy-fetch", *args],cwd=ROOT)


def collect():
    plan = read(HERE/"design.json", PLAN)
    inventory = read(ROOT/plan["inventory"], INV)
    require(digest((FORMAL/"model_loop.py").read_bytes()) == LOOP, "feature and optimizer pin")
    require(reference.CLASSES == plan["modules"], "labels")
    require(git("rev-parse","HEAD:trillionnium").decode().strip()==plan["input_tree"],"source tree")
    rows, blobs = [], []
    for pkg in inventory["packages"]:
        if pkg["module"] not in plan["modules"]:
            continue
        label = plan["modules"].index(pkg["module"])
        for rec in git("ls-tree", "-r", "-z", "HEAD", "--", pkg["path"]).split(b"\0"):
            if not rec.endswith(b".rs"):
                continue
            meta,name = rec.split(b"\t",1)
            mode,kind,oid = meta.split()
            require(mode in [b"100644",b"100755"] and kind==b"blob","tracked source")
            path = name.decode()
            raw = (ROOT/path).read_bytes()
            blobs.append(oid)
            code = re.sub(r"(?m)^\s*//.*$", "", raw.decode())
            normalized = re.sub(r"\s+"," ",code).strip()
            vec = reference.features(normalized)
            require(len(vec)==257 and vec[-1]==8 and max(map(abs,vec))<=8,"features")
            rows.append(dict(file=path, package=pkg["package"], label=label,
                             raw=digest(raw), text=digest(normalized.encode()),
                             vector=digest(canonical(vec)), x=vec))
    require(len(rows) == len({r["file"] for r in rows}) == 159,"inventory count")
    names = [r["file"] for r in rows]
    require(all(re.fullmatch(r"[a-zA-Z0-9_/.-]+", n) for n in names), "simple source paths")
    seen = subprocess.check_output(
        ["git","--no-lazy-fetch","hash-object","--no-filters","--stdin-paths"],
        input=("\n".join(names)+"\n").encode(),cwd=ROOT).splitlines()
    require(seen==blobs,"worktree differs from tracked input")
    counts = {key:Counter(row[key] for row in rows) for key in ("text","vector")}
    used, excluded = [], []
    for row in sorted(rows,key=lambda r:r["file"]):
        partition = used if all(counts[key][row[key]]==1 for key in counts) else excluded
        partition.append(row)
    return used, excluded


def splits(rows):
    groups = [sorted({r["package"] for r in rows if r["label"]==c}) for c in range(3)]
    require(list(map(len,groups))==[2,2,3], "packages")
    for held in product(*groups):
        part = [[],[],[],[]]
        for label in range(3):
            files = [i for i,row in enumerate(rows) if row["label"]==label]
            part[3].extend(i for i in files if rows[i]["package"] in held)
            remaining = [i for i in files if rows[i]["package"] not in held]
            remaining.sort(key=lambda i:(digest(rows[i]["file"].encode()), rows[i]["file"]))
            for j,i in enumerate(remaining):
                part[j%3].append(i)
        require(sorted(i for v in part for i in v)==list(range(len(rows))),"disjoint")
        require(all({rows[i]["label"] for i in v}=={0,1,2} for v in part),"class support")
        require({rows[i]["package"] for i in part[3]}==set(held),"outer")
        yield held, part


if __name__=="__main__":
    rows, excluded = collect()
    print("Kept", len(rows), "excluded", len(excluded), digest(canonical(rows)))
    for package in sorted({r["package"] for r in rows}):
        print(package, sum(r["package"]==package for r in rows))
    for names, part in splits(rows):
        print(names, [len(v) for v in part])
