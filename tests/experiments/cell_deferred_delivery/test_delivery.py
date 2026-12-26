"""Regression checks for the retained stateful, same-version experiment."""
from collections import Counter
from copy import deepcopy
import unittest

import verify


class DeferredDelivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = verify.read(verify.HERE / "observations")

    def reject(self, change, policy="all"):
        row = deepcopy(next(x for x in self.rows if x["policy"] == policy))
        change(row)
        with self.assertRaises(ValueError):
            verify.check(row, row["round"], row["arm"], row["policy"])

    def test_inconsistent_before_state(self):
        self.reject(lambda x: x["second"]["before"].__setitem__(0, 0))

    def test_client_already_published_is_not_rescheduled(self):
        self.reject(lambda x: x["second"].update(mask=15), "reserve")

    def test_version_and_window_must_be_fixed(self):
        self.reject(lambda x: x["second"].update(pin="00"*32))
        self.reject(lambda x: x["second"].update(budget=789358))
        self.reject(lambda x: x["second"].update(request_ms=4000))
        self.reject(lambda x: x["second"].update(overall_ms=11000))

    def test_cached_and_received_counters(self):
        self.reject(lambda x: x["second"]["clients"][0]["receipt"].update(cached=0))
        self.reject(lambda x: x["second"]["clients"][0]["receipt"].update(rx=263119))
        self.reject(lambda x: x["second"].update(sent=0))

    def test_offline_cannot_receive_or_skip(self):
        self.reject(lambda x: x["offline"]["reads"].pop())
        self.reject(lambda x: x["offline"]["reads"][1].__setitem__(6, 1))

    def test_retained_phase_arithmetic(self):
        for row in self.rows:
            first = row["first"]
            second = row["second"]
            self.assertEqual(first["sent"], 789357)
            self.assertEqual(second["after"], [verify.FINISHED]*4)
            self.assertEqual(len(row["offline"]["reads"]), 8)
            if row["policy"] == "all":
                self.assertEqual(sum(map(verify.chunks, first["after"])), 47)
                k = len(second["clients"])
                self.assertEqual(second["sent"], 17*16393 + k*11)
                self.assertTrue(all(c["receipt"]["cached"] > 0 for c in second["clients"]))
            else:
                self.assertEqual(len(second["clients"]), 1)
                self.assertEqual(second["sent"], 263119)

    def test_rotating_ties(self):
        reserved = [r for r in self.rows if r["policy"] == "reserve"]
        counts = Counter((r["arm"], c["id"]) for r in reserved for c in r["second"]["clients"])
        self.assertEqual(counts, Counter({(a,i):3 for a in verify.ARMS for i in range(4)}))

    def test_receipt_differences_on_the_reference_run(self):
        policies = {p:verify.summarize([r for r in self.rows if r["policy"] == p])
                    for p in ["all","reserve"]}
        a, b = policies["all"], policies["reserve"]
        self.assertEqual((a["first_published"], b["first_published"]), (21,108))
        self.assertEqual((a["published_by_end"], b["published_by_end"]), (144,144))
        self.assertEqual(a["total_response_bytes"] - b["total_response_bytes"],
                         36*15562 + 11*a["second_started"])
        self.assertEqual(a["second_started"]*263119 - a["second_response_bytes"],
                         a["second_retained_hits"]*16393 + a["second_started"]*820)


if __name__ == "__main__":
    unittest.main()
