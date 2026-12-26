"""Compare baseline, TCP_NODELAY and application-level small-response assembly."""
import argparse
import importlib.util
import itertools
import json
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PROBE = HERE.parent / "cell_transport_profiles"
SPEC = importlib.util.spec_from_file_location("profiles", PROBE / "run.py")
common = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(common)
NETWORK = Path("trillionnium/crates/trnm-data-availability/src/cell/network.rs")
ORIGINAL = "dd82a7a03e3b64ec74929734d0a9cdc99af61da5e2d4cf2614a578c7b2374924"
COMBINED = "fa138f815b6a6adc81ce84c67a675521f5b622a286be07193c98d9f3e22a7131"
ARMS = ("baseline", "nodelay", "coalesced")


def collect(offline):
    rows = []
    with tempfile.TemporaryDirectory(prefix="cell-compare-") as directory:
        tree = Path(directory)
        shutil.copytree(common.ROOT / "trillionnium/crates", tree / "trillionnium/crates",
                        ignore=shutil.ignore_patterns("target", ".git"))
        for name in ("trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
                     "config/pon/work-profile-v1.json"):
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(common.ROOT / name, tree / name)
        example = tree / "trillionnium/crates/trnm-data-availability/examples/profiles.rs"
        with example.open("xb") as out:
            out.write((PROBE / "profiles.rs").read_bytes())
        binaries = {}
        patches = {"nodelay": PROBE / "nodelay.patch", "coalesced": HERE / "coalesce.patch"}
        for arm in ARMS:
            # Restore pristine sources and force Cargo to observe the active arm,
            # including when an external CARGO_TARGET_DIR had a previous build.
            for path in (NETWORK, common.SOURCE):
                shutil.copyfile(common.ROOT / path, tree / path)
            if arm in patches:
                subprocess.run(["git", "apply", "--whitespace=error", str(patches[arm])],
                               cwd=tree, check=True)
            if (common.digest(tree / NETWORK) != (COMBINED if arm == "coalesced" else ORIGINAL)
                    or common.digest(tree / common.SOURCE) != (
                        common.AFTER if arm == "nodelay" else common.BEFORE)):
                raise ValueError("unexpected native source")
            binaries[arm] = common.build(tree, arm, offline)
        identities = {arm: common.digest(binary) for arm, binary in binaries.items()}
        if len(set(identities.values())) != 3:
            raise ValueError("expected three distinct builds")
        orders = list(itertools.permutations(ARMS))
        for iteration in range(12):
            group = []
            for arm in orders[iteration % len(orders)]:
                result = subprocess.run([str(binaries[arm]), str(iteration)], cwd=tree,
                                        check=True, stdout=subprocess.PIPE, text=True)
                trial = [json.loads(line) for line in result.stdout.splitlines()]
                if len(trial) != 6 or any(x["round"] != iteration for x in trial):
                    raise ValueError("incomplete trial")
                units = [{k:v for k,v in row.items() if k != "native_fetch_publish_ns"}
                         for row in trial]
                if group and group != units:
                    raise ValueError("delivery order, sizes or transfer accounting changed")
                group = units
                rows.extend(dict(arm=arm, **x) for x in trial)
    return rows, identities


def summarize(rows):
    for size, profile in itertools.product([16384,65536], [1,2,3]):
        group = [x for x in rows if x["chunk_bytes"] == size and x["profile"] == profile]
        durations = {}
        for arm in ARMS:
            arm_rows = [x for x in group if x["arm"] == arm]
            if [r["round"] for r in arm_rows] != list(range(12)):
                raise ValueError("profile or round missing")
            durations[arm] = [r["native_fetch_publish_ns"] for r in arm_rows]
        counts = {k:group[0][k] for k in ("payload_bytes","connections","responses","response_bytes")}
        yield {
            "chunk_bytes": size, "profile": profile, **counts,
            "median_ns": {arm:statistics.median(t) for arm,t in durations.items()},
            "coalesced_lower_count": {
                arm: sum(c < b for c,b in zip(durations["coalesced"], durations[arm]))
                for arm in ("baseline","nodelay")
            },
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    rows, identities = collect(parser.parse_args().offline)
    report = {
        "scope": "One loopback provider. Cold 256 KiB synthetic fetch through publication. No WAN.",
        "profiles": {"1":"TCQ1 control","2":"persistent TCQ2","3":"persistent rarest TCQ3"},
        "probe_sha256": common.digest(PROBE / "profiles.rs"),
        "cargo_lock_sha256": common.digest(common.ROOT / "trillionnium/Cargo.lock"),
        "network_sha256": {"baseline": ORIGINAL, "nodelay": ORIGINAL, "coalesced": COMBINED},
        "persistent_sha256": {"baseline":common.BEFORE,"nodelay":common.AFTER,"coalesced":common.BEFORE},
        "binary_sha256": identities,
        "summary": list(summarize(rows)), "samples": rows,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
