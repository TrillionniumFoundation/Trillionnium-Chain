"""Real input descriptors for the local retained-panel bridge; no native execution."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from dev_retained_panel_ledger import file_digest, read


@unittest.skipUnless(sys.platform == "linux", "retained-panel bridge requires Linux")
class RetainedPanelInputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()

    def tearDown(self):
        self.temp.cleanup()

    def test_unconnected_fifo_is_rejected_before_any_blocking_read(self):
        pipe = self.root / "input.pipe"
        os.mkfifo(pipe, 0o600)
        for function, reason in (("read", "JOIN_REGULAR_BOUNDED_FILE"),
                                 ("file_digest", "JOIN_BINARY_FILE")):
            with self.subTest(function=function):
                source = (
                    f"from pathlib import Path; from dev_retained_panel_ledger import {function}; "
                    f"{function}(Path({str(pipe)!r}))"
                )
                env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parent))
                child = subprocess.Popen([sys.executable, "-c", source], env=env,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                try:
                    try:
                        out, err = child.communicate(timeout=2)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.communicate()
                        self.fail(f"{function} waited for a FIFO writer before type validation")
                    self.assertNotEqual(child.returncode, 0)
                    self.assertEqual(out, "")
                    self.assertIn(reason, err)
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.communicate()

    def test_regular_file_bytes_and_limit_remain_exact(self):
        path = self.root / "input.json"
        raw = b'{"regular":"exact bytes"}\n'
        path.write_bytes(raw)
        self.assertEqual(read(path, len(raw)), raw)
        with self.assertRaisesRegex(ValueError, "JOIN_REGULAR_BOUNDED_FILE"):
            read(path, len(raw) - 1)

    def test_elf_identity_still_covers_all_original_bytes(self):
        path = self.root / "image"
        # This is only a hash-reader fixture, never an executed native image.
        raw = b"\x7fELF" + bytes(range(256)) * 32
        path.write_bytes(raw)
        self.assertEqual(file_digest(path), hashlib.sha256(raw).hexdigest())
        path.write_bytes(b"not ELF")
        with self.assertRaisesRegex(ValueError, "JOIN_NATIVE_ELF_REQUIRED"):
            file_digest(path)

    def test_symlink_and_multiple_links_remain_rejected(self):
        path = self.root / "input"
        path.write_bytes(b"\x7fELFtest")
        alias = self.root / "alias"
        alias.symlink_to(path)
        for function in (read, file_digest):
            with self.subTest(function=function.__name__, kind="symlink"):
                with self.assertRaisesRegex(ValueError, "JOIN_CANONICAL"):
                    function(alias)
        alias.unlink()
        os.link(path, alias)
        for function, reason in ((read, "JOIN_REGULAR_BOUNDED_FILE"),
                                 (file_digest, "JOIN_BINARY_FILE")):
            with self.subTest(function=function.__name__, kind="hardlink"):
                with self.assertRaisesRegex(ValueError, reason):
                    function(path)


if __name__ == "__main__":
    unittest.main()
