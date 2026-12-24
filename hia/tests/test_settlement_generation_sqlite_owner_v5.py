"""Fresh same-connection initialization and first append, both native backends."""
from pathlib import Path
import tempfile
import unittest

from hia.platform.generation_sqlite_owner_v5.qualify import run


class GenerationSqliteOwnerV5Tests(unittest.TestCase):
    def test_normal_initialize_append_and_original_public_reopen(self):
        with tempfile.TemporaryDirectory(prefix="m12-owner-v5-normal-") as folder:
            result = run(Path(folder) / "normal")
            self.assertEqual(result["status"], "PASS")
            self.assertEqual(len(result["cases"]), 4)
            self.assertTrue(result["same_connection_initialization_append"])


if __name__ == "__main__":
    unittest.main()
