"""Native CAD1 choices versus frozen Rust and original durable Cell recovery."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

from hia.tests import current_cell_reference as current_cell
from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/data_availability/cell_adoption_transition.hepta"
RECEIPT = SOURCE.with_name("cell_adoption_receipt.hepta")
REPLAY = SOURCE.with_name("cell_adoption_replay_evidence.hepta")
RECEIPT_WORK = 132128
PROBE = Path(__file__).with_name("rust_da_cell_adoption_transition_probe.rs")
# Current dependency profile; the original DA owners remain unchanged.
RUST_TREE = current_cell.CURRENT_RUST_TREE
OWNER = Path("trillionnium/crates/trnm-data-availability/src/cell/adoption/store.rs")
ORIGINAL = "dcd93774d9ec68b730fb1cd120d5cc39a0a5a39006e73eae9e844f779a79e39c"
LOCK = Path("trillionnium/Cargo.lock")
BUILD_INPUTS = (
    "config/pon/work-profile-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-complete-version-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-dependency-closure-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-model-root-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-storage-owner-vectors-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-version-content-v2.json",
    "formal/pon-nakamoto-v1/vectors/cell-version-retention-v3.json",
    "formal/pon-nakamoto-v1/vectors/cell-discovery-epoch-v3.json",
    "tests/fixtures/cell-content-graph-v3/vectors.json",
)
HOOKS = ((1, b"        let selected = transition(&decision, &audit.catalog, &audit.selected_history)?;"),
         (2, b"        let selected = transition(&decision, &catalog, &history)?;"))
RECEIPT_HOOKS = (
    (1, b"        let receipt = CellAdoptionReceiptV1::new(decision, selected, evidence_set)?;",
        b"        let receipt = native_receipt_observe(1, decision, selected, &evidence, evidence_set)?;"),
    (2, b"        let receipt = CellAdoptionReceiptV1::new(decision, selected, evidence_commitment)?;",
        b"        let receipt = native_receipt_observe(2, decision, selected, &evidence, evidence_commitment)?;"),
)
EVIDENCE_ANCHOR = b"        check_evidence(&evidence, &candidate.observations)?;"
EVIDENCE_HOOK = (
    b"        #[cfg(not(test))]\n" + EVIDENCE_ANCHOR + b"\n        #[cfg(test)]\n"
    b"        native_replay_evidence(1, &evidence, &candidate.observations)?;"
)
INCLUDE = b'\n#[cfg(test)]\ninclude!("cad1_test_probe.rs");\n'


def run(args, *, cwd=ROOT, env=None, timeout=30):
    p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=timeout)
    if p.returncode:
        raise ValueError((p.stdout + p.stderr).decode(errors="replace")[-20000:])
    return p


def digest(raw):
    return sha256(raw).hexdigest()


def prepare(root):
    git = ["git", "-C", ROOT]
    if run([*git, "rev-parse", "HEAD:trillionnium"]).stdout.decode().strip() != RUST_TREE:
        raise ValueError("retained Rust workspace differs")
    run([*git, "diff", "--quiet", "HEAD", "--", "trillionnium"])
    archive = run([*git, "archive", "--format=tar", RUST_TREE], timeout=45).stdout
    (root / "trillionnium").mkdir()
    with tarfile.open(fileobj=BytesIO(archive), mode="r:") as view:
        view.extractall(root / "trillionnium", filter="data")
    for name in BUILD_INPUTS:
        out = root / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(run([*git, "show", "HEAD:" + name]).stdout)
    original = (root / OWNER).read_bytes()
    if digest(original) != ORIGINAL or original != (ROOT / OWNER).read_bytes():
        raise ValueError("frozen adoption owner differs")
    overlay = original
    substitutions = []
    for stage, before in HOOKS:
        after = (b"        #[cfg(not(test))]\n" + before + b"\n        #[cfg(test)]\n"
                 + before.replace(b"transition(", b"native_adoption_observe(" + str(stage).encode() + b", ", 1))
        if overlay.count(before) != 1:
            raise ValueError("original adoption transition call site changed")
        overlay = overlay.replace(before, after)
        substitutions.append((after, before))
    for _, before, observed in RECEIPT_HOOKS:
        after = b"        #[cfg(not(test))]\n" + before + b"\n        #[cfg(test)]\n" + observed
        if overlay.count(before) != 1:
            raise ValueError("original adoption receipt call site changed")
        overlay = overlay.replace(before, after)
        substitutions.append((after, before))
    if overlay.count(EVIDENCE_ANCHOR) != 1:
        raise ValueError("original held adoption evidence check changed")
    overlay = overlay.replace(EVIDENCE_ANCHOR, EVIDENCE_HOOK)
    substitutions.append((EVIDENCE_HOOK, EVIDENCE_ANCHOR))
    overlay += INCLUDE
    restored = overlay.removesuffix(INCLUDE)
    for after, before in substitutions:
        restored = restored.replace(after, before)
    if restored != original or (root / LOCK).read_bytes() != (ROOT / LOCK).read_bytes():
        raise ValueError("more than test-only retained owner instrumentation")
    (root / OWNER).write_bytes(overlay)
    leaf = (root / OWNER).with_name("cad1_test_probe.rs")
    leaf.write_bytes(PROBE.read_bytes())
    return overlay, leaf


@current_cell.admitted
def compile_original(root):
    supplied = os.environ.get("TRNM_HIA_RUSTC", os.environ.get("RUSTC", "rustc"))
    pin = run([supplied, "--version"]).stdout
    sysroot = Path(run([supplied, "--print", "sysroot"]).stdout.decode().strip()).resolve()
    rustc, cargo = sysroot / "bin/rustc", sysroot / "bin/cargo"
    if (not pin.startswith(b"rustc 1.95.0 (59807616e ")
            or run([rustc, "--version"]).stdout != pin
            or run([cargo, "--version"]).stdout.split()[:2] != [b"cargo", b"1.95.0"]):
        raise ValueError("frozen Rust/Cargo pair required")
    build = subprocess.run([cargo, "test", "--locked", "--offline", "--lib", "--no-run",
                 "-p", "trnm-data-availability", "--manifest-path", root / "trillionnium/Cargo.toml",
                 "--target-dir", root / "target", "--message-format=json"],
                cwd=root,
                env={**os.environ, "RUSTC": str(rustc), "CARGO_BUILD_JOBS": "2",
                     "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0",
                     "LD_LIBRARY_PATH": str(sysroot / "lib")},
                capture_output=True, timeout=240)
    events = [json.loads(line) for line in build.stdout.splitlines()]
    if build.returncode:
        diagnostic = "\n".join((row["message"].get("rendered") or row["message"]["message"])
                               for row in events if row.get("reason") == "compiler-message")
        raise ValueError(build.stderr.decode(errors="replace") + "\n" + diagnostic)
    [artifact] = [row for row in events if row.get("reason") == "compiler-artifact"
                  and row["profile"]["test"] and row["target"]["name"] == "trnm_data_availability"]
    declared = root / "trillionnium/crates/trnm-data-availability/src/lib.rs"
    binary = Path(artifact["executable"])
    if (events[-1] != {"reason": "build-finished", "success": True} or artifact["fresh"]
            or artifact["features"] != ["default"] or declared != Path(artifact["target"]["src_path"])
            or not binary.resolve(strict=True).is_relative_to(root / "target")):
        raise ValueError("unexpected original adoption Cargo artifact")
    return binary


class CellAdoptionTransition(unittest.TestCase):
    def test_actual_original_transition_and_durable_choice_recovery_both_stock(self):
        with tempfile.TemporaryDirectory(prefix="trnm-cad1-") as tmp:
            root = Path(tmp)
            overlay, leaf = prepare(root)
            binary = compile_original(root)
            binary_digest = digest(binary.read_bytes())
            observations = []
            receipts = []
            replay_evidence = []
            for name in ("cell::adoption::store::native_adoption_transition_original_relations",
                         "cell::adoption::tests::all_four_actions_rollback_with_a_new_revision_and_exact_cold_readback",
                         "cell::adoption::tests::lost_reply_reconciles_the_original_request_and_precommit_cut_rolls_back"):
                observed = run([binary, "--exact", name, "--nocapture", "--test-threads=1"],
                               cwd=root, timeout=50)
                self.assertIn(b"1 passed; 0 failed", observed.stdout)
                self.assertFalse(observed.stderr)
                rows = []
                receipt_rows = []
                for line in observed.stdout.splitlines():
                    if b"HIA_ADOPTION_TRANSITION " in line:
                        phase, status, data = line.split(b"HIA_ADOPTION_TRANSITION ", 1)[1].split()
                        frame = bytes.fromhex(data.decode("ascii"))
                        self.assertEqual((len(frame), frame[:4]), (201, b"CAD1"))
                        rows.append((int(phase), int(status), frame))
                    if b"HIA_ADOPTION_RECEIPT " in line:
                        phase, frame, output = line.split(b"HIA_ADOPTION_RECEIPT ", 1)[1].split()
                        receipt_rows.append((int(phase), bytes.fromhex(frame.decode("ascii")),
                                             bytes.fromhex(output.decode("ascii"))))
                    if b"HIA_ADOPTION_REPLAY_EVIDENCE " in line:
                        phase, code, raw = line.split(b"HIA_ADOPTION_REPLAY_EVIDENCE ", 1)[1].split()
                        replay_evidence.append((int(phase), int(code), bytes.fromhex(raw.decode("ascii"))))
                self.assertTrue(rows, name)
                observations.append(rows)
                self.assertTrue(receipt_rows, name)
                receipts.extend(receipt_rows)
            self.assertEqual((root / OWNER).read_bytes(), overlay)
            self.assertEqual(leaf.read_bytes(), PROBE.read_bytes())
            self.assertEqual(digest(binary.read_bytes()), binary_digest)
        pure, cold, cas = observations
        self.assertEqual(len(pure), 256)
        self.assertEqual(set(phase for phase, _, _ in pure), {0})
        self.assertEqual(set(code for _, code, _ in pure), {0, 1, 2, 10, 11, 12, 13, 14, 15})
        self.assertEqual(set(phase for phase, _, _ in cold), {1, 2})
        self.assertEqual({wire[4] for phase, code, wire in cold if phase == 1 and code < 3}, {1, 2, 3, 4})
        self.assertEqual({phase for phase, _, _ in cas}, {1, 2})
        rows = [(wire, code) for result in observations for _, code, wire in result]
        base = rows[0][0]
        rows += [(body, 256) for body in (base[:200], base + b"\0", b"BAD!" + base[4:])]
        for idx, invalid in [(4, 0), (4, 5), *((i, 2) for i in range(5, 9))]:
            rows.append((base[:idx] + bytes([invalid]) + base[idx + 1:], 256))
        suffix = b"CAD1 output unchanged"
        guard = b"CAD1 scratch unchanged"
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                self.assertEqual(native.exports, frozenset({"f0"}))
                for start in range(0, len(rows), 64):
                    cases = rows[start:start + 64]
                    native_rows = native.call_many([("f0", (wire, suffix, guard))
                                                   for wire, _ in cases])
                    for actual, (wire, code) in zip(native_rows, cases, strict=True):
                        self.assertEqual(actual.require_returned().value, code)
                        self.assertEqual(tuple(actual.arguments), (wire, suffix, guard))
        raw_digest = digest(b"".join(bytes((phase, code)) + row
                                    for runs in observations for phase, code, row in runs))
        print(json.dumps({"rust_owner_sha256": ORIGINAL, "rust_test_sha256": binary_digest,
                          "phase_counts": Counter(phase for run in observations for phase, _, _ in run),
                          "native_cases_per_backend": len(rows), "roster_sha256": raw_digest},
                         sort_keys=True), flush=True)

        self.compare_receipts(receipts)
        self.compare_replay_evidence(replay_evidence)

    def compare_replay_evidence(self, evidence):
        private = [(frame, code) for phase, code, frame in evidence if phase == 0]
        cold = [(frame, code) for phase, code, frame in evidence if phase == 1]
        self.assertEqual(len(private), 11)
        self.assertEqual({code for _, code in private}, {0, 10, 11})
        self.assertGreater(len(cold), 4)
        self.assertEqual({code for _, code in cold}, {0})
        self.assertGreater(len({frame for frame, _ in cold}), 1)
        raw = cold[0][0]
        controls = [(raw[:-1], 256), (raw+b"!", 256), (b"BAD!"+raw[4:],256)]
        suffix, scratch = b"RAE1 output sentinel", b"RAE1 scratch sentinel"
        for backend in ("direct", "selfhost"):
            with NativeModule(REPLAY, byte_exports=("f0",), backend=backend) as native:
                for frame, code in private + cold + controls:
                    got=native.call("f0",(frame,suffix,scratch)).require_returned()
                    self.assertEqual((got.abi_status,got.value), (0,code))
                    self.assertEqual(tuple(got.arguments),(frame,suffix,scratch))
        print(json.dumps({"adoption_replay_actual_audit_checks_per_stock":len(cold),
                          "adoption_replay_original_helper_controls_per_stock":len(private),
                          "adoption_replay_native_framing_controls_per_stock":len(controls),
                          "adoption_replay_same_acquired_roster_sha256":digest(
                              b"".join(bytes((phase,code))+raw for phase,code,raw in evidence))},
                         sort_keys=True),flush=True)

    def compare_receipts(self, receipts):
        phases = Counter(phase for phase, _, _ in receipts)
        self.assertEqual(phases[0], 8)
        self.assertGreater(phases[1], 0)
        self.assertGreater(phases[2], 0)
        self.assertEqual({wire[6] for phase, wire, _ in receipts if phase == 0}, {1, 16})
        self.assertEqual({len(expected) for _, _, expected in receipts}, {205, 269})
        self.assertEqual({wire[7] for _, wire, _ in receipts}, {0, 1})
        actual_live = {wire for phase, wire, _ in receipts if phase == 1}
        self.assertTrue({wire for phase, wire, _ in receipts if phase == 2} & actual_live)
        work = b"\x93" * RECEIPT_WORK
        canary = b"\xaa" * 276
        calls = [(wire, canary, work, 0, expected + canary[len(expected):])
                 for _, wire, expected in receipts]
        _, full, expected = max(receipts, key=lambda row: len(row[1]))
        self.assertEqual(len(full), 1468)
        self.assertEqual(len(expected), 269)
        def mutate(raw, at, value):
            return raw[:at] + value + raw[at+len(value):]
        for raw in (
            full[:-1], full + b"!", b"BAD!" + full[4:],
            mutate(full, 4, (371).to_bytes(2, "big")),
            mutate(full, 6, b"\0"), mutate(full, 6, b"\x11"),
            mutate(full, 7, b"\2"), mutate(full, 8, b"BAD!"),
            mutate(full, 44, b"\0\0"), mutate(full, 46, b"BAD!"),
            mutate(full, 122, b"\0"), mutate(full, 251, b"\x05"),
        ):
            calls.append((raw, canary, work, 256, canary))
        calls.append((mutate(full, 114, b"\xff" * 8), canary, work, 257, canary))
        for out, scratch in ((canary[:268], work), (canary, work[:-1])):
            calls.append((full, out, scratch, 102, out))
        for backend in ("direct", "selfhost"):
            with NativeModule(RECEIPT, byte_exports=("f0",), backend=backend) as native:
                # Direct exports the existing SHA-512 rotate support entry.
                exports = {"f0", "sha512_rotr64"} if backend == "direct" else {"f0"}
                self.assertEqual(native.exports, frozenset(exports))
                for start in range(0, len(calls), 8):
                    batch = calls[start:start + 8]
                    results = native.call_many([("f0", (raw, out, scratch))
                                                for raw, out, scratch, _, _ in batch])
                    for actual, (raw, _, scratch, status, expected_out) in zip(results, batch, strict=True):
                        self.assertEqual(actual.require_returned().value, status)
                        self.assertEqual(tuple(actual.arguments[:2]), (raw, expected_out))
                        if status != 0:
                            self.assertEqual(actual.arguments[2], scratch)
        receipt_digest = digest(b"".join(bytes([phase]) + raw + output for phase, raw, output in receipts))
        print(json.dumps({"receipt_native_cases_per_backend": len(calls),
                          "receipt_phase_counts": phases,
                          "receipt_roster_sha256": receipt_digest}, sort_keys=True), flush=True)
