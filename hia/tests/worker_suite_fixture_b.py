"""Second explicit process-controller fixture; not a discovery test module."""
import os
from pathlib import Path
import time
import unittest


class Overlap(unittest.TestCase):
    def test_barrier(self):
        root = Path(os.environ["HIA_WORKER_SUITE_FIXTURE"])
        (root / "b.pid").write_text(str(os.getpid()))
        deadline = time.monotonic() + 20
        while not (root / "a.pid").exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue((root / "a.pid").exists(), "Two module processes did not overlap")
        self.assertNotEqual(int((root / "a.pid").read_text()), os.getpid())
