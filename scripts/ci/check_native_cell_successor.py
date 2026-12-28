"""Local replay of native Cell controls on the reviewed two-lockfile successor.

The historical qualification script and its original source restrictions remain
unchanged. This runner makes no CI, worker, payment, production or model claim.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib

from ci_observation import run
from verify_ci_source import verify
import qualify_native_cell_task_computation_dev_v1 as historical

ROOT = Path(__file__).resolve().parents[2]
BASE = "d9083dd15359da3abf3c2d81c0f2f01291aeaf38"
TREES = {
    "trillionnium": "a60131473c1c9e2780703eec8b4c58e192b174ce",
    "config": "e56b6f2600e0af1d4e55e785483fedebca06a251",
    "tests/fuzz": "7b1101f61814f3392814f9ba06974faa64116693",
}
PINS = {
    "trillionnium/Cargo.lock": "cd517d6cfbdc53a16661f99600d877e428f67a391b5b871e5c9cb17db8f1787c",
    "tests/fuzz/Cargo.lock": "1b8ff3d14728ff2b4614a17083c229ad45940c1e4524abfe008ef8b8fd737f93",
    "scripts/ci/qualify_native_cell_task_computation_dev_v1.py": "fa391d601f56667a4e79f07f5c640854ca4c662b42781d81ace6f9036ece203b",
    "scripts/ci/test_qualify_native_cell_task_computation_dev_v1.py": "d1f1baa6e095a49fa55ed3aaf83936c257068821b1e50b194259d072382b3823",
    "scripts/ci/ci_observation.py": "389154c792fd3c734621278fb4188e9863ff599efb0c9b863316f540a94eab4a",
    "scripts/ci/verify_ci_source.py": "0ddfd07719eae98913348c82b06d3e4522d721c353d9b01d6deac0dfda619946",
    "scripts/experiments/native_cell_task_computation_dev_v1/encoding_vectors.py":
        "2ab5f6e1030d7f669ee82db5b8a01be9f4d9ae5814e8727b30a5f39540eeb6d8",
}
GRAPH = {"trillionnium": (26, 182), "tests/fuzz": (1, 153)}
WANTED = {"trnm_pon_node": "src/lib.rs", "cell_native_v1": "tests/cell_native_v1.rs",
          "native_task_operation_v2": "tests/native_task_operation_v2.rs"}
LANES = (
    ("bridge", "trnm_pon_node", historical.BRIDGE_PREFIX, historical.BRIDGE),
    ("funding", "trnm_pon_node", historical.FUNDING_PREFIX, historical.FUNDING),
    ("cell", "cell_native_v1", "", historical.CELL),
    ("task", "native_task_operation_v2", "", historical.TASK),
)
require, digest, save = historical.require, historical.digest, historical.save


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT, text=True).strip()


def confirm_source(expected):
    require(re.fullmatch("[0-9a-f]{40}", expected), "an exact commit is required")
    git("merge-base", "--is-ancestor", BASE, expected)
    for path, tree in TREES.items():
        require(git("rev-parse", expected + ":" + path) == tree, "tree drift at " + path)
    for path, pin in PINS.items():
        require(digest(ROOT / path) == pin, "file drift at " + path)
    require(historical.LOCK != PINS["trillionnium/Cargo.lock"], "historical lock identity changed")


def metadata(raw):
    records = [json.loads(line) for line in raw.splitlines() if line.startswith("{")]
    require(len(records) == 1, "ambiguous metadata")
    return records[0]


def graph_counts(label, raw, *, all_features=False):
    graph = metadata(raw)
    packages = [p["id"] for p in graph["packages"]]
    nodes = [n["id"] for n in graph["resolve"]["nodes"]]
    members = graph["workspace_members"]
    counts = (len(members), len(packages))
    expected = (26, 187) if all_features and label == "trillionnium" else GRAPH[label]
    require(counts == expected, "different graph cardinality")
    require(len(set(packages)) == len(packages) and len(set(members)) == len(members)
            and set(members) <= set(packages) and sorted(nodes) == sorted(packages), "graph identities differ")
    require(Path(graph["workspace_root"]).resolve() == ROOT / label, "different workspace")
    return counts


# Default native metadata excludes these optional OpenSSL packages. The
# all-feature graph must contain every locked identity, including all five.
OPTIONAL_NATIVE = {
    ("foreign-types", "0.3.2"), ("foreign-types-shared", "0.1.1"),
    ("openssl", "0.10.81"), ("openssl-macros", "0.1.1"), ("openssl-sys", "0.9.117"),
}


def check_locked_graph(label, raw, *, all_features=False):
    packages = metadata(raw)["packages"]
    locked = tomllib.loads((ROOT / label / "Cargo.lock").read_text())["package"]

    def identity(record):
        return (record["name"], record["version"], record.get("source"))

    expected = {identity(p) for p in locked}
    require(len(expected) == len(locked), "duplicate lock identities")
    if label == "trillionnium" and not all_features:
        skipped = {item for item in expected if item[:2] in OPTIONAL_NATIVE}
        require(len(skipped) == 5, "optional package roster changed")
        expected -= skipped
    observed = {identity(p) for p in packages}
    require(len(packages) == len(observed) and observed == expected, "resolved lock identities differ")
    return len(observed)


def artifacts(raw, target):
    found = {}
    for line in raw.splitlines():
        if not line.startswith("{"):
            continue
        item = json.loads(line)
        if item.get("reason") != "compiler-artifact" or not item.get("executable"):
            continue
        name = item["target"]["name"]
        if name not in WANTED or not item["profile"]["test"]:
            continue
        source = ROOT / "trillionnium/crates/trnm-pon-node" / WANTED[name]
        binary = Path(item["executable"]).resolve(strict=True)
        require(Path(item["target"]["src_path"]).resolve(strict=True) == source, "unexpected source")
        require(item["fresh"] is False and name not in found, "reused or duplicate artifact")
        require(binary.is_relative_to(target) and binary.is_file(), "unexpected binary path")
        found[name] = {"path": str(binary), "sha256": digest(binary)}
    require(set(found) == set(WANTED) and len({r["path"] for r in found.values()}) == len(WANTED),
            "incomplete or aliased artifact set")
    return found


def controls(command, target, report):
    raw = command("vectors", ["python3", "-B", "scripts/experiments/native_cell_task_computation_dev_v1/encoding_vectors.py"])
    vector = ROOT / "trillionnium/crates/trnm-pon-node/tests/data/native_cell_task_computation_dev_v1.json"
    require(raw.encode() == vector.read_bytes(), "encoding vectors changed")
    cargo = ["cargo", "test", "--locked", "--manifest-path", "trillionnium/Cargo.toml",
             "-p", "trnm-pon-node", "--target-dir", str(target)]
    built = command("build", cargo + ["--lib", "--test", "cell_native_v1", "--test", "native_task_operation_v2",
                                     "--no-run", "--message-format=json"], 1800)
    binaries = artifacts(built, target)
    report["binaries"] = binaries
    passed = report["passed"]
    for label, name, prefix, cases in LANES:
        item = binaries[name]
        path = item["path"]
        require(digest(Path(path)) == item["sha256"], "binary changed before enumeration")
        tests = historical.roster(command(label + "-list", [path, "--list"]))
        require({t for t in tests if t.startswith(prefix)} == cases, "different test roster")
        args = [path] + ([prefix] if prefix else []) + ["--show-output", "--test-threads=1"]
        require(digest(Path(path)) == item["sha256"], "binary changed after enumeration")
        historical.checked_results(command(label, args, 1200), cases, len(tests) - len(cases))
        require(digest(Path(path)) == item["sha256"], "binary changed during tests")
        passed[label] = sorted(cases)
    doc = command("rustdoc", cargo + ["--doc", "NativeCellTaskComputationObservationV1"])
    require(re.findall(r"test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;", doc)
            == [("ok", "1", "0", "0")], "compile-fail count")
    require(re.search(r"^test .*NativeCellTaskComputationObservationV1 .* - compile fail \.\.\. ok$", doc, re.M),
            "compile-fail identity")
    report["compile_fail"] = True
    require([len(passed[label]) for label, *_ in LANES] == [10, 12, 12, 4], "control counts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    args = parser.parse_args()
    expected, out, target = args.expected, args.out.resolve(), args.target.resolve()
    for a, b in ((ROOT, out), (ROOT, target), (target, out)):
        require(not a.is_relative_to(b) and not b.is_relative_to(a), "overlapping paths")
    out.mkdir(parents=True, exist_ok=False)
    report = dict(schema="cell-successor-native-replay-v1", result="FAILED", base=BASE, commit=expected,
                  trees=TREES, pins=PINS, graphs={}, passed={}, commands=[], compile_fail=False,
                  historical_ci_qualified=False, hosted_ci=False, worker_execution_verified=False,
                  physical_costs_verified=False, payment_authority=False, production_activation=False)

    def command(label, argv, timeout=900):
        log = out / (label + ".log")
        save(out / (label + ".intent.json"), dict(argv=argv, timeout_seconds=timeout))
        r = run(argv, log, timeout=timeout, expected_source=expected)
        r.update(log_sha256=digest(log), step=label)
        save(out / (label + ".result.json"), r)
        report["commands"].append(r)
        print(label, r["exit_code"], flush=True)
        require(r["exit_code"] == 0 and r["source_verified"] is True, label + " failed")
        return log.read_text()

    try:
        target.mkdir(parents=True, exist_ok=False)
        save(out / "before.json", verify("head", expected, root=ROOT))
        confirm_source(expected)
        require("release: 1.95.0\n" in command("rustc", ["rustc", "-Vv"]), "compiler release")
        require(command("cargo", ["cargo", "-V"]).startswith("cargo 1.95.0 "), "Cargo release")
        command("preflight", ["bash", "scripts/project-preflight.sh", "--audit"])
        command("format", ["cargo", "fmt", "--manifest-path", "trillionnium/Cargo.toml", "--all", "--", "--check"])
        for name in ("test_ci_source_integrity", "test_qualify_native_cell_task_computation_dev_v1",
                     "test_native_cell_successor"):
            command(name, ["python3", "-B", "scripts/ci/" + name + ".py", "-v"])
        command("canonical", ["bash", "scripts/ci/check_canonical_development_plan.sh"], 1800)
        command("inventory", ["python3", "scripts/refresh_distributed_source_inventory.py", "--check"])
        for label in GRAPH:
            raw = command(label.replace("/", "-"), ["cargo", "metadata", "--locked", "--manifest-path",
                                                    label + "/Cargo.toml", "--format-version", "1"])
            report["graphs"][label] = graph_counts(label, raw)
            check_locked_graph(label, raw)
        complete = command("native-features", ["cargo", "metadata", "--locked", "--all-features",
                                              "--manifest-path", "trillionnium/Cargo.toml",
                                              "--format-version", "1"])
        report["all_feature_graph"] = graph_counts("trillionnium", complete, all_features=True)
        check_locked_graph("trillionnium", complete, all_features=True)
        controls(command, target / "tests", report)
        command("clippy", ["cargo", "clippy", "--locked", "--manifest-path", "trillionnium/Cargo.toml",
                           "--workspace", "--all-targets", "--all-features", "--target-dir", str(target / "lint"),
                           "--", "-D", "warnings"], 1800)
        confirm_source(expected)
        save(out / "after.json", verify("head", expected, root=ROOT))
        report["result"] = "LOCAL_SCOPED_REPLAY_PASSED"
    except Exception as error:
        report["error"] = repr(error)
        try:
            save(out / "after-failure.json", verify("head", expected, root=ROOT))
        except Exception as secondary:
            report["source_after_error"] = repr(secondary)
        raise
    finally:
        save(out / "REPORT.json", report)


if __name__ == "__main__":
    main()
