import hashlib
import unittest

from observe import reconcile


class ProjectionTests(unittest.TestCase):
    def test_mixed(self):
        path = "evidence/public"
        result = reconcile({"a": "old", path: "new"}, {"a": "old", path: "old"},
                           {path: hashlib.sha256(b"public").hexdigest()}, lambda p: b"public")
        self.assertEqual(result["matching_git_ids"], 1)
        self.assertEqual(result["declared_projection_bytes_verified"], 1)
        self.assertFalse(result["original_evidence_verified"])
        self.assertFalse(result["production_activation"])
        self.assertEqual(result["qualification"], "HOLD_NO_GO")

    def test_source_change_cannot_use_a_projection(self):
        with self.assertRaisesRegex(ValueError, "non-evidence"):
            reconcile({"src/tool": "new"}, {"src/tool": "old"}, {}, lambda p: b"")

    def test_missing_public_object(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            reconcile({}, {"evidence/x": "old"}, {}, lambda p: b"")

    def test_unlisted(self):
        with self.assertRaisesRegex(ValueError, "unlisted"):
            reconcile({"evidence/x": "new"}, {"evidence/x": "old"}, {}, lambda p: b"")

    def test_mismatched_commitment(self):
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            reconcile({"evidence/x": "new"}, {"evidence/x": "old"},
                      {"evidence/x": "0" * 64}, lambda p: b"")


if __name__ == "__main__":
    unittest.main()
