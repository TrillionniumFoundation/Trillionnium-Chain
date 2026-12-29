"""The public readback must keep the original acceptance gate closed."""
import unittest
from unittest.mock import patch

import diagnose_public_receipts as report


class ProjectionTests(unittest.TestCase):
    def test_seven_original_manifests(self):
        output = report.diagnose()
        self.assertEqual(output["compared"], 721)
        self.assertEqual(output["index_paths"], 5000)
        self.assertEqual(len(output["groups"]), 7)
        self.assertEqual(output["counts"], {"exact": 673, "public_only": 48})
        self.assertEqual(len(output["held"]), 48)
        self.assertEqual(report.status(output), 3)
        self.assertFalse(output["original_qualification_granted"])
        self.assertFalse(output["production_activation"])

    def test_both_ends_of_mapping_required(self):
        item = {"source_sha256": "source", "redacted_sha256": "published"}
        self.assertEqual(report.classify("source", "source", None), "exact")
        self.assertEqual(report.classify("source", "published", item), "public_only")
        for original, current, record in [
            ("other", "published", item), ("source", "other", item),
            ("source", "published", None), ("source", "source", item),
        ]:
            self.assertEqual(report.classify(original, current, record), "unexpected")
        self.assertEqual(report.status({"counts": {"unexpected": 1}, "held": [{}]}), 2)

    def test_changed_index_and_manifest_declarations_stop(self):
        for name in ("INDEX_PIN", "SUMMARY_PIN", "MANIFESTS_PIN"):
            with self.subTest(name=name), patch.object(report, name, "00" * 32):
                with self.assertRaises(ValueError):
                    report.diagnose()


if __name__ == "__main__":
    unittest.main()
