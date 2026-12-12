"""Exact M15 numerical clock-window parity on externally observed typed stamps."""
from hashlib import sha256
from itertools import islice
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests import current_cell_reference as current_cell
from hia.tests.native_support import NativeModule
from hia.tests.test_m15_protected_owner_binding import ROOT, SRC, between, checked_original

SOURCE = ROOT / "hia/src/release_bundle/m15_clock_interval.hepta"
DRIVER = Path(__file__).with_name("rust_m15_clock_interval.rs")
TEST_PIN = "ce633d1014de52d8b5d8d0c0465630e8bee5d9deb09aea653ac8821c0c3bdea1"


def capture_original():
    frozen = checked_original()
    clock, frontier = frozen["clock_contract.rs"], frozen["frontier.rs"]
    original_tests = (SRC / "clock_contract_tests.rs").read_bytes()
    if sha256(original_tests).hexdigest() != TEST_PIN:
        raise ValueError("Frozen original M15 clock tests changed")
    constants = between(clock, b"const NS:", b"#[derive(Clone, Debug, Eq, PartialEq, Serialize")
    contract = between(clock, b"pub(super) struct Contract", b"impl Contract")
    stamp = between(clock, b"#[derive(Clone, Debug, Eq, PartialEq)]\nstruct Stamp", b"fn stamp(")
    # Join only pure upstream code. There is no stand-in for the real
    # clock syscall/read of identities, and no side effect is exercised.
    ticket = between(clock, b"pub(super) struct Ticket", b"    pub fn check_fresh(")
    checks = between(clock, b"    fn check_at(", b"#[cfg(test)]")
    window = between(frontier, b"impl Validity {", b"/// The production implementation")
    err = between(frontier, b"pub(super) fn invalid(", b"pub(super) fn hash(")
    both = between(original_tests, b"fn contract()", b"#[test]\nfn clock_contract_has_no_default")
    return (b"#![allow(dead_code, unused_imports)]\nuse std::io;\ntype Result<T>=io::Result<T>;\n"
            b"type Digest32=[u8;32];\n#[derive(Clone, Copy)]\nstruct Validity { not_before:u64, expires_at:u64 }\n"
            + window + err.replace(b"pub(super) ", b"") + constants + contract.replace(b"pub(super) ", b"")
            + stamp + ticket.replace(b"pub(super) ", b"") + checks
            + b"#[cfg(test)]\nmod original {use super::*;\n" + both + b"}\n" + DRIVER.read_bytes())


@current_cell.admitted
def run_original():
    source = capture_original()
    rustc = os.environ.get("TRNM_HIA_RUSTC", os.environ.get("RUSTC", "rustc"))
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]

    def run(cmd, limit=30):
        result = subprocess.run(cmd, capture_output=True, timeout=limit)
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace"))
        return result.stdout

    if run([rustc, "--version"]).decode().split()[:2] != ["rustc", pin]:
        raise ValueError("Original M15 clock arithmetic Rust version mismatch")
    with tempfile.TemporaryDirectory(prefix="trnm-m15-clock-original-") as temporary:
        folder = Path(temporary)
        model, historic, table = (folder / name for name in ("original.rs", "historic", "table"))
        model.write_bytes(source)
        compile_args = [rustc, "--edition=2021", "-C", "overflow-checks=on", model]
        run([*compile_args, "--test", "-o", historic])
        result = run([historic])
        if b"2 passed; 0 failed; 0 ignored" not in result:
            raise ValueError("Both original numerical clock tests must pass")
        run([*compile_args, "-o", table])
        rows = run([table])
        if model.read_bytes() != source or capture_original() != source:
            raise ValueError("Original M15 clock witness changed during execution")
        return rows


class M15ClockInterval(unittest.TestCase):
    def test_original_interval_and_error_ordering(self):
        raw = run_original()
        self.assertEqual(len(raw), 1500 * 162)
        probes = [(raw[i:i+161], raw[i+161]) for i in range(0, len(raw), 162)]
        self.assertEqual(set(code for _, code in probes), set(range(7)))
        self.assertEqual([code for _, code in probes[:13]],
                         [3, 0, 0, 0, 0, 0, 0, 5, 4, 2, 2, 2, 2])
        self.assertEqual([code for _, code in probes[-160:]], [5, 4] * 80)
        # Exact HIA-private frame, validated contract rate and mode are not
        # claims about Rust parse behavior or real process identity.
        good = probes[1][0]
        controls = [
            (good[:-1], 100), (good+b"\x00", 100), (b"Z"+good[1:], 100),
            (good[:4]+b"\x02"+good[5:], 100),
            (good[:5]+(999_999).to_bytes(4, "little")+good[9:], 100),
            (good[:5]+(2_000_001).to_bytes(4, "little")+good[9:], 100),
        ]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as module:
                self.assertEqual(module.receipt["chain_migration"]["backend"], backend)
                batch = iter(probes + controls)
                while cases := list(islice(batch, 96)):
                    calls = [(frame, b"untouched", b"unchanged") for frame, _ in cases]
                    results = module.call_many([("f0", x) for x in calls])
                    for hit, args, (_, want) in zip(results, calls, cases, strict=True):
                        hit.require_returned()
                        self.assertEqual((hit.value, hit.arguments), (want, list(args)))
                print(f"M15 clock window {backend}: {len(probes)} exact original rows "
                      f"+ {len(controls)} private ABI controls", flush=True)
