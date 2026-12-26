import json
from pathlib import Path
import unittest

from public_bridge_directory_report import events, sample, passed, durations, LOOKUP


class DirectoryObservations(unittest.TestCase):
    def test_overflow_and_truncation(self):
        log = "cell_rendezvous_timing_buffer role=caller used=1 overflow=0\n" * 4
        with self.assertRaises(ValueError):
            events(log)
        log += "cell_rendezvous_timing_event role=caller ordinal=1\n" * 4
        self.assertEqual(len(events(log)), 4)
        with self.assertRaises(ValueError):
            events(log.replace("overflow=0", "overflow=1", 1))

    def test_count_successful_validations_only(self):
        log = LOOKUP + """
cell_discovery phase=selection candidates=0 observation=observed received_response_bytes: 345, record_validation_attempts: 1,
cell_discovery phase=exchange ordinal=3 kind=1 last_stage=complete elapsed_ns=100 received_bytes=345
cell_discovery phase=record_validation round=1 source=2 slot=0 accepted=true failure=None
"""
        self.assertEqual(sample(log)["verified"], 1)
        with self.assertRaises(ValueError):
            sample(log.replace("accepted=true", "accepted=false"))

    def test_negative_duration(self):
        def event(outcome, t):
            return dict(role="server", service="Some(2)", ordinal="2", stage="check",
                        outcome=outcome, at_ns=t, kind="Some(1)")
        with self.assertRaises(ValueError):
            list(durations([event("begin", 5), event("ok", 4)]))

    def test_no_missing_tests(self):
        with self.assertRaises(ValueError):
            passed("test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 1024 filtered out;")

    def test_archived_outcomes(self):
        data = json.loads(Path(__file__).with_name("public_bridge_directory_results.json").read_bytes())
        self.assertEqual(data["observed"]["stages"]["server_directory_records"]["count"], 144)
        for group in data["controlled"].values():
            self.assertEqual(sum(group["counts"].values()), 12)
            for row in group["groups"].values():
                seen = row["observation"]
                if seen["third_bytes"] == 345:
                    self.assertEqual((seen["verified"], seen["candidates"]), (6, 0))
                    self.assertEqual(sum(seen["dials"].values()), 0)
                else:
                    self.assertEqual((seen["verified"], seen["candidates"]), (2, 1))
                    self.assertEqual(seen["dials"], {"a": 0, "b": 0, "c": 1})


if __name__ == "__main__":
    unittest.main()
