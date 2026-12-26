"""Optionally bind each target to an actual locked Rust test target."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

from compare import read
from reduce import digest, require
from scope import ROOT, NATIVE

SCHEDULE = "ecdd38ca5f676aeb05478b59a86fa8871d111aed199a6bae48f9f2610dbc91f1"


def schedule(rows):
    order = sorted(rows, key=lambda x: x["index"])
    value = [dict(path=x["path"], sha256=x["sha256"]) for x in order]
    require(digest(json.dumps(value, sort_keys=True).encode()) == SCHEDULE, "schedule")
    return {item["path"] for item in value}


def check_graph(graph, expected):
    root = Path(graph["workspace_root"]).resolve()
    require(root == ROOT / "trillionnium", "workspace")
    members = set(graph["workspace_members"])
    require(len(members) == 26 and len(graph["packages"]) == 187, "identities")
    paths = []
    kinds = Counter()
    for pkg in graph["packages"]:
        if pkg["id"] in members:
            for target in pkg["targets"]:
                kinds[tuple(target["kind"]), target["test"]] += 1
                if target["test"] or target["kind"] == ["example"]:
                    path = Path(target["src_path"]).resolve(strict=True)
                    paths.append(path.relative_to(ROOT).as_posix())
    require(kinds == {(("lib",), True): 24, (("test",), True): 344, (("bin",), True): 12,
                      (("example",), False): 78, (("custom-build",), False): 1}, "target kinds")
    require(len(paths) == len(expected) and set(paths) == expected, "locked test target set")


if __name__ == "__main__":
    expected = schedule(read("independent14.jsonl"))
    if sys.argv[1:] == ["--cargo"]:
        tree = subprocess.check_output(["git", "rev-parse", "HEAD:trillionnium"], cwd=ROOT, text=True)
        require(tree.strip() == NATIVE, "different native tree")
        raw = subprocess.check_output(["cargo", "+1.95.0", "metadata", "--locked", "--all-features",
                                       "--format-version", "1", "--manifest-path", "trillionnium/Cargo.toml"],
                                      cwd=ROOT)
        check_graph(json.loads(raw), expected)
        print("Locked metadata matches all", len(expected), "test targets")
    else:
        require(len(sys.argv) == 1, "usage")
        print("Ordered schedule digest matches")
