"""Exact extraction boundaries, including rejection by the older identity schema."""
import unittest
from hia.platform.worker_private_main_split_v2 import contract as c


class PrivateMainSplitTests(unittest.TestCase):
    def setUp(self):
        self.raw = c.read_source(c.ROOT, c.original.RETAINED)
        self.entry = c.read_source(c.ROOT, c.TEMPLATE)
        self.split = c.forward(self.raw, self.entry)

    def test_complete_original_function_and_exact_inverse(self):
        self.assertEqual(self.entry, self.raw[c.BEGIN:c.END])
        self.assertTrue(self.entry.startswith(b"pub(crate) fn append_submission("))
        proof = c.inverse(self.split, self.entry, self.raw)
        self.assertEqual(proof["reconstructed_raw"], c.original.MAIN_IDENTITY)
        self.assertFalse(proof["projected_bytes_claimed_as_current"])
        self.assertFalse(proof["debug_source_locations_equivalent"])
        self.assertNotEqual(self.split, self.raw)

    def test_actual_checkout_domain_is_original_or_reviewed_split(self):
        actual = c.read_source(c.ROOT, c.MAIN)
        if actual == self.raw:
            self.assertFalse((c.ROOT / c.ENTRY).exists())
        else:
            self.assertEqual(actual, self.split)
            self.assertEqual(c.read_source(c.ROOT, c.ENTRY), self.entry)
            c.inverse(actual, self.entry, self.raw)

    def test_unreviewed_splices_are_refused(self):
        for candidate in (self.split + c.INCLUDE, self.split.replace(c.INCLUDE, b'include!("other.rs");\n'),
                          b" " + self.split, self.split[:-1]):
            with self.subTest(candidate=c.identity(candidate)), self.assertRaises(ValueError):
                c.inverse(candidate, self.entry, self.raw)

    def test_changed_complete_body_or_reference_is_refused(self):
        with self.assertRaisesRegex(ValueError, "extracted function changed"):
            c.inverse(self.split, self.entry + b"\n", self.raw)
        with self.assertRaisesRegex(ValueError, "actual original reference bytes"):
            c.inverse(self.split, self.entry, self.raw + b"\n")
        with self.assertRaisesRegex(ValueError, "exact original main"):
            c.forward(self.split, self.entry)

    def test_older_identity_inverse_does_not_accept_new_schema(self):
        with self.assertRaisesRegex(ValueError, "Only the identity main inverse is admitted"):
            c.original.identity_inverse(self.split, self.raw, self.raw)

    def test_all_sixteen_original_raw_gate_bodies_stay_exact(self):
        self.assertEqual(len(c.original.LEGACY_RAW_GATES), 16)
        for path, (length, digest) in c.original.LEGACY_RAW_GATES.items():
            self.assertEqual(c.identity(c.read_source(c.ROOT, path)), {"bytes": length, "sha256": digest}, path)


if __name__ == "__main__":
    unittest.main()
