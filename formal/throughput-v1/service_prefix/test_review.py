import copy
import json
from pathlib import Path
import unittest
from review import review

FIXTURE = json.loads((Path(__file__).parent/"example.json").read_bytes())


class PrefixTest(unittest.TestCase):
    def setUp(self):
        self.data = copy.deepcopy(FIXTURE)

    def test_simultaneous_and_reordered(self):
        r = review(self.data)
        self.assertEqual(r["completed_prefix_ends_ns"], [140,140,350])
        self.assertEqual(r["overtaken_within_prefix"], 1)
        self.assertEqual(r["outstanding_obligations_peak_work"], 2)
        a,b = r["contracts"]
        self.assertEqual(a["verdict"], "sample-compatible")
        self.assertEqual(a["conditional_delay_ns"], 220)
        self.assertEqual(b["minimum_prefix_slack_ns"], [10,0,0])
        self.assertEqual(b["verdict"], "incompatible")

    def test_unknown_prefix_stays_open(self):
        self.data["jobs"][0].update(status="unknown",ends_ns=[60,50,None])
        r = review(self.data)
        self.assertEqual(r["completed_prefix_length"], 0)
        self.assertEqual(r["completed_stage_prefix_lengths"], [3,3,0])
        self.assertEqual(r["obligations_still_unmet_work"], 1)
        self.assertEqual(r["contracts"][0]["verdict"], "unresolved")

    def test_pending_past_delay(self):
        self.data["jobs"][0].update(status="pending",ends_ns=[60,50,None])
        r = review(self.data)
        self.assertEqual(r["contracts"][0]["verdict"], "incompatible")

    def test_terminal_failure_counts(self):
        self.data["jobs"][1].update(status="refused",ends_ns=[None,None,None])
        r = review(self.data)
        self.assertEqual(r["completed_prefix_length"], 1)
        self.assertIsNone(r["max_delay_ns_if_complete"])
        self.assertEqual(r["contracts"][0]["verdict"], "incompatible")

    def test_coincident_departure(self):
        self.data["jobs"][2]["arrival_ns"]=140
        self.assertEqual(review(self.data)["outstanding_obligations_peak_work"], 2)

    def test_earlier_than_dependency(self):
        self.data["jobs"][0]["ends_ns"][-1]=59
        self.assertRaises(ValueError,review,self.data)

    def test_overload_is_outside_theorem(self):
        self.data["contracts"][0]["rate_per_second"]=20_000_000
        self.assertRaises(ValueError,review,self.data)


if __name__ == "__main__":
    unittest.main()
