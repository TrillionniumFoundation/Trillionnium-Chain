#!/usr/bin/env python3
"""Synthetic rejection controls only; native-capture compatibility is separate."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

if not __debug__:
    raise RuntimeError("tests require normal Python")

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("admission_offline", HERE / "audit_admission_spans.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def phase(name, start=None, end=None, accepted=None):
    return {"phase": name, "parent_phase": None, "started": start is not None,
            "started_ns": start, "ended_ns": end,
            "wall_ns": None if start is None or end is None else end - start,
            "thread_cpu_ns": None if start is None or end is None else 1,
            "completed": accepted is not None, "accepted": accepted, "error_code": None}


def sample():
    """Deliberately synthetic integer clocks, never a measured cost fixture."""
    phases = [phase(n) for n in audit.PHASES]
    phases[audit.PHASES.index("history_import")] = phase("history_import", 0, 100, True)
    packet_phases = [phase(n) for n in audit.PHASES]
    packet_phases[audit.PHASES.index("commit")] = phase("commit", 10, 60, True)
    spans = []
    for i, name in enumerate(audit.NAMES):
        start = 12 + i * 10
        spans.append({"substep": name, "entered": True, "returned": True,
                      "error_source": None, "sqlite_extended_error_code": None,
                      "span": {"started_ns": start, "ended_ns": start + 8,
                               "wall_ns": 8, "thread_cpu_ns": 3, "completed": True,
                               "accepted": True, "error_code": None, "unwound": False}})
    return {"schema": audit.SCHEMA, "packet_capacity": 16, "observation_has_consensus_authority": False,
            "measurement_failures": 0, "tip": [1] * 32, "after": [2] * 32, "supplied_packets": 1,
            "phases": phases,
            "packets": [{"packet_index": 0, "packet_id": [3] * 32, "phases": packet_phases}],
            "native_attribution": {"schema": audit.NATIVE_SCHEMA, "page": None,
                "packets": [{"packet_index": 0, "packet_id": [3] * 32,
                    "attribution": {"schema": "pon-local-history-native-attribution-v1",
                        "owner_mode": "exclusive", "intervals_are_nested_not_additive": True,
                        "observation_has_consensus_authority": False,
                        "admission_persistence": {"schema": audit.SPAN_SCHEMA,
                            "substeps": spans, "substep_capacity": 4,
                            "observation_has_consensus_authority": False,
                            "scope": "SYNTHETIC PARSER CONTROL; no native execution or qualification"}}}]}}


def substeps(v):
    return v["native_attribution"]["packets"][0]["attribution"]["admission_persistence"]["substeps"]


def summary(v):
    return audit.inspect_report(v)[0]["packets"][0]


class AdmissionOfflineControls(unittest.TestCase):
    def test_consistent_four_spans_keep_gaps_and_no_authority(self):
        result = summary(sample())
        self.assertEqual(result["cost_summary"]["observed_nonoverlapping_span_wall_ns"], 32)
        self.assertEqual(result["cost_summary"]["unclassified_commit_wall_ns"], 18)
        self.assertEqual(result["not_observed_substeps"], [])
        self.assertEqual(sum(x["wall_ns"] for x in result["cost_summary"]["unclassified_gaps"]), 18)
        self.assertIs(audit.inspect_report(sample())[0]["has_service_or_consensus_authority"], False)

    def test_absence_is_unknown_and_not_zero(self):
        value = sample()
        del value["native_attribution"]
        result = audit.inspect_report(value)[0]
        self.assertEqual(result["status"], "ADMISSION_ATTRIBUTION_NOT_OBSERVED")
        self.assertIsNone(result["page_cost_summary"])
        self.assertEqual(result["packets"], [])

    def test_error_and_unfinished_outcomes_are_preserved(self):
        value = sample()
        rows = substeps(value)
        del rows[2:]
        rows[1]["span"]["accepted"] = False
        rows[1]["span"]["error_code"] = "PUBLIC_REQUEST_CANCELLED"
        rows[1]["error_source"] = "native"
        result = summary(value)
        self.assertEqual(result["substeps"][1]["state"], "RETURNED_ERROR")
        self.assertEqual(result["not_observed_substeps"], list(audit.NAMES[2:]))
        rows[1]["returned"] = False
        rows[1]["span"].update(completed=False, accepted=None, error_code=None, unwound=True)
        rows[1]["error_source"] = None
        self.assertEqual(summary(value)["substeps"][1]["state"], "ENDED_WITHOUT_RETURNED_RESULT")
        rows[1]["span"].update(ended_ns=None, wall_ns=None, thread_cpu_ns=None, unwound=False)
        self.assertIsNone(summary(value)["cost_summary"])
        self.assertEqual(summary(value)["substeps"][1]["state"], "ENTERED_RESULT_UNKNOWN")

    def test_partial_clock_loss_is_preserved_and_never_completed_with_zero(self):
        value = sample()
        substeps(value)[0]["span"]["ended_ns"] = None
        result = summary(value)
        self.assertEqual(result["substeps"][0]["wall_ns"], 8)
        self.assertIsNone(result["cost_summary"])

    def test_cpu_above_wall_is_unqualified_without_invented_tolerance(self):
        value = sample()
        substeps(value)[0]["span"]["thread_cpu_ns"] = 9
        result = summary(value)
        self.assertIn("CPU_WALL_RELATION_UNQUALIFIED", result["status"])
        self.assertIsNone(result["cost_summary"])
        self.assertEqual(result["substeps"][0]["thread_cpu_ns"], 9)

    def test_negative_boolean_reversed_and_overlap_rejected(self):
        mutations = [
            lambda v: substeps(v)[0]["span"].update(thread_cpu_ns=-1),
            lambda v: substeps(v)[0]["span"].update(wall_ns=True),
            lambda v: substeps(v)[0]["span"].update(ended_ns=11, wall_ns=0),
            lambda v: substeps(v)[1]["span"].update(started_ns=19, ended_ns=27),
            lambda v: substeps(v).append(copy.deepcopy(substeps(v)[0])),
            lambda v: substeps(v).__setitem__(1, copy.deepcopy(substeps(v)[0])),
            lambda v: substeps(v).reverse(),
        ]
        for i, mutation in enumerate(mutations):
            with self.subTest(case=i):
                value = sample()
                mutation(value)
                with self.assertRaises(ValueError):
                    summary(value)

    def test_cross_page_packet_and_commit_containment_rejected(self):
        mutations = [
            lambda v: v["native_attribution"]["packets"][0].update(packet_id=[4] * 32),
            lambda v: substeps(v)[0]["span"].update(started_ns=9, ended_ns=17),
            lambda v: substeps(v)[3]["span"].update(started_ns=55, ended_ns=63),
            lambda v: substeps(v)[0]["span"].update(started_ns=None, ended_ns=9),
            lambda v: v["native_attribution"]["packets"][0].update(packet_index=1),
        ]
        for i, mutation in enumerate(mutations):
            with self.subTest(case=i):
                value = sample()
                mutation(value)
                with self.assertRaises(ValueError):
                    summary(value)

    def test_sqlite_failure_metadata_preserved(self):
        value = sample()
        row = substeps(value)[3]
        row["span"]["accepted"] = False
        row["error_source"] = "sqlite"
        row["sqlite_extended_error_code"] = 787
        self.assertEqual(summary(value)["substeps"][3]["sqlite_extended_error_code"], 787)
        row["span"]["error_code"] = "PUBLIC_REQUEST_CANCELLED"
        with self.assertRaises(ValueError):
            summary(value)

    def test_measurement_failure_suppresses_cost_and_keeps_rows(self):
        value = sample()
        value["measurement_failures"] = 1
        result = summary(value)
        self.assertIsNone(result["cost_summary"])
        self.assertEqual(len(result["substeps"]), 4)

    def test_bound_raw_digest_and_duplicate_keys(self):
        raw = json.dumps(sample()).encode()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.json"
            path.write_bytes(raw)
            actual = hashlib.sha256(raw).hexdigest()
            self.assertEqual(audit.read_bound(path, actual)[0], raw)
            with self.assertRaises(ValueError):
                audit.read_bound(path, "0" * 64)
        with self.assertRaises(ValueError):
            audit.parse_json(b'{"same":1,"same":2}')
        with self.assertRaises(ValueError):
            audit.parse_json(b'{"number":NaN}')


    def test_snapshot_locations_use_unambiguous_json_pointers(self):
        value = {"a.b": sample(), "a": {"b": sample()},
                 "x/y~z": [sample(), sample()]}
        results = audit.inspect_report(value)
        locations = [r["report_location"] for r in results]
        self.assertEqual(locations, ["/a.b", "/a/b", "/x~1y~0z/0", "/x~1y~0z/1"])
        self.assertEqual(len(set(locations)), len(locations))
        self.assertTrue(all(r["report_location_format"] == "RFC6901 JSON Pointer"
                            for r in results))
        self.assertEqual(audit.inspect_report(sample())[0]["report_location"], "")

    def test_optimized_mode_refused(self):
        p = subprocess.run([sys.executable, "-B", "-O", str(HERE / "audit_admission_spans.py"), "--help"],
                           capture_output=True, text=True, timeout=10)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("optimized mode is unsupported", p.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
