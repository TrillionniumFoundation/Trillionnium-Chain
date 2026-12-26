"""Replay full native V5 histories in temporary stores on Linux."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LIBS = ("trnm_pon_node", "trnm_protocol", "trnm_crypto_primitives", "hex", "serde_json", "tempfile",
        "trnm_mvcc_fee")
FIXTURE = "trillionnium/crates/trnm-mvcc-fee/tests/model_evolution_v5.rs"
VECTOR = "formal/pon-nakamoto-v1/vectors/model-evolution-v5.json"
PINS = {
    FIXTURE: "c550dd95126679ee63ec39c4feef008075ea48ecd0ee479505efebf2b1647a46",
    VECTOR: "c572fea49b7ea4c1beee64623c499fe2565ab462bfe431747aeaea0dc27db1e5",
    "trillionnium/crates/trnm-mvcc-fee/src/model_evolution_v5.rs":
        "d49801ca533604279c7666ce13173cd839f59e3df6f460962cf17ad12c942549",
    "trillionnium/Cargo.toml": "48e0094090202b3b6d12331965be846a34c2a454ff3dc3717a532f228e4dd50b",
    "trillionnium/Cargo.lock": "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e",
    "config/pon/devnet-v1.json":
        "4491b96ead11a020e8d71f27713368b65e663eef5cfc6fd0800a166b0c2a20d4",
    "trillionnium/crates/trnm-pon-node/src/store.rs":
        "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820",
    "trillionnium/crates/trnm-pon-node/src/consensus.rs":
        "dbbd44790428ae0aff32d7305e062a6fc09ca0add0e3c4c077deefd8bfec760d",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inputs(root, here):
    require(all(sha(root / name) == value for name, value in PINS.items()), "source input")
    return {**PINS, **{name: sha(here / name) for name in ("observer.rs", "run.py")}}


def dump(obj):
    return json.dumps(obj, sort_keys=True, indent=2) + "\n"


def build(root, here, tmp):
    env = os.environ.copy()
    env.setdefault("CARGO_TARGET_DIR", str(tmp / "target"))
    env.update(CARGO_BUILD_JOBS="2", CARGO_INCREMENTAL="0", CARGO_PROFILE_TEST_DEBUG="0",
               CARGO_PROFILE_DEV_DEBUG="0", RAYON_NUM_THREADS="2")
    cargo = ["cargo", "build", "--manifest-path", "trillionnium/Cargo.toml", "--locked",
             "--offline", "--profile", "test", "-p", "trnm-pon-node", "--lib",
             "--message-format=json-render-diagnostics"]
    logs = subprocess.check_output(cargo, cwd=root, env=env, text=True)
    libraries = {k: set() for k in LIBS}
    profile = None
    for line in logs.splitlines():
        item = json.loads(line)
        name = item.get("target", {}).get("name")
        if item["reason"] == "compiler-artifact" and name in libraries:
            libraries[name].update(Path(f) for f in item["filenames"] if f.endswith(".rlib"))
            if name == "trnm_pon_node":
                profile = item["profile"]
                require(item["features"] == ["default"], "Node features")
    require(all(len(s) == 1 for s in libraries.values()), "ambiguous libraries")
    require(profile and profile["opt_level"] == "3" and profile["debug_assertions"]
            and profile["overflow_checks"] and profile["test"] is False, "Node profile")
    libs = {k: next(iter(v)) for k, v in libraries.items()}
    deps = libs["trnm_protocol"].parent
    require(all(f.parent == deps for k, f in libs.items() if k != "trnm_pon_node")
            and libs["trnm_pon_node"].parent in (deps, deps.parent), "dependency directories")
    fixture = (root / FIXTURE).read_text()
    chunks = (("fn public(", "fn vector()"), ("fn compare_witness(", "fn initial("),
              ("fn nonce(", "fn step("), ("fn digest(", "fn close("), ("fn release(", "#[test]"))
    helpers = "".join(fixture[fixture.index(start):fixture.index(stop, fixture.index(start))]
                      for start, stop in chunks)
    (tmp / "fixture.rs").write_text(helpers)
    (tmp / "oracle.json").write_bytes((root / VECTOR).read_bytes())
    (tmp / "observer.rs").write_bytes((here / "observer.rs").read_bytes())
    exe = tmp / "observer"
    flags = ["--edition", "2021", "-C", "opt-level=2", "-C", "codegen-units=1",
             "-C", "debug-assertions=yes", "-C", "overflow-checks=yes", "-C", "debuginfo=0"]
    cmd = [env.get("RUSTC", "rustc"), *flags, "-L", "dependency=" + str(deps)]
    for key, path in libs.items():
        cmd += ["--extern", f"{key}={path}"]
    subprocess.run([*cmd, "observer.rs", "-o", exe], cwd=tmp, env=env, check=True)
    rustc = subprocess.check_output([cmd[0], "--version"], cwd=root, env=env, text=True).strip()
    return exe, dict(rustc=rustc, flags=flags, cargo=cargo, node_profile=profile,
                     linked_sha256={k: sha(v) for k, v in libs.items()},
                     helper_sha256=sha(tmp / "fixture.rs"), binary_sha256=sha(exe))


def collect(root, here, out, order):
    require(sys.platform == "linux", "Linux required")
    before = inputs(root, here)
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="trnm-v5-") as work:
        tmp = Path(work)
        exe, meta = build(root, here, tmp)
        meta["source_sha256"] = before
        meta["runs"] = []
        for trial, owner in enumerate(order, 1):
            require(sha(exe) == meta["binary_sha256"], "binary changed")
            with tempfile.TemporaryDirectory(dir=tmp) as data:
                start = time.monotonic_ns()
                result = subprocess.run([exe, owner], cwd=data,
                                        env={"LANG": "C", "TMPDIR": data, "RAYON_NUM_THREADS": "1"},
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        stdin=subprocess.DEVNULL, timeout=900)
                elapsed = time.monotonic_ns() - start
            if result.returncode or result.stderr:
                (out / f"failed-{trial}.log").write_bytes(result.stdout + result.stderr)
                raise RuntimeError(f"native trial {trial} failed")
            raw = json.loads(result.stdout)
            timing = {k: raw.pop(k) for k in ("timings_ns", "samples_ns", "elapsed_ns", "producer")}
            require(timing["producer"] == owner and timing["elapsed_ns"] < elapsed, "timing")
            if trial == 1:
                (out / "history.json").write_text(json.dumps(raw, sort_keys=True, separators=(",", ":")) + "\n")
            require(raw == json.loads((out / "history.json").read_text()), "history mismatch")
            (out / f"run-{trial}.json").write_text(json.dumps(timing, sort_keys=True, separators=(",", ":")) + "\n")
            meta["runs"].append(dict(trial=trial, owner=owner, exit=0, stderr_bytes=0,
                                     process_wall_ns=elapsed, stdout_sha256=digest(result.stdout)))
            print(trial, owner, round(elapsed / 1e9, 3), raw["tip"], flush=True)
    require(inputs(root, here) == before, "source changed")
    (out / "receipts.json").write_text(dump(meta))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new local result directory")
    args = parser.parse_args()
    collect(ROOT, HERE, args.out.resolve(), ("legacy", "authenticated_v1", "authenticated_v1", "legacy"))
