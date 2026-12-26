"""Run the same fixed response-budget test on all three isolated builds."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from run import ARMS, COMBINED, HERE, NETWORK, ORIGINAL, PROBE, common


def check(offline):
    with tempfile.TemporaryDirectory(prefix="cell-response-") as directory:
        tree = Path(directory)
        shutil.copytree(common.ROOT / "trillionnium/crates", tree / "trillionnium/crates",
                        ignore=shutil.ignore_patterns("target", ".git"))
        for name in ("trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
                     "config/pon/work-profile-v1.json"):
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(common.ROOT / name, tree / name)
        test = tree / "trillionnium/crates/trnm-data-availability/tests/reply_budget.rs"
        with test.open("xb") as out:
            out.write((HERE / test.name).read_bytes())
        patches = {"nodelay": PROBE / "nodelay.patch", "coalesced": HERE / "coalesce.patch"}
        for arm in ARMS:
            for source in (NETWORK, common.SOURCE):
                shutil.copyfile(common.ROOT / source, tree / source)
            if arm in patches:
                subprocess.run(["git", "apply", "--whitespace=error", str(patches[arm])],
                               cwd=tree, check=True)
            if (common.digest(tree / NETWORK) != (COMBINED if arm == "coalesced" else ORIGINAL)
                    or common.digest(tree / common.SOURCE) != (
                        common.AFTER if arm == "nodelay" else common.BEFORE)):
                raise ValueError("unexpected native source")
            command = ["cargo", "test", "--locked", "-p", "trnm-data-availability",
                       "--test", "reply_budget"]
            if offline:
                command.append("--offline")
            result = subprocess.run(command, cwd=tree / "trillionnium", text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            print(arm, flush=True)
            sys.stdout.write(result.stdout)
            result.check_returncode()
            if "test result: ok. 1 passed" not in result.stdout:
                raise ValueError("missing response-budget test")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    check(parser.parse_args().offline)
