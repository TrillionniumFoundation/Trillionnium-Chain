"""Native metadata/head gates vs exact original load on disposable SQLite files."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import tempfile
import tomllib
import unittest

from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path
from hia.tests.test_settlement_generation_event_root_v2 import original as actual_journals
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import ROOT, STORE, PINS
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_journal_boundary_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_journal_boundary_v2_reference.rs")
ORIGINAL = STORE / "src/native_generation_budget_v2.rs"
CONFIG = bytes([1])*32 + bytes([2])*32 + bytes([3])*32 + struct.pack("<I", 16)


def build_original(output):
    source_bytes = ORIGINAL.read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != PINS[ORIGINAL]:
        raise ValueError("Generation V2 loader source changed")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    toolchain = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != toolchain:
        raise ValueError("Original loader requires pinned Rust")
    _, records = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                     package="trnm-service-settlement", execute=execute)
    wanted = {"borsh": None, "trnm_service_settlement": None, "rusqlite": None, "sha2": "sha2@0.10.9"}
    libs = {}
    for name, package in wanted.items():
        [row] = [r for r in records if r.get("reason") == "compiler-artifact"
                 and r["target"]["name"] == name and r["target"]["kind"] == ["lib"]
                 and not r["profile"]["test"] and (package is None or r["package_id"].endswith(package))]
        [libs[name]] = [unlinked_path(p) for p in row["filenames"] if p.endswith(".rlib")]
    [sqlite] = [e for e in records if e.get("reason") == "build-script-executed"
                and e["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sqlite["linked_paths"]
    if sqlite["linked_libs"] != ["static=sqlite3"] or not native.startswith("native="):
        raise ValueError("Original bundled SQLite artifact was not selected")
    prelude = b"""#![allow(dead_code)]
use borsh::{BorshDeserialize, BorshSerialize};
use rusqlite::{Connection, OptionalExtension};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use trnm_service_settlement::{native_budget::{NativeBudgetAnchorV1, NativeBudgetErrorV1,
 NativeFundingOwnerV1, NativeFundingSourceV1, NativePaymentObservationV1, NativePaymentQueryV1},
 native_generation_budget_v2::{Hash, Result, NAMESPACE, PROFILE}};
"""
    declarations = source_bytes[source_bytes.index(b"const APP:"):source_bytes.index(b"fn parse_hash(")]
    loader = source_bytes[source_bytes.index(b"fn event_root("):source_bytes.index(b"impl NativeGenerationStoreV2 {")]
    path = output / "original-journal-loader.rs"
    path.write_bytes(prelude + declarations + loader + REFERENCE.read_bytes())
    result = output / "original-journal-loader"
    args = [rustc, "--edition=2024", "-Dwarnings"]
    for name, lib in libs.items():
        args.extend(["--extern", f"{name}={lib}"])
    for directory in sorted({p.parent for p in libs.values()}):
        args.extend(["-L", f"dependency={directory}"])
    execute([*args, "-L", native, path, "-o", result], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != source_bytes:
        raise ValueError("Original journal source changed during build")
    return result


def frame(expected, observed, cfg, count, root):
    def observed_bytes(body, width):
        present = type(body) is bytes and len(body) == width
        return bytes([present]) + (body if present else bytes(width))
    return (b"\0" + expected + observed_bytes(observed, 32) + CONFIG + observed_bytes(cfg, 100)
            + struct.pack("<Q", count) + observed_bytes(root, 32))


def seal(metadata, count, root):
    return b"\1" + metadata[:8] + struct.pack("<Q", count) + metadata[8:40] + root


def snapshot(path, expected):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        row = db.execute("SELECT journal,configuration,sequence,root FROM native_generation_meta_v2").fetchone()
    return frame(expected, *row)


class GenerationJournalBoundaryTests(unittest.TestCase):
    def test_actual_original_read_only_load_and_native_boundaries(self):
        with tempfile.TemporaryDirectory(prefix="m12-journal-boundary-") as temp:
            directory = Path(temp)
            real = actual_journals(directory)
            cleanup_rows = []
            probes = [(directory/f"events-{i}.sqlite", identity, 0, count, rows[-1][2])
                      for i, (identity, rows, _, _) in enumerate(real, 1) for count in (len(rows),)]
            first, identity, _, count, real_root = probes[0]
            wrong_id = bytes(x ^ 1 for x in identity)
            probes.append((first, wrong_id, 1, count, real_root))
            for index, (column, value, code, relaxed) in enumerate((
                    ("journal", wrong_id, 1, False), ("journal", b"short", 1, True),
                    ("root", b"short", 2, True), ("configuration", b"bad", 3, False),
                    ("sequence", 193, 3, False), ("sequence", count + 1, 4, False),
                    ("root", bytes(x ^ 1 for x in real_root), 4, False))):
                path = directory/f"control-{index}.sqlite"
                shutil.copyfile(first, path)
                with closing(sqlite3.connect(path)) as db:
                    if relaxed:
                        db.execute("PRAGMA ignore_check_constraints=ON")
                    db.execute(f"UPDATE native_generation_meta_v2 SET {column}=?", (value,))
                    db.commit()
                probes.append((path, identity, code, count, real_root))
            current = hashlib.sha256(first.read_bytes()).digest()
            original = build_original(directory)
            args = [str(original)]
            for path, wanted, *_ in probes:
                args += [str(path), wanted.hex()]
            actual = execute(args).stdout
            for path, wanted, code, expected_count, expected_root in probes:
                self.assertEqual(int.from_bytes(actual[:4], "little"), code)
                if code == 0:
                    self.assertEqual(actual[4:44], struct.pack("<Q", expected_count) + expected_root)
                actual = actual[44 if code == 0 else 4:]
                cleanup_rows.append((snapshot(path, wanted), code, expected_count, expected_root))
            self.assertFalse(actual)
            self.assertEqual(hashlib.sha256(first.read_bytes()).digest(), current)
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as module:
                for raw, code, count, expected in cleanup_rows:
                    first_args = [raw, b"x"*76, b"w"]
                    got = module.call("f0", first_args).require_returned()
                    meta_code = code if code in (1, 2, 3) else 0
                    self.assertEqual(got.value, meta_code)
                    if meta_code:
                        self.assertEqual(got.arguments, first_args)
                        continue
                    meta = raw[267:275] + raw[276:308] + raw[34:66]
                    self.assertEqual(got.arguments, [raw, meta + b"xxxx", b"w"])
                    final = seal(got.arguments[1], count, expected)
                    second = module.call("f0", [final, b"x"*44, b"w"]).require_returned()
                    self.assertEqual(second.value, code)
                    self.assertEqual(second.arguments, [
                        final, b"x"*44 if code else struct.pack("<Q", count) + expected + b"xxxx", b"w"])

    def test_local_framing_and_empty_head(self):
        meta = frame(bytes(32), bytes(32), CONFIG, 0, bytes(32))
        good = seal(bytes(72), 0, bytes(32))
        cases = [(meta[:-1], 72, 101), (meta[:33]+b"\2"+meta[34:], 72, 101),
                 (meta, 71, 102), (good[:-1], 40, 101), (good, 39, 102), (good, 40, 0)]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as module:
                for raw, capacity, status in cases:
                    args = [raw, b"x"*capacity, b"unused"]
                    got = module.call("f0", args).require_returned()
                    self.assertEqual((got.value, got.arguments),
                                     (status, args if status else [raw, bytes(40), b"unused"]))
