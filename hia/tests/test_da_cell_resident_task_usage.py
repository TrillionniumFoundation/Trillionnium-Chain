"""Compare native working-set accounting to actual resident task bytes under original owners."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import BUILD_INPUTS, ROOT, RUST_TREE, compile_original, run

SOURCE = ROOT / "hia/src/data_availability/cell_resident_task_usage.hepta"
PROBE = Path(__file__).with_name("rust_da_cell_resident_task_usage_probe.rs")
RESIDENCY = Path("trillionnium/crates/trnm-data-availability/src/cell/residency")
SET = RESIDENCY / "working_set.rs"
SELECTED = RESIDENCY / "selected_version_tests.rs"
PINS = {
    SET: "87c792177f847bf96359dd5dd9511b58e6c537fcfec344e6a336af07d7587ea8",
    SELECTED: "c5a10da16623bd916356f6fcf1253c3052f932dbfc235cf104bc46ce95eed72c",
}
OPEN = b"        let mut members = Vec::with_capacity(expected.len());"
CLOSE = b'''            stopped: AtomicBool::new(false),
        })
    }
}'''
OPEN_TEST = b"""        let observed = (|| {
""" + OPEN
CLOSE_TEST = b"""            stopped: AtomicBool::new(false),
        })
        })();
        #[cfg(test)]
        self.observe_original_hia_task_usage(expected, limits, &observed);
        observed
    }
}"""
COLD = b"    let mut pool = CellResidencyV1::new(limits()).unwrap();"
REOPEN = b'''    drop(first);
    drop(second);
    let mut first = CellAdoptionOwnerV1::open(
        &private.path().join("first.db"), &policy(&parent, 51), &first_choice,
    ).unwrap();
    let mut second = CellAdoptionOwnerV1::open(
        &private.path().join("second.db"), &policy(&parent, 52), &second_choice,
    ).unwrap();
    assert_eq!(first.snapshot().unwrap(), first_choice);
    assert_eq!(second.snapshot().unwrap(), second_choice);
'''


def digest(raw):
    return sha256(raw).hexdigest()


def overlay(root):
    git = ["git", "-C", ROOT]
    if run([*git, "rev-parse", "HEAD:trillionnium"]).stdout.decode().strip() != RUST_TREE:
        raise ValueError("retained Rust workspace differs")
    run([*git, "diff", "--quiet", "HEAD", "--", "trillionnium"])
    archive = run([*git, "archive", "--format=tar", RUST_TREE], timeout=45).stdout
    (root / "trillionnium").mkdir()
    with tarfile.open(fileobj=BytesIO(archive), mode="r:") as f:
        f.extractall(root / "trillionnium", filter="data")
    for name in BUILD_INPUTS:
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(run([*git, "show", "HEAD:" + name]).stdout)
    originals = {}
    for name, expected in PINS.items():
        original = (root / name).read_bytes()
        if original != (ROOT / name).read_bytes() or digest(original) != expected:
            raise ValueError(f"retained residency source differs: {name}")
        originals[name] = original
    old = originals[SET]
    if old.count(OPEN) != 1 or old.count(CLOSE) != 1:
        raise ValueError("retained accounting anchors differ")
    parent = old.replace(OPEN, OPEN_TEST).replace(CLOSE, CLOSE_TEST)
    if parent.replace(OPEN_TEST, OPEN).replace(CLOSE_TEST, CLOSE) != old:
        raise ValueError("more than private original observation overlay")
    selected = originals[SELECTED]
    test_start = selected.index(b"fn two_nodes_consume_different_actual_bytes_after_adopt_and_defer")
    test_end = selected.index(b"\n#[test]", test_start)
    cut = selected.index(COLD, test_start, test_end)
    cold = selected[:cut] + REOPEN + selected[cut:]
    if cold.replace(REOPEN, b"", 1) != selected:
        raise ValueError("original two-owner test changed apart from cold reopen")
    overlay_paths = {root / SET: parent + b"\n" + PROBE.read_bytes(), root / SELECTED: cold}
    for p, raw in overlay_paths.items():
        p.write_bytes(raw)
    return overlay_paths


def cases(binary, root, names):
    groups = []
    for suffix in names:
        name = "cell::residency::" + suffix
        raw = run([binary, "--exact", name, "--nocapture", "--test-threads=1"], cwd=root, timeout=50)
        if b"1 passed; 0 failed" not in raw.stdout or raw.stderr:
            raise ValueError(f"original residency test did not execute: {name}")
        rows = []
        for line in raw.stdout.splitlines():
            if b"HIA_CRU " not in line:
                continue
            status, usage_a, usage_b, usage_c, usage_d, data = line.split(b"HIA_CRU ", 1)[1].split()
            result = struct.pack("<QQQQ", *map(int, (usage_a, usage_b, usage_c, usage_d)))
            rows.append((bytes.fromhex(data.decode("ascii")), int(status), result))
        if not rows:
            raise ValueError(f"original residency test emitted no facts: {name}")
        groups.append(rows)
    return groups


class CellResidentTaskUsage(unittest.TestCase):
    def test_actual_cold_selected_task_and_allocation_accounting_both_stock(self):
        with tempfile.TemporaryDirectory(prefix="trnm-cru1-") as tmp:
            root = Path(tmp)
            files = overlay(root)
            binary = compile_original(root)
            original_binary = digest(binary.read_bytes())
            selected, dedup, refused = cases(binary, root, (
                "version::selected_tests::two_nodes_consume_different_actual_bytes_after_adopt_and_defer",
                "budget_task_tests::task_working_set_is_complete_deduplicated_and_runs_with_no_disk_or_peer",
                "budget_task_tests::task_working_set_enforces_all_aggregate_limits_and_nonzero_task_identity",
            ))
            self.assertEqual(digest(binary.read_bytes()), original_binary)
            self.assertTrue(all(path.read_bytes() == raw for path, raw in files.items()))
        self.assertGreaterEqual(len(selected), 3)
        self.assertTrue(all(code == 0 and struct.unpack("<QQQQ", raw)[3] == 2 for _, code, raw in selected))
        self.assertEqual({status for _, status, _ in refused}, {10, 11})
        [(valid, status, original_usage)] = dedup
        self.assertEqual(status, 0)
        self.assertEqual(struct.unpack("<QQQQ", original_usage)[1:], (6, 3, 2))
        self.assertGreater(len({raw for raw, _, _ in selected}), 1)
        out = b"\xac" * 41
        scratch = b"\xce" * 135
        checks = [(frame, out, scratch, st, usage + out[32:] if st == 0 else out)
                  for frame, st, usage in selected + dedup + refused]
        for frame in (valid[:-1], valid+b"x", b"CCC1"+valid[4:],
                      valid[:22]+b"\0"+valid[23:], valid[:22]+b"\x81"+valid[23:]):
            checks.append((frame, out, scratch, 256, out))
        for o, w in ((out[:31], scratch), (out, scratch[:127])):
            checks.append((valid, o, w, 102, o))
        # The second closure exceeds the references budget, but the first
        # original closure's byte exhaustion occurs before that later check.
        precedence = valid[:4] + struct.pack("<QQ", valid[20], 1) + valid[20:]
        checks.append((precedence, out, scratch, 11, out))
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                self.assertEqual(native.exports, frozenset({"f0"}))
                actuals = native.call_many([("f0", (f, o, w)) for f, o, w, _, _ in checks])
                for got, (frame, _, w, status, expected) in zip(actuals, checks, strict=True):
                    self.assertEqual(got.require_returned().value, status)
                    self.assertEqual(tuple(got.arguments[:2]), (frame, expected))
                    self.assertEqual(got.arguments[2][128:], w[128:])
        print(json.dumps({"frozen_rust_binary_sha256": original_binary,
                          "subsequent_actual_selected_admissions": len(selected),
                          "original_statuses": Counter(code for _, code, _ in selected+dedup+refused),
                          "native_cases_per_backend": len(checks)}, sort_keys=True), flush=True)
