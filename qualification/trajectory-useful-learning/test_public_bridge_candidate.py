import json
import unittest
from hashlib import sha256

import public_bridge_candidate as b
import public_bridge_verify as verification


class BridgeCandidate(unittest.TestCase):
    def test_source_and_harness_commitment(self):
        observed = json.loads((b.HERE / "public_bridge_results.json").read_bytes())
        source = observed["source"]
        self.assertEqual((b.CHAIN, b.MAIN, b.REVOKE),
                         (source["chain"], source["hepta_main"], source["revocation_source"]))
        self.assertEqual(set(source["changed"]), {
            f"{b.SRC}{name}.rs" for name in b.NEW + b.FACTORED + b.MERGED})
        for ext in ("lock", "toml"):
            path = b.HERE / ("public_bridge_owner." + ext)
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), source["owner_" + ext + "_sha256"])
        self.assertEqual(source["profile_lock_sha256"], observed["dependencies"]["profile_lock_sha256"])
        self.assertEqual(len(set(observed["bridge_tests"])), observed["candidate_passed"])
        self.assertEqual(observed["original_passed"], observed["candidate_passed"])
        self.assertEqual(observed["main_subset_passed"], observed["candidate_passed"] - 1)
        self.assertFalse(observed["production"] or observed["consensus"])

    def test_ambiguous_anchor_is_not_a_port(self):
        for text in ("", "abcabc"):
            with self.assertRaises(ValueError):
                b.once(text, "abc", "def")
        self.assertEqual(b.once("abc!", "abc", "def"), "def!")

    def test_test_filter_or_duplicate_fails_accounting(self):
        block = "test sample ... ok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;\n"
        self.assertEqual(verification.passed(block, 1), {"sample"})
        with self.assertRaises(ValueError):
            verification.passed(block + block, 2)
        for edited in (block.replace("0 filtered", "1 filtered"), block + "error: diagnostic\n",
                       block.replace("0 ignored", "1 ignored")):
            with self.assertRaises(ValueError):
                verification.passed(edited, 1)

    def test_revision_comparison_requires_exact_diagnostics(self):
        with self.assertRaises(ValueError):
            verification.rejection("error[E0599]: different missing method\n")

    def test_stamp_binds_path_and_bytes(self):
        self.assertNotEqual(b.stamp({"a": b"b"}), b.stamp({"b": b"b"}))
        self.assertNotEqual(b.stamp({"a": b"b"}), b.stamp({"a": b"c"}))
        self.assertEqual(b.stamp({"a": b"b", "b": b"b"}), b.stamp({"b": b"b", "a": b"b"}))


if __name__ == "__main__":
    unittest.main()
