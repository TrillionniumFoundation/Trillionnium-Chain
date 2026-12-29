"""Refusal controls for the explicit packed Bench evidence successor."""
from pathlib import Path
import json
import stat
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

from hia.tools import bench_packed_evidence_v2 as evidence

HEAD, TREE = "a" * 40, "b" * 40


class PackedEvidenceNegativeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="bench-packed-evidence-")))

    def archive(self, rows):
        path = self.root / "case.zip"
        with warnings.catch_warnings(), zipfile.ZipFile(path, "w") as stream:
            warnings.simplefilter("ignore", UserWarning)
            for name, raw, mode in rows:
                info = zipfile.ZipInfo(name)
                info.create_system = 3
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = (mode | 0o600) << 16
                stream.writestr(info, raw)
        return path

    def rows(self):
        return [(name, b"", stat.S_IFREG) for name in sorted(evidence.roster() | {"manifest.json"})]

    def verify(self, path):
        return evidence.verify(path, HEAD, TREE, "22", 1)

    def test_roster_refuses_duplicate_extra_or_missing_native_reports(self):
        expected = self.rows()
        for rows in (expected[:-1], [*expected, expected[-1]],
                     [*expected, ("raw/unrelated.env", b"unrelated", stat.S_IFREG)],
                     [row for row in expected if row[0] != "raw/packed-constructor.json"],
                     [row for row in expected if row[0] != "raw/oracle-artifacts.json"]):
            with self.subTest(members=len(rows)), self.assertRaisesRegex(ValueError, "ZIP roster"):
                self.verify(self.archive(rows))

    def test_link_nonregular_and_bounded_archive_refusals(self):
        rows = self.rows()
        with self.assertRaisesRegex(ValueError, "unsafe ZIP member"):
            self.verify(self.archive([(rows[0][0], b"/no-authority", stat.S_IFLNK), *rows[1:]]))
        link = self.root / "linked.zip"
        link.symlink_to(self.root / "case.zip")
        with self.assertRaises(OSError):
            self.verify(link)
        archive = self.archive([(rows[0][0], b"12345678", stat.S_IFREG), *rows[1:]])
        for field in ("MAX_MEMBER", "MAX_TOTAL"):
            with patch.object(evidence, field, 7), self.assertRaisesRegex(ValueError, "unsafe ZIP member"):
                self.verify(archive)

    def test_completion_requires_all_original_and_constructor_methods_and_controls(self):
        path = self.root / "completion.json"
        invalid = [
            {"finished": [*evidence.METHODS[:-1], evidence.METHODS[0]]},
            {"started": list(evidence.METHODS[:-1])}, {"status": "FAIL"},
            {"scope": "hosted-focused"}, {"attempt": 2}, {"tree": "d" * 40},
            {"constructor_finished": list(evidence.CONSTRUCTOR_METHODS[:-1])},
            {"constructor_started": [*evidence.CONSTRUCTOR_METHODS[:-1], evidence.CONSTRUCTOR_METHODS[0]]},
            {"constructor_count": 0}, {"constructor_report_sha256": ""}, {"oracle_controls_sha256": ""},
        ]
        for changes in invalid:
            receipt = {"schema": evidence.COMPLETION, "scope": "hosted-packed-v2-focused", "status": "PASS",
                       "head": HEAD, "tree": TREE, "run_id": "22", "attempt": 1,
                       "started": list(evidence.METHODS), "finished": list(evidence.METHODS),
                       "test_count": len(evidence.METHODS), "source_files": {},
                       "constructor_started": list(evidence.CONSTRUCTOR_METHODS),
                       "constructor_finished": list(evidence.CONSTRUCTOR_METHODS),
                       "constructor_count": len(evidence.CONSTRUCTOR_METHODS),
                       "constructor_report_sha256": "c" * 64, "oracle_controls_sha256": "e" * 64}
            receipt.update(changes)
            path.write_text(json.dumps(receipt))
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "focused qualification"):
                evidence.completion(path, HEAD, "22", 1, False, TREE)

    def test_duplicate_json_and_profile_fixed_point_stay_closed(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            evidence.load_json(b'{"head":"one","head":"two"}')
        with self.assertRaisesRegex(ValueError, "profile byte"):
            evidence.persistence(b"first\n", b"first\nprofile.report.output_bytes=0\n")

    def test_constructor_report_hash_cannot_be_replaced_or_truncated(self):
        data = {"completion": {"constructor_report_sha256": "a" * 64,
                               "oracle_controls_sha256": "b" * 64}}
        for raw in (b"", b"{}", b'{"schema":"trnm.hia.bench-packed-construction-observations.v1"}'):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "actual completion"):
                evidence.verify_constructor(data, lambda _: raw)

    def test_source_roster_retains_legacy_and_adds_real_constructor_dependencies(self):
        self.assertLess(set(evidence.ORIGINAL_INPUTS), set(evidence.BOUND_INPUTS))
        self.assertTrue(set(evidence.packed.PRODUCER_INPUTS) <= set(evidence.BOUND_INPUTS))
        for path in ("hia/platform/bench_packed_v1/build.py", "hia/platform/bench_packed_v1/emitter.hepta",
                     "hia/platform/bench_packed_v1/CONTRACT.md", "hia/tests/test_bench_packed_construction.py",
                     "hia/tools/bench_packed_evidence_v2.py", "scripts/ci/test_bench_packed_evidence_v2.py"):
            self.assertIn(path, evidence.BOUND_INPUTS)
        self.assertEqual(len(evidence.BOUND_INPUTS), len(set(evidence.BOUND_INPUTS)))

    def test_actual_history_refuses_changed_tree_and_each_original_source(self):
        historical = evidence.bench.oracle_history()
        self.assertEqual(historical["head"], evidence.bench.ORACLE_BASELINE_HEAD)
        self.assertEqual(historical["tree"], evidence.bench.ORACLE_BASELINE_TREE)
        self.assertEqual(historical["source_files"], evidence.bench.ORACLE_BASELINE_SOURCES)
        actual = evidence.bench.subprocess.check_output
        for changed in ("tree", *evidence.bench.ORACLE_BASELINE_SOURCES):
            def controlled(argv, *args, **kwargs):
                raw = actual(argv, *args, **kwargs)
                if (changed == "tree" and "--format=%H %T" in argv
                        or changed != "tree" and argv[-1].endswith(":trillionnium/" + changed)):
                    return raw + b"changed"
                return raw
            with self.subTest(changed=changed), patch.object(evidence.bench.subprocess, "check_output", controlled):
                with self.assertRaisesRegex(ValueError, "historical"):
                    evidence.bench.oracle_history()


if __name__ == "__main__":
    unittest.main()
