"""Compile a read-only observer against the original candidate's Cargo artifacts."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v10b_node_replay"))
import run as link


def observe(root, stream):
    pin = link.sources()["candidate"]
    link.preflight(root, pin)
    libs, deps, profiles = link.selected(stream, root)
    cfg = json.loads((root / "config/pon/devnet-v1.json").read_bytes())
    link.check([cfg[x] for x in ("future_skew_seconds", "confirmation_depth",
                                 "confirmation_work_multiplier")] == [120, 6, 6], "installed profile")
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.check_output([rustc, "--version"], text=True, cwd=root).strip()
    link.check(version.startswith("rustc 1.95.0 "), "compiler")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        shutil.copyfile(HERE / "clock.rs", d / "clock.rs")
        shutil.copyfile(link.HERE / "transfers.rs", d / "transfers.rs")
        cmd = [rustc, *link.FLAGS, "-L", "dependency=" + str(deps)]
        for name, path in libs.items():
            cmd.extend(["--extern", f"{name}={path}"])
        subprocess.run(cmd + ["clock.rs", "-o", "sample"], cwd=d, check=True)
        for mode in ("legacy", "authenticated", "growth"):
            text = subprocess.check_output([str(d / "sample"), mode], cwd=d)
            link.check(text == (HERE / (mode + ".jsonl")).read_bytes(), mode)
        link.preflight(root, pin)
        return dict(compiler=version, candidate=pin["revision"], cargo=link.sha(stream),
                    libraries={name: link.sha(path) for name, path in libs.items()},
                    caller=link.sha(HERE / "clock.rs"), profiles=profiles, activation=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--cargo-json", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(observe(args.source.resolve(), args.cargo_json.resolve()), sort_keys=True))
