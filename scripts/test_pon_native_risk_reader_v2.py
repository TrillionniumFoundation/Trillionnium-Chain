"""Actual PNRL1 file-reader controls using synthetic local parser frames only."""
from __future__ import annotations
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SOURCE = Path(os.environ.get("PON_RISK_TEST_SOURCE", str(Path(__file__).resolve().parents[1]))).absolute()
sys.path.insert(0, str(SOURCE / "formal/pon-nakamoto-v1"))
import native_risk_ledger as legacy
LEGACY_SNAPSHOT = legacy._read_snapshot
sys.path.insert(0, str(SOURCE / "scripts"))
import pon_native_risk_reader_v2 as risk
from native_execution_certificate import CertificateError


def frame_bytes():
    payload = {"sequence": 0, "previous_hash": "00" * 32,
               "payload": {"kind": "file_boundary_fixture"}}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return risk.MAGIC + len(raw).to_bytes(4, "big") + raw + hashlib.sha256(risk.DOMAIN + raw).digest()


def race_child(kind, path):
    path = Path(path)
    data = path.read_bytes()
    original_io_open, original_os_open = io.open, os.open
    swapped = False

    def swap():
        nonlocal swapped
        if swapped:
            return
        swapped = True
        prior = path.with_name("prior.pnrl1")
        path.rename(prior)
        if kind == "fifo":
            os.mkfifo(path)
        elif kind == "symlink":
            path.symlink_to(prior.name)
        elif kind == "regular":
            path.write_bytes(data)
        elif kind == "growth":
            path.write_bytes(data + b"x")
        elif kind == "shrink":
            path.write_bytes(data[:-1])
        else:
            raise AssertionError(kind)

    def io_open(file, *args, **kwargs):
        if not isinstance(file, int) and Path(file) == path:
            swap()
        return original_io_open(file, *args, **kwargs)

    def os_open(file, *args, **kwargs):
        if not isinstance(file, int) and (os.fspath(file) == path.name or Path(file) == path):
            swap()
        return original_os_open(file, *args, **kwargs)

    try:
        with mock.patch.object(io, "open", side_effect=io_open), mock.patch.object(os, "open", side_effect=os_open):
            risk._read_snapshot(path)
        result = {"outcome": "accepted", "swapped": swapped}
    except CertificateError as error:
        result = {"outcome": "refused", "reason": str(error), "swapped": swapped}
    print(json.dumps(result), flush=True)


class RiskReaderFileTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="pon-risk-reader-files-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.path = self.directory / "risk.pnrl1"
        self.path.write_bytes(frame_bytes())

    def test_valid_snapshot_exact_digest(self):
        frames, digest = risk._read_snapshot(self.path)
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0]["payload"], {"kind": "file_boundary_fixture"})
        self.assertEqual(digest, hashlib.sha256(self.path.read_bytes()).hexdigest())

    def test_leaf_symlink_refused(self):
        alias = self.directory / "alias.pnrl1"
        alias.symlink_to(self.path.name)
        with self.assertRaises(CertificateError):
            risk._read_snapshot(alias)

    def test_hardlink_refused(self):
        os.link(self.path, self.directory / "alias.pnrl1")
        with self.assertRaises(CertificateError):
            risk._read_snapshot(self.path)

    def test_symlink_ancestor_refused(self):
        real = self.directory / "real"
        real.mkdir()
        self.path.rename(real / self.path.name)
        alias = self.directory / "alias"
        alias.symlink_to(real.name, target_is_directory=True)
        with self.assertRaises(CertificateError):
            risk._read_snapshot(alias / self.path.name)

    def test_initial_fifo_refused(self):
        self.path.unlink()
        os.mkfifo(self.path)
        with self.assertRaises(CertificateError):
            risk._read_snapshot(self.path)

    def test_oversize_snapshot_refused(self):
        with self.path.open("r+b") as output:
            output.truncate(risk.MAX_BYTES + 1)
        with self.assertRaises(CertificateError):
            risk._read_snapshot(self.path)

    def race(self, kind):
        try:
            result = subprocess.run([sys.executable, str(Path(__file__).absolute()),
                                     "--race", kind, str(self.path)],
                                    capture_output=True, text=True, timeout=2, check=True)
        except subprocess.TimeoutExpired:
            return {"outcome": "timeout", "timeout_seconds": 2}
        return json.loads(result.stdout)

    def test_fifo_replacement_at_open_no_blocking(self):
        result = self.race("fifo")
        self.assertEqual(result["outcome"], "refused", result)
        self.assertTrue(result["swapped"])

    def test_symlink_replacement_at_open_refused(self):
        result = self.race("symlink")
        self.assertEqual(result["outcome"], "refused", result)
        self.assertTrue(result["swapped"])

    def test_identical_bytes_in_replaced_inode_refused(self):
        result = self.race("regular")
        self.assertEqual(result["outcome"], "refused", result)
        self.assertTrue(result["swapped"])

    def test_growth_during_open_refused(self):
        self.assertEqual(self.race("growth")["outcome"], "refused")

    def test_shrink_during_open_refused(self):
        self.assertEqual(self.race("shrink")["outcome"], "refused")

    def test_run_byte_limit_precedes_json_parser(self):
        path = self.directory / "run.json"
        with path.open("wb") as output:
            output.truncate(risk.MAX_BYTES + 1)
        with mock.patch.object(risk, "strict_json", side_effect=AssertionError("oversized file reached JSON parser")):
            with self.assertRaises(CertificateError):
                risk.read_run(path)

    def test_run_symlink_refused_before_json_parser(self):
        path = self.directory / "run.json"
        path.write_text("{}")
        alias = self.directory / "alias.json"
        alias.symlink_to(path.name)
        with mock.patch.object(risk, "strict_json", side_effect=AssertionError("symlink reached JSON parser")):
            with self.assertRaises(CertificateError):
                risk.read_run(alias)

    def test_valid_run_reaches_original_semantic_check(self):
        path = self.directory / "run.json"
        path.write_text("{}")
        with self.assertRaisesRegex(CertificateError, "R_RUN_SCHEMA"):
            risk.read_run(path)


class VersionedIsolationTests(unittest.TestCase):
    def test_legacy_module_and_function_unchanged(self):
        self.assertIs(sys.modules["native_risk_ledger"], legacy)
        self.assertIs(legacy._read_snapshot, LEGACY_SNAPSHOT)
        self.assertIsNot(risk._business, legacy)
        self.assertNotIn(risk._business, sys.modules.values())

    def test_source_pin_mismatch_refuses(self):
        import shutil
        with tempfile.TemporaryDirectory(prefix="pon-risk-v2-pins-") as temporary:
            root = Path(temporary).resolve()
            for relative in risk.SOURCE_PINS:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SOURCE / relative, path)
            path = root / "formal/pon-nakamoto-v1/native_risk_ledger.py"
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "R_V2_SOURCE_PIN"):
                risk.verify_sources(root)

    def test_call_arguments_and_return_identity_preserved(self):
        expected = {"unchanged_business_result": True}
        bank_pin, native_pin = {"bank_id": "test"}, {"journal_id": "test"}
        with mock.patch.object(risk._business, "read_risk_ledger", return_value=expected) as call:
            result = risk.read_risk_ledger(Path("bank"), Path("native"), bank_pin, native_pin)
            self.assertIs(result, expected)
            call.assert_called_once_with(Path("bank"), Path("native"), expected_checkpoint=bank_pin,
                                         expected_native_checkpoint=native_pin)

    def test_manifest_forwards_pins_and_keeps_status_predicate(self):
        with tempfile.TemporaryDirectory(prefix="pon-risk-v2-run-") as temporary:
            root = Path(temporary).resolve()
            path = root / "run.json"
            manifest = {"schema": "pon-native-risk-ledger-run-v1",
                        "actual_probability_law_authenticated": False,
                        "native_conditional_risk_certified": False,
                        "global_failure_probability": None,
                        "bank_directory": "bank", "native_directory": "native",
                        "bank_checkpoint": {"bank_id": "test"},
                        "native_checkpoint": {"journal_id": "test"},
                        "final_status": {"spent_units": 36, "starts_registered": 8}}
            path.write_text(json.dumps(manifest))
            expected = {"spent_units": 36, "starts_registered": 8}
            with mock.patch.object(risk._business, "read_risk_ledger", return_value=expected) as call:
                self.assertIs(risk.read_run(path), expected)
                call.assert_called_once_with(root / "bank", root / "native",
                                             expected_checkpoint=manifest["bank_checkpoint"],
                                             expected_native_checkpoint=manifest["native_checkpoint"])
            with mock.patch.object(risk._business, "read_risk_ledger",
                                   return_value={"spent_units": 35, "starts_registered": 8}):
                with self.assertRaisesRegex(CertificateError, "R_RUN_STATUS"):
                    risk.read_run(path)

    def test_cli_refusal_creates_no_report(self):
        with tempfile.TemporaryDirectory(prefix="pon-risk-v2-cli-") as temporary:
            root = Path(temporary).resolve()
            path, out = root / "run.json", root / "report.json"
            path.write_text("{}")
            result = subprocess.run([sys.executable, str(SOURCE / "scripts/pon_native_risk_reader_v2.py"),
                                     "--run", str(path), "--output", str(out)],
                                    capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(json.loads(result.stdout)["check"], "REFUSED")
            self.assertFalse(out.exists())

    def test_versioned_envelope_keeps_historical_cli_flag_false(self):
        expected = {"global_failure_probability": None}
        with mock.patch.object(risk, "read_run", return_value=expected):
            result = risk.inspect_run(Path("run.json"))
        self.assertEqual(result["schema"], "pon-native-risk-reader-v2")
        self.assertIs(result["risk_ledger"], expected)
        self.assertIs(result["historical_cli_modified"], False)
        self.assertEqual(result["qualification"], "HOLD_NO_GO")


class RunManifestBindingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="pon-risk-run-binding-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.path = self.root / "run.json"
        self.manifest = {"schema": "pon-native-risk-ledger-run-v1",
                         "actual_probability_law_authenticated": False,
                         "native_conditional_risk_certified": False,
                         "global_failure_probability": None,
                         "bank_directory": "bank", "native_directory": "native",
                         "bank_checkpoint": {"bank_id": "11" * 32,
                                             "sequence": 0, "record_hash": "22" * 32},
                         "native_checkpoint": {"journal_id": "33" * 32,
                                               "sequence": 0, "record_hash": "44" * 32},
                         "final_status": {"spent_units": 1, "starts_registered": 1}}

    def refused_before_history_read(self, manifest, code):
        self.path.write_text(json.dumps(manifest))
        with mock.patch.object(risk, "read_risk_ledger",
                               return_value={"spent_units": 1, "starts_registered": 1}) as call:
            with self.assertRaisesRegex(CertificateError, code):
                risk.read_run(self.path)
            call.assert_not_called()

    def test_scalar_or_array_manifest_refused_before_history_read(self):
        for value in (None, False, 1, "run", []):
            with self.subTest(value=value):
                self.refused_before_history_read(value, "R_RUN_OBJECT")

    def test_each_manifest_checkpoint_is_required(self):
        for key in ("bank_checkpoint", "native_checkpoint"):
            for value in (None, False, 0, []):
                with self.subTest(key=key, value=value):
                    changed = dict(self.manifest, **{key: value})
                    self.refused_before_history_read(changed, "R_RUN_CHECKPOINT")
            with self.subTest(key=key, missing=True):
                changed = dict(self.manifest)
                del changed[key]
                self.refused_before_history_read(changed, "R_RUN_CHECKPOINT")

    def test_status_integer_types_and_bounds_precede_history_read(self):
        for key, code in (("spent_units", "R_RUN_STATUS_SPENT"),
                          ("starts_registered", "R_RUN_STATUS_STARTS")):
            for value in (True, False, 1.0, "1", -1, 1 << 64, None):
                with self.subTest(key=key, value=value):
                    status = dict(self.manifest["final_status"], **{key: value})
                    self.refused_before_history_read(dict(self.manifest, final_status=status), code)
            with self.subTest(key=key, missing=True):
                status = dict(self.manifest["final_status"])
                del status[key]
                self.refused_before_history_read(dict(self.manifest, final_status=status), code)

    def test_missing_or_nondictionary_status_is_structured_refusal(self):
        for value in (None, False, 1, []):
            with self.subTest(value=value):
                self.refused_before_history_read(dict(self.manifest, final_status=value),
                                                 "R_RUN_STATUS_OBJECT")
        changed = dict(self.manifest)
        del changed["final_status"]
        self.refused_before_history_read(changed, "R_RUN_STATUS_OBJECT")

    def test_missing_directory_is_structured_refusal(self):
        for key in ("bank_directory", "native_directory"):
            with self.subTest(key=key):
                changed = dict(self.manifest)
                del changed[key]
                self.refused_before_history_read(changed, "R_RUN_PATH")

    def test_null_manifest_checkpoint_cli_refuses_without_output(self):
        self.path.write_text(json.dumps(dict(self.manifest, bank_checkpoint=None)))
        output = self.root / "report.json"
        result = subprocess.run([sys.executable, str(SOURCE / "scripts/pon_native_risk_reader_v2.py"),
                                 "--run", str(self.path), "--output", str(output)],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stdout)["reason"], "R_RUN_CHECKPOINT")
        self.assertFalse(output.exists())


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--race":
        race_child(sys.argv[2], sys.argv[3])
    else:
        unittest.main(verbosity=2)
