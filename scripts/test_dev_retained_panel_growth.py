"""Bound actual hashing work when the open regular file grows concurrently."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import dev_retained_panel_ledger as join


class RetainedPanelGrowingInputTests(unittest.TestCase):
    def test_growth_does_not_extend_the_original_hash_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "image"
            original = b"\x7fELF" + b"bounded" * 29
            path.write_bytes(original)
            real_sha256 = hashlib.sha256
            hashed_bytes = []
            append_rounds = []
            class GrowingHasher:
                def __init__(self):
                    self.inner = real_sha256()
                def update(self, data):
                    hashed_bytes.append(len(data))
                    self.inner.update(data)
                    # A deterministic concurrent-writer interleaving: mutate the
                    # actual regular file after each hash update, never the read
                    # return. The source descriptor remains the same inode.
                    if len(append_rounds) < 8:
                        with path.open("ab") as writer:
                            writer.write(b"x" * (1024 * 1024))
                        append_rounds.append(1)
                def hexdigest(self):
                    return self.inner.hexdigest()
            with patch.object(join.hashlib, "sha256", GrowingHasher):
                with self.assertRaisesRegex(ValueError, "JOIN_BINARY_CHANGED"):
                    join.file_digest(path)
            self.assertGreater(path.stat().st_size, len(original))
            self.assertLessEqual(sum(hashed_bytes), len(original),
                                 "hashing chased bytes appended after the admitted size")
            self.assertEqual(len(append_rounds), 1,
                             "mutation must stop work at the originally admitted size")

    def test_initially_empty_or_truncated_image_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "image"
            path.write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "JOIN_BINARY_FILE"):
                join.file_digest(path)
            path.write_bytes(b"\x7fEL")
            with self.assertRaisesRegex(ValueError, "JOIN_NATIVE_ELF_REQUIRED"):
                join.file_digest(path)


if __name__ == "__main__":
    unittest.main()
