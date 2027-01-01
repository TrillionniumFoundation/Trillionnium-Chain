"""Emit the unchanged M05 machines under the explicit v3 registry and source relation."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
CRATE = ROOT / "trillionnium/crates/trnm-mempool"
NATIVE = CRATE / "native"
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
LEGACY = [['qos', 'trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.manifest', '98c65e3a34142a9366df5857466af0e19d7f3fc23f9f569635fd5cfa8cbe082d'], ['durable', 'trillionnium/crates/trnm-mempool/native/mempool_durable_selfhost.manifest', 'd2e7f16e1eccf57d46e39eb93d80b1dfec569c5f890da27c83bf0afb69b726e1'], ['typed', 'trillionnium/crates/trnm-mempool/native/typed_metadata_v2_selfhost.manifest', 'ee2c4f32475613842b0c4178349d0fab463ad66b4eeb4d0085df7bbbc4267312']]
ALLOWED = [["durable","hia/components.json"],["durable","trillionnium/crates/trnm-mempool/Cargo.toml"],["durable","trillionnium/crates/trnm-mempool/build.rs"],["durable","trillionnium/crates/trnm-mempool/durable_build.rs"],["durable","trillionnium/crates/trnm-mempool/src/lib.rs"],["qos","hia/components.json"],["qos","trillionnium/crates/trnm-mempool/Cargo.toml"],["qos","trillionnium/crates/trnm-mempool/build.rs"],["qos","trillionnium/crates/trnm-mempool/src/lib.rs"],["qos","trillionnium/crates/trnm-pon-node/Cargo.toml"],["typed","hia/components.json"],["typed","trillionnium/crates/trnm-mempool/build.rs"],["typed","trillionnium/crates/trnm-mempool/typed_metadata_build.rs"]]
GUARDS = {'trillionnium/crates/trnm-mempool/build.rs': 'ee250ea2a81edb5c91381bda1e8f1e72ff661fddbbb4212683b6853b553470e6', 'trillionnium/crates/trnm-mempool/durable_build.rs': 'bc63756a34d1862cf753f7dc35c71e48ca301612e70a98429de2df840e68ada3', 'trillionnium/crates/trnm-mempool/typed_metadata_build.rs': '967e1fe508daa7ecdccf540d33c8728054952b30adcea1eb7a7b3e9a3d953b13'}
PRODUCTS = [['qos', 'trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.hex', 'trnm_mempool_qos_selfhost', 17390, 'ace3e82a8b553b340c131fdcbebed8165ec0d8730c21ede3fe46cfcf42b6a58e', 'trnm_mempool_qos_step_hia_v1', 'mempool_qos_step.o'], ['batch', 'trillionnium/crates/trnm-mempool/native/mempool_durable_batch_selfhost.hex', 'trnm_mempool_durable_batch_v1', 25122, '03f7dbdebc7a10b27063c5506239517b7f631af28629fb4e4ff30bdd4c8e2fe4', 'trnm_mempool_durable_batch_hia_v1', 'mempool_batch.o'], ['gc', 'trillionnium/crates/trnm-mempool/native/mempool_terminal_gc_selfhost.hex', 'trnm_mempool_terminal_gc_selfhost', 19168, 'ac4c2a64673a9f4cbef052cd62a7a23a845fa7b2c88bd7ad989fa47ca94aaa2d', 'trnm_mempool_terminal_gc_hia_v1', 'selfhost.o'], ['typed', 'trillionnium/crates/trnm-mempool/native/typed_metadata_v2_selfhost.hex', 'trnm_mempool_typed_phases_v2', 10302, '33ccc46c7d66171db69a9eba2aa23490ca11318a8eeba4cffa3b1445df15c2c5', 'trnm_mempool_typed_phase_hia_v2', 'typed_phase_v2.o']]


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def original():
    return load(NATIVE / "typed_metadata_v2_publish.py", "typed_phase_original_publish")


def epoch():
    return load(ROOT / "hia/tests/mempool_current_source_epoch_v3.py", "m05_source_epoch_v3")


def identities():
    p = original()
    return {name: p.identity(p.read(ROOT / name)) for name in roster()}


def roster():
    p = original()
    source = p.read(CRATE / "current_source_build_v3.rs").decode()
    blocks = re.findall(r"const SOURCES: &\[&str\] = &\[(.*?)\n    \];", source, re.S)
    if len(blocks) != 1:
        raise ValueError("Current M05 source roster ambiguity")
    names = re.findall(r'"([a-zA-Z0-9_./-]+)"', blocks[0])
    if names != sorted(set(names)) or len(names) != 110 or names != epoch().source_names(ROOT):
        raise ValueError("Current M05 source roster differs")
    return names


def delta_bytes():
    p = original()
    source_epoch = epoch()
    source_epoch.verify(ROOT)
    source_epoch.verify_cases(ROOT)
    if ALLOWED != source_epoch.relation(ROOT)["allowed_pairs"]:
        raise ValueError("M05 v3 exact pair relation differs")
    for path, expected in GUARDS.items():
        raw = p.read(ROOT / path)
        start = raw.index(b"mod selected {")
        if hashlib.sha256(raw[start:]).hexdigest() != expected:
            raise ValueError("Retained M05 guard body changed: " + path)
    changes = []
    for label, path, expected in LEGACY:
        raw = p.read(ROOT / path)
        if p.identity(raw)["sha256"] != expected:
            raise ValueError("Retained M05 manifest changed: " + path)
        for line in raw.decode().splitlines():
            if not line.startswith("source "):
                continue
            _, size, sha, name = line.split(" ", 3)
            now = p.identity(p.read(ROOT / name))
            if (int(size), sha) != (now["bytes"], now["sha256"]):
                changes.append((label, name, size, sha, str(now["bytes"]), now["sha256"]))
    if sorted([label, name] for label, name, *_ in changes) != ALLOWED:
        raise ValueError("Unadmitted current M05 source delta")
    return ("trnm-mempool-current-source-delta-v3\n" + "".join(
        f"delta {label} {oldsize} {oldsha} {newsize} {newsha} {name}\n"
        for label, name, oldsize, oldsha, newsize, newsha in sorted(changes))).encode()


def verify_sources():
    p = original()
    if p.read(NATIVE / "current_source_v3_delta.manifest") != delta_bytes():
        raise ValueError("Current M05 exact delta bytes differ")
    return identities()


def build(output, compiler):
    p = original()
    output = Path(output).absolute()
    compiler = Path(compiler).absolute()
    if output.resolve() != output or output.exists() or output.is_relative_to(ROOT):
        raise ValueError("Fresh external current M05 output required")
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    before = verify_sources()
    if p.identity(p.read(compiler))["sha256"] != COMPILER:
        raise ValueError("Current M05 compiler differs")
    output.mkdir(mode=0o700)
    sys.path.insert(0, str(ROOT))
    from hia.tools.toolchain import build_native
    from hia.platform.mempool_durable_batch_v1 import build as batch
    from hia.platform.mempool_terminal_gc_v1 import static_build as gc
    qos = load(ROOT / "hia/platform/mempool_qos_consumer_v1/consumer_publish.py", "m05_qos_original_publish")
    command_rows = []

    def run(argv):
        result = subprocess.run([str(x) for x in argv], cwd=ROOT, capture_output=True, timeout=120,
                                env=dict(os.environ, LC_ALL="C"))
        index = len(command_rows)
        p.put(output / f"command-{index}.stdout", result.stdout)
        p.put(output / f"command-{index}.stderr", result.stderr)
        command_rows.append({"argv": [str(x) for x in argv], "returncode": result.returncode,
            "stdout": p.identity(result.stdout), "stderr": p.identity(result.stderr)})
        if result.returncode:
            raise ValueError("Current M05 producer command failed")
        return result.stdout

    produced, emissions = {}, {}
    for label, source, symbol, member in [
        ("qos", "hia/src/mempool/lane_quota.hepta", PRODUCTS[0][5], PRODUCTS[0][6]),
        ("typed", "hia/src/mempool/typed_phases_v2.hepta", PRODUCTS[3][5], PRODUCTS[3][6]),
    ]:
        directory = output / label
        directory.mkdir()
        obj, renamed = directory / "original.o", directory / member
        emission, _ = build_native(ROOT / source, obj, byte_exports=("f0",), kind="object",
                                    backend="selfhost", compiler=compiler, compiler_sha256=COMPILER)
        if qos.names(obj) != [("T", "f0")]:
            raise ValueError("Current M05 object export/import roster differs")
        if label == "qos" and qos.ident(obj)[1] != qos.QUALIFIED_STEP_OBJECT_SHA:
            raise ValueError("Retained QoS original object changed")
        run(["objcopy", "--redefine-sym", "f0=" + symbol, obj, renamed])
        archive = directory / ("lib" + label + ".a")
        run(["ar", "rcsD", archive, renamed])
        if run(["ar", "t", archive]).decode().splitlines() != [member] or run(["ar", "p", archive, member]) != p.read(renamed):
            raise ValueError("Current M05 real archive members differ")
        produced[label], emissions[label] = archive, emission
    batch_archive, batch_receipt = batch.build(output / "batch", compiler=compiler)
    produced["batch"], emissions["batch"] = batch_archive, batch_receipt
    gc_receipt = gc.build(output / "gc", compiler=compiler)
    produced["gc"] = Path(gc_receipt["backends"]["selfhost"]["archive"]["path"])
    emissions["gc"] = gc_receipt
    rows = ["trnm-mempool-current-source-selfhost-v3", "compiler " + COMPILER]
    archives = {}
    for label, path, library, size, sha, symbol, member in PRODUCTS:
        rebuilt = p.read(produced[label])
        retained = bytes.fromhex(p.read(ROOT / path).decode())
        if p.identity(rebuilt) != {"bytes": size, "sha256": sha} or rebuilt != retained:
            raise ValueError("Current M05 rebuilt archive differs from retained machine: " + label)
        obj = run(["ar", "p", produced[label], member])
        obj_path = output / (label + "-inspected.o")
        p.put(obj_path, obj)
        if qos.names(obj_path) != [("T", symbol)]:
            raise ValueError("Current M05 public symbol differs")
        if b"There are no relocations" not in run(["readelf", "-rW", obj_path]):
            raise ValueError("Current M05 selfhost object has relocations")
        archives[label] = {"archive": p.identity(rebuilt), "object": p.identity(obj), "symbol": symbol, "member": member}
        rows.append(f"archive {label} {size} {sha}")
    if verify_sources() != before:
        raise ValueError("Current M05 source interval changed during emission")
    rows.extend(f"source {pin['bytes']} {pin['sha256']} {name}" for name, pin in before.items())
    p.put(NATIVE / "current_source_v3.manifest", ("\n".join(rows) + "\n").encode())
    receipt = {"schema": "trnm.mempool-current-source-publication.v3", "status": "EMITTED_NOT_EXECUTED",
        "sources": before, "delta_sha256": p.identity(delta_bytes())["sha256"],
        "archives": archives, "emissions": emissions, "commands": command_rows,
        "retained_guard_sha256": GUARDS, "source_epoch": epoch().verify(ROOT),
        "whole_mempool_native": False, "production_activation": False}
    p.put(output / "receipt.json", (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode())
    print(json.dumps({"status": receipt["status"], "sources": len(before), "finite_deltas": len(ALLOWED), "archives": archives}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-delta", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--compiler", type=Path)
    args = parser.parse_args()
    if args.prepare_delta:
        original().put(NATIVE / "current_source_v3_delta.manifest", delta_bytes())
    elif args.out and args.compiler:
        build(args.out, args.compiler)
    else:
        parser.error("select --prepare-delta or both --out and --compiler")
