"""Matched TCQ2 and TCQ3 cold fetch bursts. No source tree changes."""
import argparse
import importlib.util
import itertools
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("arms", HERE.parent / "cell_coalesced_profiles/run.py")
arms = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(arms)
common = arms.common
PATCHES = {"nodelay": arms.PROBE / "nodelay.patch", "coalesced": arms.HERE / "coalesce.patch"}


def build(tree, offline, probe):
    shutil.copytree(common.ROOT / "trillionnium/crates", tree / "trillionnium/crates",
                    ignore=shutil.ignore_patterns("target", ".git"))
    for name in ("trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
                 "config/pon/work-profile-v1.json"):
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(common.ROOT / name, tree / name)
    # Reuse the original isolated Cargo example build helper with this probe.
    example = tree / "trillionnium/crates/trnm-data-availability/examples/profiles.rs"
    with example.open("xb") as out:
        out.write(probe)
    binaries = {}
    for arm in arms.ARMS:
        for path in (arms.NETWORK, common.SOURCE):
            shutil.copyfile(common.ROOT / path, tree / path)
        if arm in PATCHES:
            subprocess.run(["git", "apply", "--whitespace=error", str(PATCHES[arm])],
                           cwd=tree, check=True)
        if (common.digest(tree / arms.NETWORK) != (arms.COMBINED if arm == "coalesced" else arms.ORIGINAL)
                or common.digest(tree / common.SOURCE) != (
                    common.AFTER if arm == "nodelay" else common.BEFORE)):
            raise ValueError("unexpected native source")
        binaries[arm] = common.build(tree, arm, offline)
    return binaries


def source(capacity):
    probe = (HERE / "contention.rs").read_bytes()
    if not capacity:
        return probe
    # Use the very same trial implementation with a 3 versus 4 worker schedule.
    base = probe.split(b"fn main() {")[0]
    base = base[:base.index(b"const CONDITIONS")] + base[base.index(b"const SHORT"):]
    return base + (HERE / "capacity.rs").read_bytes().replace(b"//!", b"//")


def observe(tree, binaries, capacity, metadata):
    import hashlib
    identities = {arm: common.digest(binary) for arm, binary in binaries.items()}
    if len(set(identities.values())) != 3:
        raise ValueError("expected three distinct builds")
    print(json.dumps({
        "format": "M09 capacity control v1" if capacity else "M09 four-client bursts v1",
        "probe_sha256": hashlib.sha256(source(capacity)).hexdigest(),
        "cargo_lock_sha256": common.digest(common.ROOT / "trillionnium/Cargo.lock"),
        "patch_sha256": {arm: common.digest(path) for arm, path in PATCHES.items()},
        "network_sha256": {"baseline": arms.ORIGINAL, "nodelay": arms.ORIGINAL,
                           "coalesced": arms.COMBINED},
        "persistent_sha256": {"baseline": common.BEFORE, "nodelay": common.AFTER,
                              "coalesced": common.BEFORE},
        "binary_sha256": identities, **metadata,
    }), flush=True)
    orders = list(itertools.permutations(arms.ARMS))
    for iteration in range(12):
        for arm in orders[iteration % 6]:
            print("round", iteration, arm, file=sys.stderr, flush=True)
            result = subprocess.run([str(binaries[arm]), str(iteration)], cwd=tree,
                                    check=True, stdout=subprocess.PIPE, text=True)
            group = [json.loads(line) for line in result.stdout.splitlines()]
            if len(group) != (4 if capacity else 6) or any(row["round"] != iteration for row in group):
                raise ValueError("incomplete round")
            for row in group:
                print(json.dumps(dict(arm=arm, **row), separators=(",", ":")), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--capacity", action="store_true",
                        help="repeat the limited-budget comparison with three and four workers")
    config = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="cell-bursts-") as directory:
        tree = Path(directory)
        binaries = build(tree, config.offline, source(config.capacity))
        observe(tree, binaries, config.capacity, {})


if __name__ == "__main__":
    main()
