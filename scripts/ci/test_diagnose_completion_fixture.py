"""Positive comparisons on the retained public fixture and explicit empty custody."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import diagnose_completion_fixture as fixture


class PublicLearningExports(unittest.TestCase):
    def test_replay(self):
        result, pair = fixture.replay()
        self.assertEqual(set(pair), {fixture.LOG})
        self.assertEqual(result["derived_files_equal"], 30)
        self.assertEqual(result["phase_count"], 4)
        self.assertEqual(result["public_minus_original_offsets"], {-8435: 10})
        self.assertEqual(result["qualification"], "HOLD_NO_GO")
        for field in ("production_activation", "original_offsets_verified",
                      "public_log_is_original", "native_execution_repeated"):
            self.assertIs(result[field], False)

    def test_distinct_custody_sets(self):
        historical = fixture.originals.original_set()
        _, learning = fixture.replay()
        self.assertTrue(historical.keys().isdisjoint(learning))
        claims = {source for source, _ in (historical | learning).values()}
        self.assertEqual(len(claims), 49)

    def test_held_exit_is_explicit(self):
        command = [sys.executable, "-B", str(Path(fixture.__file__).resolve())]
        with tempfile.TemporaryDirectory() as directory:
            for root, status in [(directory, "absent"), (fixture.public.ROOT, "public_copy")]:
                with self.subTest(status=status):
                    proc = subprocess.run([*command, "--snapshot", str(root)],
                                          capture_output=True, text=True)
                    self.assertEqual(proc.returncode, 3)
                    self.assertEqual(proc.stderr, "")
                    self.assertFalse(str(root) in proc.stdout)
                    record = json.loads(proc.stdout)
                    self.assertEqual(record["separate_custodian_comparison"], {status: 1})
                    self.assertEqual(record["qualification"], "HOLD_NO_GO")


if __name__ == "__main__":
    unittest.main()
