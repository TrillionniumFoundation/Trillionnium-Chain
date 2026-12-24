"""Two-record indexed prefix routing measured against exact Rust State::apply."""
import hashlib
import os
from pathlib import Path
import struct
import tempfile
import tomllib
import unittest

from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_native_suffix_v2 import id_for
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import ROOT, STORE, PINS
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/src/service_settlement/generation_two_record_route_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_two_record_route_v2_reference.rs")
ORIGINAL = STORE / "src/native_generation_budget_v2.rs"
OUT = 66
WORK = 1264


def reference(output):
    raw = ORIGINAL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[ORIGINAL]:
        raise ValueError("Original Generation V2 source changed")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original Route replay needs pinned Rust")
    _, artifacts = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                     package="trnm-service-settlement", execute=execute)
    packages = {"borsh": None, "trnm_service_settlement": None, "sha2": "sha2@0.10.9"}
    libs = {}
    for name, exact in packages.items():
        [artifact] = [e for e in artifacts if e.get("reason") == "compiler-artifact"
                      and e["target"]["name"] == name and e["target"]["kind"] == ["lib"]
                      and not e["profile"]["test"] and (exact is None or e["package_id"].endswith(exact))]
        if name == "trnm_service_settlement" and (
                artifact["features"] != ["default"]
                or Path(artifact["manifest_path"]) != STORE / "Cargo.toml"
                or Path(artifact["target"]["src_path"]) != STORE / "src/lib.rs"):
            raise ValueError("Unexpected Settlement owner")
        [libs[name]] = [unlinked_path(f) for f in artifact["filenames"] if f.endswith(".rlib")]
    [sql] = [e for e in artifacts if e.get("reason") == "build-script-executed"
             and e["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sql["linked_paths"]
    if not native.startswith("native=") or sql["linked_libs"] != ["static=sqlite3"]:
        raise ValueError("Unexpected original SQLite link")
    native_path = unlinked_path(native[7:], directory=True)
    source = output / "route-oracle.rs"
    # Use exact closed byte ranges, as with the retained no-anchor reducer.
    first, last = raw.index(b"fn require("), raw.index(b"fn parse_hash(")
    prelude = b"""#![allow(dead_code)]
use borsh::{BorshDeserialize, BorshSerialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use trnm_service_settlement::{native_budget::{NativeBudgetAnchorV1, NativeBudgetErrorV1,
 NativeFundingOwnerV1, NativeFundingSourceV1, NativePaymentObservationV1, NativePaymentQueryV1},
 native_generation_budget_v2::{Hash, Result, PROFILE}};
"""
    source.write_bytes(prelude + raw[first:last] + REFERENCE.read_bytes())
    executable = output / "exact-route-oracle"
    args = [rustc, "--edition=2024", "-Dwarnings", "--crate-name", "original_route"]
    for name, lib in libs.items():
        args += ["--extern", f"{name}={lib}"]
    for directory in sorted({f.parent for f in libs.values()}):
        args += ["-L", f"dependency={directory}"]
    execute([*args, "-L", f"native={native_path}", source, "-o", executable], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != raw:
        raise ValueError("Original replay source changed during build")
    return executable


def change(raw, at, replacement):
    return raw[:at] + replacement + raw[at+len(replacement):]


def rebind(prepare, intent, bind):
    record = id_for(prepare[217:786])
    op = prepare[690:722]
    return prepare, change(intent, 1, record), change(change(bind, 1, record), 65, op)


def corpus(rows):
    a, i, b = (row[1] for row in rows[0][1])
    x, j, z = (row[1] for row in rows[1][1])
    x0, j0, z0 = x, j, z
    x, j, z = rebind(change(x, 690, b"X"*32), j, z)

    def frame(p=a, q=x, ia=i, ib=j, ba=b, bb=z):
        return struct.pack("<II", len(ba), len(bb)) + p + q + ia + ib + ba + bb

    repeated_job_id = z[:129] + b[129:]
    return [(frame(), 0), (frame(ia=j, ib=i, ba=z, bb=b), 0),
            (frame(p=x, q=a), 0), (frame(bb=repeated_job_id), 0),
            (frame(q=a), 2), (frame(q=change(x, 218, a[218:250])), 2),
            (frame(q=x0, ib=j0, bb=z0), 2),
            (frame(ia=change(i, 1, bytes(32))), 1),
            (frame(ib=i), 4), (frame(bb=b), 4),
            (frame(bb=change(z, 65, b[65:97])), 2),
            (frame(ba=change(b, 1, bytes(32))), 1)]


class GenerationTwoRecordRouteV2Tests(unittest.TestCase):
    def test_interleaved_native_indexed_order(self):
        with tempfile.TemporaryDirectory(prefix="m12-two-record-route-") as tmp:
            d = Path(tmp)
            cases = corpus(original(d))
            observations = execute([reference(d)], input=b"".join(
                struct.pack("<I", len(raw)) + raw for raw, _ in cases)).stdout
        parsed = []
        for _, expected_rc in cases:
            [status] = struct.unpack_from("<I", observations)
            self.assertEqual(status, expected_rc)
            size = OUT if status == 0 else 0
            parsed.append((status, observations[4:4+size]))
            observations = observations[4+size:]
        self.assertFalse(observations)
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                    SOURCE, byte_exports=("f0",), backend=backend) as module:
                sends = [("f0", [raw, b"o"*(OUT+4), b"w"*(WORK+6)]) for raw, _ in cases]
                for idx, (result, (_, args), (rc, body)) in enumerate(zip(
                        module.call_many(sends), sends, parsed, strict=True)):
                    got = result.require_returned()
                    self.assertEqual(got.value, rc, idx)
                    self.assertEqual(got.arguments[:2], [args[0], body+args[1][len(body):]], idx)
                    self.assertEqual(got.arguments[2][WORK:], b"w"*6, idx)
                raw = cases[0][0]
                for message, out, rc in ((raw[:-1], OUT, 101), (raw, OUT-1, 102)):
                    args = [message, bytes(out), bytes(WORK)]
                    got = module.call("f0", args).require_returned()
                    self.assertEqual((got.value, got.arguments), (rc, args))
