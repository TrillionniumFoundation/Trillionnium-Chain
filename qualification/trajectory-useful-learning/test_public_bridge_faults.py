from hashlib import sha256
import json
import unittest

from public_bridge_faults import FILES, PATCH, HERE
from public_bridge_faults_report import observe


class PatchControls(unittest.TestCase):
    def test_test_only_patch(self):
        rows = PATCH.read_text().splitlines()
        self.assertEqual([line[6:] for line in rows if line.startswith("+++ b/")], list(FILES))
        self.assertFalse(any("assert" in line for line in rows if line.startswith("-")))
        self.assertIn("+    assert_eq!(triggered.load(Ordering::SeqCst), 2);", rows)
        self.assertFalse(any("request_timeout" in line for line in rows if line.startswith(("+", "-"))))

    def test_wrong_failure_is_not_a_count_check(self):
        name = "one_trigger_with_strict_count"
        text = (f"test cell::bep52_storage::peer::tests::window::parallel_controls::{name} ... "
                "observed_cancellations=1\nBrokenPipe\n"
                "test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 1025 filtered out;")
        self.assertEqual(observe(text, name), "other_failure")
        with self.assertRaises(ValueError):
            observe(text.replace("cancellations=1", "cancellations=0"), name)
        with self.assertRaises(ValueError):
            observe(text.replace("1025", "1024"), name)

    def test_negative_count_observation(self):
        recorded = json.loads((HERE / "public_bridge_faults_results.json").read_bytes())
        self.assertEqual(sha256(PATCH.read_bytes()).hexdigest(), recorded["patch_sha256"])
        counts = recorded["fixture_variants"]
        self.assertEqual(counts["one_trigger_with_positive_count"], {"passed":20})
        self.assertEqual(counts["one_trigger_with_strict_count"], {"failed_count_1_expected_2":20})
        self.assertEqual(sum(sum(row.values()) for row in counts.values()), recorded["measured"])


if __name__ == "__main__":
    unittest.main()
