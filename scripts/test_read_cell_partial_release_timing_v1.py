#!/usr/bin/env python3
"""Controls for historical timing interpretation and retained denominators."""

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path
import unittest

from read_cell_partial_release_timing_v1 import analyze, EvidenceError, wall_nanoseconds


ROOT = Path(__file__).resolve().parents[1]
SUMMARY = Path(os.environ.get(
    "CELL_TIMING_SUMMARY",
    ROOT / "evidence/cell-loader-cache-20261218-3cf44/normal-observer-summary.json",
))
SOURCE = Path(os.environ.get(
    "CELL_TIMING_SOURCE",
    ROOT / "trillionnium/crates/trnm-data-availability/examples/partial_release_observer.rs",
))


class TimingReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = SUMMARY.read_bytes()
        cls.source = SOURCE.read_bytes()
        cls.original = json.loads(cls.raw)

    def setUp(self):
        self.doc = deepcopy(self.original)

    def read(self):
        return analyze(json.dumps(self.doc).encode(), self.source)

    def phase(self):
        return self.doc["cases"][0]["phases"][0]

    def test_actual_twelve_phase_fixture_preserves_exclusive_intervals(self):
        result = analyze(self.raw, self.source)
        self.assertEqual((result["retained_cases"], result["retained_phases"]), (6, 12))
        self.assertFalse(result["qualification"])
        for case in result["cases"]:
            for phase in case["phases"]:
                self.assertEqual(sum(phase["exclusive_stage_ns"].values()), phase["wall_ns"])
        final = result["cases"][-1]["phases"][-1]
        self.assertEqual(final["wall_ns"], 68_218_408_418)
        self.assertEqual(final["exclusive_stage_ns"]["complete_readback_after_acquisition"],
                         11_791_678_336)
        self.assertEqual(final["exclusive_stage_ns"]["typed_compute_after_admission"],
                         28_821_821_580)

    def test_changed_observer_semantics_are_refused(self):
        with self.assertRaisesRegex(EvidenceError, "observer source"):
            analyze(self.raw, self.source + b"\n")

    def test_cumulative_milestone_cannot_precede_acquisition(self):
        self.phase()["details"]["complete_readback_ns"] = 1
        with self.assertRaisesRegex(EvidenceError, "precedes acquisition"):
            self.read()

    def test_admission_must_fit_its_own_interval(self):
        self.phase()["details"]["typed_computation"]["admission_ns"] = 10**12
        with self.assertRaisesRegex(EvidenceError, "admission exceeds"):
            self.read()

    def test_all_intervals_must_fit_observed_wall(self):
        self.phase()["wall_seconds"] = 1
        with self.assertRaisesRegex(EvidenceError, "stage intervals exceed"):
            self.read()

    def test_duplicate_case_does_not_inflate_denominator(self):
        self.doc["cases"][1] = deepcopy(self.doc["cases"][0])
        with self.assertRaisesRegex(EvidenceError, "duplicate or unplanned case"):
            self.read()

    def test_missing_case_cannot_shrink_planned_denominator(self):
        self.doc["cases"].pop()
        self.doc["case_count"] -= 1
        self.doc["phase_count"] -= 2
        with self.assertRaisesRegex(EvidenceError, "case count"):
            self.read()

    def test_duplicate_phase_is_refused(self):
        self.doc["cases"][0]["phases"][1] = deepcopy(self.phase())
        with self.assertRaisesRegex(EvidenceError, "phase identities/order"):
            self.read()

    def test_changed_original_workload_is_not_relabeled_as_same_observer(self):
        self.doc["preregistration"]["case_deadline_seconds"] = 200
        with self.assertRaisesRegex(EvidenceError, "fixed workload"):
            self.read()

    def test_successful_cold_and_warm_phases_share_the_original_deadline(self):
        case = self.doc["cases"][-1]
        phase = case["phases"][-1]
        phase["wall_seconds"] = 80
        phase["complete_release_goodput_MiB_s"] = case["complete_release_payload_bytes"] / 80 / (1 << 20)
        with self.assertRaisesRegex(EvidenceError, "shared original case deadline"):
            self.read()

    def test_verified_payload_must_match_metric_numerator(self):
        self.phase()["details"]["verified_release_bytes"] += 1
        with self.assertRaisesRegex(EvidenceError, "verified byte count"):
            self.read()

    def test_invented_rate_is_refused(self):
        self.phase()["complete_release_goodput_MiB_s"] *= 2
        with self.assertRaisesRegex(EvidenceError, "declared goodput"):
            self.read()

    def test_boolean_timing_is_not_an_integer(self):
        self.phase()["details"]["acquisition_ns"] = True
        with self.assertRaisesRegex(EvidenceError, "expected an integer"):
            self.read()

    def test_nonfinite_json_is_refused(self):
        self.phase()["wall_seconds"] = float("nan")
        with self.assertRaisesRegex(EvidenceError, "nonfinite JSON"):
            self.read()

    def test_nonzero_subnanosecond_suffix_cannot_round_to_an_integer(self):
        with self.assertRaisesRegex(EvidenceError, "nanosecond precision"):
            wall_nanoseconds({"wall_seconds": Decimal("7.28603973500000000000000000000000001")})

    def test_exact_trailing_zero_precision_preserves_nanoseconds(self):
        self.assertEqual(wall_nanoseconds({"wall_seconds": Decimal("7.2860397350000000000000000")}),
                         7_286_039_735)

    def test_duplicate_json_key_is_refused(self):
        with self.assertRaisesRegex(EvidenceError, "duplicate JSON key"):
            analyze(b'{"cases":[],"cases":[]}', self.source)

    def test_overdeep_json_is_refused_as_evidence_error(self):
        with self.assertRaisesRegex(EvidenceError, "invalid UTF-8 JSON"):
            analyze(b'{"extra":' + b"[" * 10000 + b"0" + b"]" * 10000 + b"}", self.source)

    def test_not_completed_without_timing_is_explicitly_outside_input_profile(self):
        self.phase().update(status="not_completed")
        self.phase().pop("wall_seconds")
        with self.assertRaisesRegex(EvidenceError, "unknown phase outcome"):
            self.read()

    def test_incomplete_successful_phase_is_refused(self):
        del self.phase()["details"]["acquisition_ns"]
        with self.assertRaisesRegex(EvidenceError, "incomplete or invalid"):
            self.read()

    def test_failed_warm_phase_and_nonzero_actual_counters_are_retained(self):
        phase = self.doc["cases"][0]["phases"][1]
        phase.update(status="fail", details=None, complete_release_goodput_MiB_s=None,
                     error="actual cache unavailable")
        phase["wire_delta"]["received_bytes"] = 27
        self.doc["all_warm_network_deltas_zero"] = False
        self.doc["completed"]["all_pass"] = False
        result = self.read()
        retained = result["cases"][0]["phases"][1]
        self.assertEqual(retained["status"], "fail")
        self.assertEqual(retained["wire_delta"]["received_bytes"], 27)
        self.assertIsNone(retained["exclusive_stage_ns"])
        self.assertEqual(result["retained_phases"], 12)
        self.assertFalse(result["observed_all_warm_network_deltas_zero"])

    def test_zero_network_summary_cannot_override_actual_counters(self):
        phase = self.doc["cases"][0]["phases"][1]
        phase.update(status="fail", details=None, complete_release_goodput_MiB_s=None)
        phase["wire_delta"]["sent_bytes"] = 1
        self.doc["completed"]["all_pass"] = False
        with self.assertRaisesRegex(EvidenceError, "warm network flag contradicts"):
            self.read()

    def test_successful_warm_phase_must_satisfy_pinned_observer_network_assertions(self):
        for field in ("connections", "received_bytes", "sent_bytes"):
            with self.subTest(field=field):
                self.doc = deepcopy(self.original)
                self.doc["cases"][0]["phases"][1]["wire_delta"][field] = 1
                self.doc["all_warm_network_deltas_zero"] = False
                with self.assertRaisesRegex(EvidenceError, "successful warm phase contradicts"):
                    self.read()

    def test_failure_cannot_report_successful_goodput(self):
        self.phase()["status"] = "fail"
        with self.assertRaisesRegex(EvidenceError, "failed phase cannot supply"):
            self.read()


if __name__ == "__main__":
    unittest.main()
