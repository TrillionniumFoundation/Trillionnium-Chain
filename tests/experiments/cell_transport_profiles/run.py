"""Paired cold-cache loopback study of the existing Cell transport profiles."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = Path("trillionnium/crates/trnm-data-availability/src/cell/network/persistent.rs")
BEFORE = "0a5eb5aba7dc838a73fd05dafbd69412b08cd8347cd839398f74bb85e52adde4"
AFTER = "9bded82cf8dd3db4703fd15001f9716515a4e0337413d656bdd99f906733bd69"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(tree, arm, offline):
    command = ["cargo", "build", "--release", "--locked", "-p", "trnm-data-availability",
               "--example", "profiles", "--message-format=json-render-diagnostics"]
    if offline:
        command.append("--offline")
    result = subprocess.run(command, cwd=tree / "trillionnium", check=True,
                            text=True, stdout=subprocess.PIPE)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    paths = [e["executable"] for e in events if e.get("reason") == "compiler-artifact"
             and e.get("target", {}).get("name") == "profiles" and e.get("executable")]
    if len(paths) != 1:
        raise ValueError("expected one named example")
    # Cargo may reuse its target location when compiling the second arm.
    binary = tree / (arm + Path(paths[0]).suffix)
    shutil.copy2(paths[0], binary)
    return binary


def collect(offline):
    rows = []
    with tempfile.TemporaryDirectory(prefix="cell-profiles-") as directory:
        tree = Path(directory)
        shutil.copytree(ROOT / "trillionnium/crates", tree / "trillionnium/crates",
                        ignore=shutil.ignore_patterns("target", ".git"))
        for name in ("trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
                     "config/pon/work-profile-v1.json"):
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, tree / name)
        example = tree / "trillionnium/crates/trnm-data-availability/examples/profiles.rs"
        with example.open("xb") as out:
            out.write((HERE / example.name).read_bytes())
        if digest(tree / SOURCE) != BEFORE:
            raise ValueError("expected the reviewed original persistent transport source")
        binaries = {"baseline": build(tree, "baseline", offline)}
        subprocess.run(["git", "apply", "--whitespace=error", str(HERE / "nodelay.patch")],
                       cwd=tree, check=True)
        if digest(tree / SOURCE) != AFTER:
            raise ValueError("unexpected experimental source")
        binaries["nodelay"] = build(tree, "nodelay", offline)
        identities = {arm: digest(binary) for arm, binary in binaries.items()}
        if len(set(identities.values())) != 2:
            raise ValueError("expected distinct executables")
        for iteration in range(12):
            order = ["baseline", "nodelay"] if iteration % 2 == 0 else ["nodelay", "baseline"]
            for arm in order:
                result = subprocess.run([str(binaries[arm]), str(iteration)], cwd=tree,
                                        check=True, stdout=subprocess.PIPE, text=True)
                trial = [json.loads(line) for line in result.stdout.splitlines()]
                if len(trial) != 6 or any(x["round"] != iteration for x in trial):
                    raise ValueError("incomplete paired trial")
                rows.extend(dict(arm=arm, **x) for x in trial)
    return rows, identities


def summarize(rows):
    summary = []
    for size in [16384, 65536]:
        for profile in [1, 2, 3]:
            group = [x for x in rows if x["profile"] == profile and x["chunk_bytes"] == size]
            durations = {}
            for arm in ["baseline", "nodelay"]:
                arm_rows = [x for x in group if x["arm"] == arm]
                if [r["round"] for r in arm_rows] != list(range(12)):
                    raise ValueError("profile or round missing")
                durations[arm] = [r["native_fetch_publish_ns"] for r in arm_rows]
            metrics = ["payload_bytes", "connections", "responses", "response_bytes"]
            counts = {key: sorted(set(r[key] for r in group)) for key in metrics}
            if any(len(v) != 1 for v in counts.values()):
                raise ValueError("different transport counts between pairs")
            baseline, nodelay = durations["baseline"], durations["nodelay"]
            summary.append({
                "profile": profile, "chunk_bytes": size,
                "baseline_median_ns": statistics.median(baseline),
                "nodelay_median_ns": statistics.median(nodelay),
                "paired_lower_count": sum(b < a for a, b in zip(baseline, nodelay)),
                "paired_median_baseline_over_nodelay": statistics.median(
                    a / b for a, b in zip(baseline, nodelay)),
                **{k: v[0] for k, v in counts.items()},
            })
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    rows, identities = collect(parser.parse_args().offline)
    print(json.dumps({
        "scope": "Synthetic 256 KiB local cold fetch through publication. No model or WAN.",
        "profiles": {"1": "TCQ1 control", "2": "persistent TCQ2", "3": "persistent rarest TCQ3"},
        "persistent_source_sha256": {"baseline": BEFORE, "nodelay": AFTER},
        "probe_sha256": digest(HERE / "profiles.rs"),
        "binary_sha256": identities,
        "cargo_lock_sha256": digest(ROOT / "trillionnium/Cargo.lock"),
        "summary": summarize(rows), "samples": rows,
    }, indent=2))


if __name__ == "__main__":
    main()
