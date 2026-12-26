"""Read pinned public inputs and optionally replay in two disposable stores."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from service import check

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = HERE.parent / "business_liveness"
PINS = {
    BASE/"observer.rs": "b8c6ba821bc8551fb6fe7dfe1ca4df6b73c6ca8aa37e042c33eea35c945a0b79",
    BASE/"native.py": "88f27569581ce8ef444c2e3238dd2548782dcca3d5b1dc537c0a4cacd0f0a88b",
    BASE/"bounds.py": "fffcd0ec03fded4b8f0cbe18d83e8960720b7d5259f0597d08bf0fb23a139d48",
    BASE/"observed.json": "1fc986c9f01f3d1cf762da51b01a5daf3163ed15ef0abd9efe73289034ccc33b",
    ROOT/"config/pon/ledger-v1.json": "6755e36aab0ab9f4743da331a8dcd3374d657ff80f027ecf28db922e6d5ea39a",
    ROOT/"trillionnium/crates/trnm-pon-node/src/main.rs":
        "7d0d131c9487f2e4eb6fe6edf9b0afa8cf69c2faad9e922bdc739aa4c51e37d3",
    HERE/"receipt.json": "c4f445fcba928a4d2a4d6eef9c47e02c2e757c52be7f4d8bf3ad53a00eb61383",
}


def common():
    src = (BASE/"observer.rs").read_text()
    return src[src.index("use serde_json"):src.index("fn trial(")].encode()


def inputs():
    check(all(hashlib.sha256(p.read_bytes()).hexdigest() == h for p, h in PINS.items()), "pins")
    sys.path.insert(0, str(BASE))
    import native
    prior, _ = native.inputs()
    receipt = json.loads((HERE/"receipt.json").read_bytes())
    for key in ("rustc", "flags", "node_profile", "linked_sha256"):
        check(prior[key] == receipt[key], "library or build identity")
    check(receipt["exit"] == receipt["stderr_bytes"] == 0, "observer failure")
    check(native.sha(HERE/"observer.rs") == receipt["observer_sha256"], "observer")
    check(native.sha(HERE/"observed.json") == receipt["stdout_sha256"], "observations")
    check(native.digest(common()) == receipt["common_sha256"], "public helper")
    check(native.digest(native.tx_source()) == receipt["transfers_sha256"], "transactions")
    return native, prior


def compare(deps):
    check(sys.platform == "linux", "Linux reference host")
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    native, prior = inputs()
    with tempfile.TemporaryDirectory(prefix="shape-") as isolated:
        tmp = Path(isolated)
        (tmp/"observer.rs").write_bytes((HERE/"observer.rs").read_bytes())
        (tmp/"common.rs").write_bytes(common())
        (tmp/"transfers.rs").write_bytes(native.tx_source())
        if deps:
            exe = native.cached(tmp, deps.resolve(), prior)
        else:
            sys.path.insert(0, str(native.PRIOR))
            from run import build
            os.environ["CARGO_TARGET_DIR"] = str(tmp/"target")
            exe, _ = build(ROOT, HERE, tmp)
        result = subprocess.run([exe], cwd=tmp, capture_output=True,
                                env={**os.environ, "TMPDIR": isolated}, check=True)
        check(not result.stderr, "unexpected diagnostics")
        check(json.loads(result.stdout) == json.loads((HERE/"observed.json").read_bytes()),
              "native comparison")
        print("Reproduced ten native development histories.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cached-deps", type=Path, help="original cached libraries by digest")
    compare(cli.parse_args().cached_deps)
