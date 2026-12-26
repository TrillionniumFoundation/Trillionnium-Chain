from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import unittest

from public_bridge_half_frame import PARTIAL, REASON, HALF_PATCH, FILES
from public_bridge_half_run import CASES, schedule
from public_bridge_half_report import read_partial


class HalfFrameObservation(unittest.TestCase):
    def test_only_assertions(self):
        lines = HALF_PATCH.read_text().splitlines()
        self.assertEqual([line[6:] for line in lines if line.startswith("+++ b/")], [FILES[1]])
        self.assertEqual(sum(line.startswith("+    assert") for line in lines), 3)
        self.assertFalse(any(line.startswith("- ") for line in lines))
        self.assertIn("+    " + REASON, lines)

    def test_rotations(self):
        cases = Counter((i % 6, arm, name) for i, (_, arm, name) in enumerate(schedule()))
        self.assertEqual(len(cases), 6 * len(CASES))
        self.assertEqual(set(cases.values()), {2})

    def test_unrelated_failure_does_not_count(self):
        test = "early_eof_strict"
        log = (f"test cell::bep52_storage::peer::tests::window::parallel_controls::{test} ... "
               "kind: BrokenPipe\ntest result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; "
               "1025 filtered out;")
        self.assertEqual(read_partial(log, test), "failed_broken_pipe_before_check")
        self.assertEqual(read_partial(log.replace("BrokenPipe", "Reset"), test), "other_failure")
        with self.assertRaises(ValueError):
            read_partial(log.replace("1025", "1024"), test)

    def test_saved_observations(self):
        records = json.loads(Path(__file__).with_name("public_bridge_half_results.json").read_bytes())
        self.assertEqual(sha256(HALF_PATCH.read_bytes()).hexdigest(), records["patch_sha256"])
        self.assertEqual(records["rotated"]["early_eof_strict"], {"failed_deadline_reason":12})
        self.assertEqual(records["direct"][PARTIAL], {"passed":20})
        self.assertEqual(records["direct"]["early_eof_strict"],
                         {"failed_deadline_reason":19, "failed_broken_pipe_before_check":1})


if __name__ == "__main__":
    unittest.main()
