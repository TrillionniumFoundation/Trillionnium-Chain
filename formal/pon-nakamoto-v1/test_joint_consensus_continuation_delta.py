"""The continuation is distinct from historical V1 check results."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

import joint_consensus_continuation_delta as delta
import joint_consensus_qualification as joint


class ContinuationDeltaTests(unittest.TestCase):
    def setUp(self):
        self.old = {"x": "1", "y": "2", "z": "3"}
        self.current = dict(self.old, x="4")

    def test_reviewed_advancement_is_not_a_current_difference(self):
        advances, changes = delta.compare(self.old, self.current, self.current)
        self.assertEqual(advances, [{"path": "x", "historical_sha256": "1", "current_sha256": "4"}])
        self.assertEqual(changes, [])

    def test_reverting_to_historical_bytes_is_a_current_difference(self):
        advances, changes = delta.compare(self.old, self.current, self.old)
        self.assertEqual(len(advances), 1)
        self.assertEqual(changes, [{"path": "x", "expected_sha256": "4", "observed_sha256": "1"}])

    def test_drift_can_affect_changed_and_unchanged_paths_together(self):
        advances, changes = delta.compare(self.old, self.current, dict(self.current, x="5", y="6"))
        self.assertEqual(len(advances), 1)
        self.assertEqual([row["path"] for row in changes], ["x", "y"])

    def test_unrecognized_or_partial_rosters_are_refused(self):
        for roster in (dict(self.old, extra="1"), {"x": "1"}):
            with self.assertRaisesRegex(joint.QualificationError, "CURRENT_ROSTER"):
                delta.compare(self.old, roster, self.current)
            with self.assertRaisesRegex(joint.QualificationError, "OBSERVED_ROSTER"):
                delta.compare(self.old, self.current, roster)

    def test_missing_or_unreviewed_continuation_has_no_legacy_fallback(self):
        with tempfile.TemporaryDirectory() as name:
            manifest = Path(name) / delta.CONTINUATION
            for modified in (False, True):
                if modified:
                    manifest.parent.mkdir(parents=True)
                    manifest.write_text("{}")
                log = io.StringIO()
                with redirect_stdout(log):
                    self.assertEqual(delta.main(["--root", name]), 2)
                result = json.loads(log.getvalue())
                self.assertIn("UNREVIEWED_MANIFEST" if modified else "missing source", result["error"])
                self.assertIs(result["production_activation"], False)
                self.assertNotIn("current_differences", result)


if __name__ == "__main__":
    unittest.main()
