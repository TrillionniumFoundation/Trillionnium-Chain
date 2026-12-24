"""Reproduce synthetic Cell tensor stream digest timings only; no owner admission."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib

from hia.tests.native_support import NativeModule
from hia.tests.tensor_stream_readback_batched_v1 import verify_batched as verify_composed
from hia.tests.test_da_cell_tensor_stream_readback import fixture

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/data_availability/cell_tensor_stream_readback_batched_v1.hepta"
RUST = Path(__file__).with_name("rust_da_cell_tensor_stream_perf.rs")


def run():
    composition = verify_composed()
    # Original Rust package resolves sha2 0.10.9 with default + asm
    # through trnm-protocol; keep every resolved dependency identical
    # to the frozen original workspace lock, not a substitute hash.
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    pinned = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if subprocess.check_output([rustc,"--version"],text=True).split()[1] != pinned:
        raise ValueError("Original pinned Rust toolchain required")
    env = {**os.environ, "RUSTC": rustc, "CARGO_NET_OFFLINE":"true","CARGO_BUILD_JOBS":"2"}
    header,payload,_ = fixture()
    original_lock = ROOT / "trillionnium/Cargo.lock"
    original = tomllib.loads(original_lock.read_text())
    original_ids = {(p["name"],p["version"],p.get("source"),p.get("checksum"))
                    for p in original["package"]}
    with tempfile.TemporaryDirectory(prefix="trnm-cell-stream-perf-") as temp:
        directory=Path(temp)
        (directory/"src").mkdir()
        (directory/"src/main.rs").write_bytes(RUST.read_bytes())
        (directory/"Cargo.toml").write_text(
            '[package]\nname="chain-m09-stream-perf"\nversion="0.0.0"\nedition="2021"\n'
            '[dependencies]\nsha2={version="=0.10.9",features=["asm"]}\n')
        shutil.copyfile(original_lock,directory/"Cargo.lock")
        (directory/"synthetic.bin").write_bytes(payload)
        ids={}
        for backend in ("direct","selfhost"):
            with NativeModule(SOURCE,backend=backend,byte_exports=("f0",)) as m:
                target=directory/(backend+".so")
                shutil.copyfile(m.library,target)
                identity=hashlib.sha256(target.read_bytes()).hexdigest()
                if identity!=m.artifact_sha256:
                    raise ValueError("Changed emitted artifact")
                ids[backend]=identity
        if ids["direct"]==ids["selfhost"]:
            raise ValueError("Expected distinct emitted artifacts")
        subprocess.run([cargo,"generate-lockfile","--offline"],cwd=directory,env=env,check=True)
        resolved=tomllib.loads((directory/"Cargo.lock").read_text())
        for p in resolved["package"]:
            if p["name"]!="chain-m09-stream-perf" and (
                p["name"],p["version"],p.get("source"),p.get("checksum")
            ) not in original_ids:
                raise ValueError("Resolved dependency not in original pinned lock")
        subprocess.run([cargo,"build","--release","--offline","--locked"],cwd=directory,
                       env=env,check=True)
        binary=directory/"target/release/chain-m09-stream-perf"
        result=subprocess.run([str(binary),str(directory/"synthetic.bin"),str(directory/"direct.so"),
                               str(directory/"selfhost.so")],cwd=directory,env=env,check=True,
                              capture_output=True,text=True,timeout=170)
        if result.stderr:
            raise ValueError("Unexpected benchmark diagnostic")
        print(json.dumps({"source_sha256":hashlib.sha256(RUST.read_bytes()).hexdigest(),
                          "binary_sha256":hashlib.sha256(binary.read_bytes()).hexdigest(),
                          "dependency_lock_sha256":hashlib.sha256((directory/"Cargo.lock").read_bytes()).hexdigest(),
                          "artifact_sha256":ids,"payload_bytes":len(payload),"header_bytes":len(header),
                          "payload_sha256":hashlib.sha256(payload).hexdigest(),
                          "original_lock_package_ids_match":True,"composition":composition},sort_keys=True))
        print(result.stdout,end="")


if __name__=="__main__":
    run()
