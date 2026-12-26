"""Build a separate observer and collect native SQLite confirmation receipts on Linux."""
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
LIBS = ("trnm_pon_node", "trnm_protocol", "trnm_crypto_primitives", "hex", "rustix", "tempfile")
FIXTURE = "tests/experiments/two_node_replay/replay.rs"
PINS = {
    FIXTURE: "80acf0cb1c0716420e44887b4a94a6981039a77ff53c8c150a5a90dc7354d1f8",
    "tests/experiments/confirmation_schedule/schedule.py":
        "4c75c4c626fdc44cad149407dc12cb98f99d18d880c0c71761222a046df05ba5",
    "trillionnium/Cargo.toml": "48e0094090202b3b6d12331965be846a34c2a454ff3dc3717a532f228e4dd50b",
    "trillionnium/Cargo.lock": "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e",
    "config/pon/devnet-v1.json":
        "4491b96ead11a020e8d71f27713368b65e663eef5cfc6fd0800a166b0c2a20d4",
    "trillionnium/crates/trnm-pon-node/src/store.rs":
        "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820",
    "trillionnium/crates/trnm-pon-node/src/consensus.rs":
        "dbbd44790428ae0aff32d7305e062a6fc09ca0add0e3c4c077deefd8bfec760d",
}
OWNERS = ("legacy", "authenticated_v1")
ORDER = tuple((OWNERS[i ^ (r % 2)], r) for r in range(6) for i in range(2))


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
    transfers = fixture[fixture.index("fn transfers("):fixture.index("fn run(size:")]
    (tmp / "transfers.rs").write_text(transfers)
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
                     transfer_source_sha256=sha(tmp / "transfers.rs"), binary_sha256=sha(exe))


def collect(root, here, out):
    require(sys.platform == "linux", "Linux required")
    before = inputs(root, here)
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="trnm-native-schedules-") as work:
        tmp = Path(work)
        exe, meta = build(root, here, tmp)
        meta["source_sha256"] = before
        meta["runs"] = []
        for trial, (owner, rotation) in enumerate(ORDER, 1):
            require(sha(exe) == meta["binary_sha256"], "binary changed")
            with tempfile.TemporaryDirectory(dir=tmp) as data:
                start = time.monotonic_ns()
                result = subprocess.run([exe, owner, str(rotation)], cwd=data,
                                        env={"LANG": "C", "TMPDIR": data, "RAYON_NUM_THREADS": "1"},
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        stdin=subprocess.DEVNULL, timeout=180)
                elapsed = time.monotonic_ns() - start
            if result.returncode or result.stderr:
                (out / f"failed-{trial}.log").write_bytes(result.stdout + result.stderr)
                raise RuntimeError(f"native trial {trial} failed")
            rows = result.stdout.splitlines(keepends=True)
            require(len(rows) > 240 and all(x.startswith(b"i,") for x in rows[-240:]),
                    "item rows")
            timings = b"".join(rows[:-240])
            items = b"".join(rows[-240:])
            if trial == 1:
                (out / "items.csv").write_bytes(items)
            require(items == (out / "items.csv").read_bytes(), "item or schedule mismatch")
            require(max(len(items), len(timings)) < 50_000, "record size")
            (out / f"run-{trial:02}.csv").write_bytes(timings)
            meta["runs"].append(dict(trial=trial, owner=owner, rotation=rotation, exit=0,
                                     stderr_bytes=0, process_wall_ns=elapsed,
                                     stdout_sha256=digest(result.stdout)))
            print(trial, owner, rotation, round(elapsed / 1e9, 3), flush=True)
    require(inputs(root, here) == before, "source changed")
    (out / "receipts.json").write_text(dump(meta))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new local result directory")
    args = parser.parse_args()
    collect(ROOT, HERE, args.out.resolve())
