import copy
import importlib.util
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("projection", HERE / "replay.py")
obs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(obs)


class ProjectedReadback(unittest.TestCase):
    def setUp(self):
        self.old = json.loads(obs.pinned(obs.ROOT / obs.DATA / obs.MANIFEST, obs.MANIFEST_PIN))
        self.row, = (r for r in json.loads(obs.pinned(obs.ROOT / obs.BATCH, obs.BATCH_PIN))["paths"]
                     if r["path"] == (obs.DATA / obs.LOG).as_posix())
        self.expected = copy.deepcopy(self.old)
        self.expected["source_log_sha256"] = self.row["redacted_sha256"]
        self.previous = json.loads((HERE / "observation.json").read_bytes())
        for c in self.previous["captures"]:
            v = self.expected["exports"][c["phase"]]["captures"][c["kind"]]
            self.assertEqual(v["byte_offset"], c["earlier"])
            v["byte_offset"] = c["public"]

    def test_all_positions(self):
        self.assertEqual(obs.reconcile(self.old, self.expected, self.row), self.previous["captures"])
        self.assertEqual(len(self.previous["captures"]), 10)
        self.assertEqual(len(self.previous["projected_tests"]), 13)

    def test_wrong_position(self):
        self.expected["exports"]["adopted_acked"]["captures"]["READBACK_V1"]["byte_offset"] += 1
        with self.assertRaisesRegex(ValueError, "outside reviewed"):
            obs.reconcile(self.old, self.expected, self.row)

    def test_incomplete_record(self):
        del self.expected["exports"]["retained_pending"]
        with self.assertRaisesRegex(ValueError, "outside reviewed"):
            obs.reconcile(self.old, self.expected, self.row)

    def test_public_log_never_historical(self):
        with self.assertRaisesRegex(ValueError, "provenance"):
            obs.reconcile(self.expected, self.expected, self.row)

    def test_scope_stays_held(self):
        self.expected["production_activation"] = True
        with self.assertRaisesRegex(ValueError, "outside reviewed"):
            obs.reconcile(self.old, self.expected, self.row)


if __name__ == "__main__":
    unittest.main()
