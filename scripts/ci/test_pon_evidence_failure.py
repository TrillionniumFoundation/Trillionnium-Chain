"""Exercise the failure diagnostics without executing or relaxing a qualification."""
from pathlib import Path
import hashlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import pon_evidence_failure as receipt


class EvidenceDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / "evidence/pon-v1"
        self.data.mkdir(parents=True)
        self.exact = receipt.sha256(b"unchanged")
        self.data.joinpath("one").write_bytes(b"unchanged")
        self.data.joinpath("two").write_bytes(b"published")
        self.data.joinpath("three").write_bytes(b"other bytes")
        files = {name: self.exact for name in ("one", "two", "three", "four")}
        (self.data / "manifest.json").write_text(json.dumps({"files": files}))
        index = self.root / receipt.PUBLIC_INDEX
        index.parent.mkdir(parents=True)
        self.batch = index.with_name(index.stem + "-batch-001.json")
        entry = {"path": "evidence/pon-v1/two", "source_sha256": self.exact,
                 "redacted_sha256": receipt.sha256(b"published")}
        raw = json.dumps({"paths": [entry]}).encode()
        self.batch.write_bytes(raw)
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        index.write_text(json.dumps({"batches": [{
            "path": self.batch.relative_to(self.root).as_posix(), "blob": blob, "paths": 1
        }]}))

    def test_all_differences_are_classified_without_acceptance(self):
        report = receipt.inventory(self.root)
        self.assertFalse(report["acceptance_granted"])
        self.assertEqual((report["declared_files"], report["matching_files"]), (4, 1))
        reasons = {x["path"]: x["reason"] for x in report["differences"]}
        self.assertEqual(reasons, {"two": "declared_public_derivative", "four": "unavailable",
                                   "three": "unexplained_difference"})
        self.assertNotIn("other bytes", json.dumps(report))

    def test_projection_metadata_is_optional(self):
        self.batch.unlink()
        report = receipt.inventory(self.root)
        self.assertIsNone(report["public_index_sha256"])
        self.assertEqual(len(report["differences"]), 3)
        self.assertFalse(report["acceptance_granted"])

    def test_all_matching_files_still_do_not_imply_qualification(self):
        for name in ("two", "three", "four"):
            (self.data / name).write_bytes(b"unchanged")
        report = receipt.inventory(self.root)
        self.assertEqual((report["matching_files"], report["differences"]), (4, []))
        self.assertFalse(report["acceptance_granted"])

    def test_local_checker_without_ci_destination_stays_read_only(self):
        with patch.dict(os.environ, {}, clear=True):
            receipt.retain_failure(self.root)
        self.assertEqual(list(self.root.rglob(receipt.RESULT)), [])


if __name__ == "__main__":
    unittest.main()
