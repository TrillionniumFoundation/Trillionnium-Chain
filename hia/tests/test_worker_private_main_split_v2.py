"""Exact extraction boundaries, including rejection by the older identity schema."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from hia.platform.worker_private_main_split_v2 import candidate as checkout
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


class GenuineGitObjectTransportTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="trnm-real-git-object-stores-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def git(self, root, *args, data=None):
        return subprocess.run(["git", "-C", str(root), *args], input=data,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout

    def repository(self, name):
        root = self.root / name
        self.git(self.root, "init", str(root))
        return root, root / ".git/objects"

    def test_real_object_remains_readable_through_eight_recorded_stores(self):
        domains = [self.repository(f"source-{i}") for i in range(8)]
        payload = b"genuine object bytes for nested shared checkout transport\n"
        oid = self.git(domains[-1][0], "hash-object", "-w", "--stdin", data=payload).decode().strip()
        for (_, current), (_, following) in zip(domains, domains[1:]):
            (current / "info/alternates").write_text(str(following) + "\n")
        order, before = checkout.object_stores(domains[0][0])
        self.assertEqual(order, [str(objects) for _, objects in reversed(domains)])
        child, child_objects = self.repository("actual-child")
        (child_objects / "info/alternates").write_text("\n".join(order) + "\n")
        self.assertEqual(self.git(child, "cat-file", "blob", oid), payload)
        self.assertEqual(checkout.object_stores(domains[0][0]), (order, before))
        self.assertFalse((child_objects / oid[:2] / oid[2:]).exists())

    def test_cyclic_real_alternate_metadata_is_refused(self):
        first, first_objects = self.repository("first")
        _, second_objects = self.repository("second")
        (first_objects / "info/alternates").write_text(str(second_objects) + "\n")
        (second_objects / "info/alternates").write_text(str(first_objects) + "\n")
        with self.assertRaisesRegex(ValueError, "Cyclic actual Git alternates"):
            checkout.object_stores(first)

    def test_unsupported_or_truncated_actual_alternates_are_refused(self):
        root, objects = self.repository("source")
        _, referenced = self.repository("referenced")
        metadata = objects / "info/alternates"
        for raw in (str(referenced).encode(), b'"' + str(referenced).encode() + b'"\n',
                    str(referenced).encode() + b"\r\n"):
            with self.subTest(raw=raw):
                metadata.write_bytes(raw)
                with self.assertRaises(ValueError):
                    checkout.object_stores(root)

    def test_symlink_and_shared_inode_metadata_are_refused(self):
        _, objects = self.repository("source")
        original = self.root / "metadata"
        original.write_bytes(b"\n")
        metadata = objects / "info/alternates"
        metadata.symlink_to(original)
        with self.assertRaises(OSError):
            checkout.alternate_bytes(metadata)
        metadata.unlink()
        os.link(original, metadata)
        with self.assertRaisesRegex(ValueError, "Invalid actual Git alternate metadata"):
            checkout.alternate_bytes(metadata)


if __name__ == "__main__":
    unittest.main()
