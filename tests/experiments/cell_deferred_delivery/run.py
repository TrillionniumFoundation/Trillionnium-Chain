"""Four identical TCQ3 requests, two separate service windows and an offline check."""
import argparse
import importlib.util
import itertools
import json
from pathlib import Path
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "cell_contention_profiles"
SPEC = importlib.util.spec_from_file_location("bursts", PREVIOUS / "run.py")
bursts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bursts)
ARMS = bursts.arms.ARMS
digest = bursts.common.digest
LOCK = bursts.common.ROOT / "trillionnium/Cargo.lock"


def relink(tree, target):
    # Optional exact local reuse of previously measured, retained release libraries.
    # Use a normal independent Cargo build when these files are not available.
    deps = target / "release/deps"
    paths = {arm: target / f"tmp/libm09_{i}.rlib" for i, arm in enumerate(ARMS)}
    for dep in ("serde_json", "tempfile"):
        (paths[dep],) = deps.glob(f"lib{dep}-*.rlib")
    hashes = {name: digest(path) for name, path in paths.items()}
    with (PREVIOUS / "capacity-01.jsonl").open() as stream:
        if hashes != json.loads(next(stream))["rlib_sha256"]:
            raise ValueError("expected the original capacity control libraries")
    binaries = {}
    for arm in ARMS:
        program = tree / arm
        subprocess.run(["rustc", "--edition", "2021", "-C", "opt-level=3",
                        "-L", f"dependency={deps}", "--extern",
                        f"trnm_data_availability={paths[arm]}", "--extern",
                        f"serde_json={paths['serde_json']}", str(HERE / "delivery.rs"),
                        "-o", str(program)], check=True)
        binaries[arm] = program
    if hashes != {name: digest(path) for name, path in paths.items()}:
        raise ValueError("library changed during build")
    return binaries, hashes


def execute(binary, directory, phase, mask):
    start = time.monotonic_ns()
    result = subprocess.run([str(binary), str(phase), str(mask)], cwd=directory, check=True,
                            text=True, stdout=subprocess.PIPE, timeout=40)
    duration = time.monotonic_ns() - start
    return dict(process_ns=duration, **json.loads(result.stdout))


def trial(binary, rnd, arm, policy):
    # Three identical complete requests fit. Rotate the identity deferred on ties.
    mask = 15 if policy == "all" else 15 ^ (1 << ((rnd + 3) % 4))
    with tempfile.TemporaryDirectory(prefix="two-windows-") as temp:
        path = Path(temp)
        first = execute(binary, path, 1, mask)
        pending = sum(1 << i for i, word in enumerate(first["after"]) if not word & (1 << 17))
        second = execute(binary, path, 2, pending)
        (path / "provider").rename(path / "retired-provider")
        offline = execute(binary, path, 3, 0)
        if first["after"] != second["before"] or second["after"] != offline["state"]:
            raise ValueError("persistent receiver state changed across processes")
        if first["pin"] != second["pin"]:
            raise ValueError("manifest changed")
        return dict(round=rnd, arm=arm, policy=policy, first=first, second=second, offline=offline)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new measurement directory")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--cached-target", type=Path, help="optional original capacity build with retained libraries")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="deferred-build-") as tmp:
        tree = Path(tmp)
        if args.cached_target:
            binaries, libraries = relink(tree, args.cached_target)
        else:
            binaries = bursts.build(tree, args.offline, (HERE / "delivery.rs").read_bytes())
            libraries = None
        identities = {a: digest(path) for a, path in binaries.items()}
        if len(set(identities.values())) != 3:
            raise ValueError("expected three distinct builds")
        metadata = {
            "format": "M09 TCQ3 two-window delivery v1",
            "probe_sha256": digest(HERE / "delivery.rs"),
            "runner_sha256": digest(HERE / "run.py"),
            "lock_sha256": digest(LOCK),
            "patch_sha256": {a: digest(path) for a, path in bursts.PATCHES.items()},
            "binary_sha256": identities, "retained_rlib_sha256": libraries,
        }
        orders = list(itertools.permutations(ARMS))
        for rnd in range(12):
            print("round", rnd, flush=True)
            order = ("all", "reserve") if rnd % 2 == 0 else ("reserve", "all")
            for arm in orders[rnd % 6]:
                for policy in order:
                    row = trial(binaries[arm], rnd, arm, policy)
                    with (args.out / f"part-{rnd // 2 + 1}.jsonl").open("a", encoding="utf-8") as f:
                        print(json.dumps(row, separators=(",", ":")), file=f)
        if identities != {a: digest(path) for a, path in binaries.items()}:
            raise ValueError("binary changed during run")
        metadata["parts"] = {p.name:digest(p) for p in sorted(args.out.glob("part-*.jsonl"))}
        (args.out / "metadata.json").write_text(json.dumps(metadata,indent=2,sort_keys=True)+"\n",
                                                encoding="utf-8")


if __name__ == "__main__":
    main()
