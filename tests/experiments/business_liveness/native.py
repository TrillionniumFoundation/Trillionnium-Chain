"""Optional offline Linux rerun or comparison of two development Node APIs."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from bounds import require

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PRIOR = HERE.parent/"model_chain_replay"
BUILDER = PRIOR/"run.py"
PREVIOUS = PRIOR/"observations/receipts.json"
FIXTURE = HERE.parent/"two_node_replay/replay.rs"
DEV = ROOT/"config/pon/devnet-v1.json"
LEDGER = ROOT/"formal/pon-nakamoto-v1/joint_consensus_qualification.py"
NODE = ROOT/"trillionnium/crates/trnm-pon-node/src"
EXECUTOR = ROOT/"trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs"
PINS = {
    BUILDER: "5577928af5f37c7da4a790d7545e130a3e2895be97d4a873624d6ada4f6a054a",
    PREVIOUS: "0977c6d789489a93a4b7b8dc08136762ef5510ea5d10a9531e886aa700dc53e9",
    FIXTURE: "80acf0cb1c0716420e44887b4a94a6981039a77ff53c8c150a5a90dc7354d1f8",
    LEDGER: "14c6a9eef9da884bed2d24d4b07980b5ce8146760c162ec1b9827287b735f4ec",
    NODE/"store/mempool.rs": "9fa3e45e78b637d75d0e1f21b3a93f2b0bf01d17eadde725274dfffd461ab62c",
    NODE/"mining.rs": "dafebddb9b30baf4ef4e6c9c38173998e8da3f84bf773a004201d7094cfe030a",
    EXECUTOR: "86365541647e8ded120c87c43959074578ad78c933baeab4e4b0b9387b2c5059",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def tx_source():
    text = FIXTURE.read_text()
    start = text.index("fn transfers(")
    return text[start:text.index("\n}\n", start)+3].encode()


def inputs():
    require(all(sha(p) == v for p, v in PINS.items()), "pinned source mismatch")
    prior = json.loads(PREVIOUS.read_bytes())
    for name, expected in prior["source_sha256"].items():
        if name.startswith(("trillionnium/", "config/")):
            require(sha(ROOT/name) == expected, name)
    cfg = json.loads(DEV.read_bytes())
    require(cfg["not_mainnet"] and cfg["confirmation_depth"] == 6
            and cfg["confirmation_work_multiplier"] == 6, "development profile")
    properties, = [ast.literal_eval(item.value) for item in ast.parse(LEDGER.read_text()).body
                   if isinstance(item, ast.Assign)
                   and any(getattr(k, "id", "") == "PROPERTIES" for k in item.targets)]
    require(properties["business_liveness"] == {
        "metric": "eligible-honest-transaction-inclusion-and-service",
        "derived_from_chain_growth": False, "failure_bound": None}, "ledger scope changed")
    return prior, properties["business_liveness"]


def cached(tmp, deps, prior):
    selected = {}
    rustc = os.environ.get("RUSTC", "rustc")
    cmd = [rustc, *prior["flags"], "-L", "dependency="+str(deps)]
    for name, expected in prior["linked_sha256"].items():
        files = [p for p in deps.glob(f"lib{name}-*.rlib") if sha(p) == expected]
        require(len(files) == 1, "one exact cached library required for " + name)
        selected[name] = files[0]
        cmd += ["--extern", f"{name}={files[0]}"]
    exe = tmp/"observer"
    subprocess.run([*cmd, "observer.rs", "-o", exe], cwd=tmp, check=True)
    require(all(sha(p) == prior["linked_sha256"][k] for k, p in selected.items()), "cache changed")
    return exe


def replay(deps):
    require(sys.platform == "linux", "Linux reference runner")
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    prior, _ = inputs()
    with tempfile.TemporaryDirectory(prefix="liveness-") as folder:
        tmp = Path(folder)
        (tmp/"observer.rs").write_bytes((HERE/"observer.rs").read_bytes())
        (tmp/"transfers.rs").write_bytes(tx_source())
        if deps:
            exe = cached(tmp, deps.resolve(), prior)
        else:
            sys.path.insert(0, str(PRIOR))
            from run import build
            os.environ["CARGO_TARGET_DIR"] = str(tmp/"target")
            exe, _ = build(ROOT, HERE, tmp)
        run = subprocess.run([exe], cwd=tmp, env={**os.environ, "TMPDIR": folder},
                             capture_output=True, check=True)
        require(not run.stderr, "unexpected diagnostics")
        require(json.loads(run.stdout) == json.loads((HERE/"observed.json").read_bytes()),
                "native replay differs")
        print("Reproduced all eight development histories and reopen checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached-deps", type=Path, help="optional original dependency directory")
    replay(parser.parse_args().cached_deps)
