from copy import deepcopy
import json
import unittest

import feedback
import feedback_check as check
import feedback_replay as playback
from payout_check import get


class Feedback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = get("feedback.json")

    def test_compile_and_audit(self):
        self.assertEqual(json.loads(playback.wire(feedback.run())),self.data)
        r = check.verify(self.data)
        self.assertEqual(get("feedback_verified.json"),r)
        self.assertEqual((r["global_rules"],r["boundary_queries"]),(8388608,191))

    def test_replay(self):
        r = json.loads(playback.wire(playback.run(self.data)))
        self.assertEqual(get("feedback_replay.json"),r)
        totals = [sum(v[i] for row in r["results"] for v in row["paths_orders_value"].values())
                  for i in range(2)]
        self.assertEqual(totals,[9418,11073])

    def test_missing_minimal_point(self):
        r = deepcopy(self.data)
        row = r["results"][2]["per_supply"]
        row["minimal_masks"].pop()
        row["minimal"] -= 1
        with self.assertRaises(ValueError):
            check.verify(r)

    def test_adaptive_alphabet(self):
        r = deepcopy(self.data)
        row = r["results"][2]["per_supply"]
        row["dynamic"],row["dynamic_bits"] = 2,1
        with self.assertRaises(ValueError):
            check.verify(r)

    def test_false_threshold(self):
        r = deepcopy(self.data)
        r["results"][0]["worst"]["thresholds"][0] = True
        with self.assertRaises(ValueError):
            check.verify(r)

    def test_positive_but_wrong_report(self):
        t = playback.build(1,3,(7,))[65]
        self.assertEqual(playback.request(t,3,[]),(2,1,(7,)))
        self.assertEqual(playback.request(t,3,[1]),(0,2,(7,)))
        self.assertEqual(playback.request(t,3,[0]),(3,2,(7,)))
        self.assertEqual(feedback.net(0,3,10,1),-1)
        for signal in (2,True,1.0,-1):
            with self.assertRaises(ValueError):
                playback.request(t,3,[signal])
        with self.assertRaises(ValueError):
            playback.request(t,3,[1],10)
        with self.assertRaises(ValueError):
            playback.request(t,3,[1,0,0],10)

    def test_at_cut(self):
        self.assertEqual([playback.observe(i,(3,5,7,13)) for i in (1,3,4,5,6,7,8,13,14,24)],
                         [0,0,1,1,2,2,3,3,4,4])
        for invalid in (0,25,True,1.0):
            with self.assertRaises(ValueError):
                playback.observe(invalid,(7,))
