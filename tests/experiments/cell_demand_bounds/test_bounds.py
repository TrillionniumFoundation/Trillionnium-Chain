"""Check the finite queue and a separate request-by-request enumeration."""
from fractions import Fraction
from itertools import product
import hashlib
import json
from pathlib import Path
import unittest

import bounds

HERE = Path(__file__).resolve().parent


def direct(arrivals, changes, policy):
    # Scan all arrivals afresh by original identity for each window. Keep
    # completed IDs and generation changes instead of using a pending queue.
    starts = [t for t,n in enumerate(arrivals) for _ in range(n)]
    valid = {}
    done = set()
    stale = charged = invalid = peak = 0
    ages = []
    for t, changed in enumerate(changes):
        active = [i for i,s in enumerate(starts) if s <= t and i not in done]
        old = sum(changes[:t])
        current = sum(changes[:t+1])
        for i in active:
            valid.setdefault(i,old)
        if policy == "reissue_before" and changed:
            invalid += len(active)
            valid.update(dict.fromkeys(active,current))
        transfers = [(i,valid[i]) for i in active[:3]]
        charged += len(transfers)
        if policy == "reissue_late" and changed:
            invalid += len(active)
            valid.update(dict.fromkeys(active,current))
        for i,pin in transfers:
            if valid[i] == pin:
                done.add(i)
                stale += pin != current
                ages.append(t + 1 - starts[i])
        peak = max(peak, sum(arrivals[:t+1])-len(done))
    return (len(done), stale, charged, invalid, peak, max(ages, default=None))


class DemandModel(unittest.TestCase):
    def test_independent_short_schedules(self):
        count = 0
        for arrivals in product((0,1,3,4),repeat=4):
            for changes in product((False,True),repeat=4):
                for policy in bounds.POLICIES:
                    result, trace = bounds.simulate(arrivals, changes, policy)
                    actual = (result["delivered"], result["old_pin_deliveries"],
                              sum(x["sent"] for x in trace), result["invalidated_attempts"],
                              result["peak_pending"], result["max_completed_windows_inclusive"])
                    self.assertEqual(actual,direct(arrivals,changes,policy))
                    count += 1
        self.assertEqual(count,12288)

    def test_input_calibration(self):
        self.assertEqual(bounds.COST, 820 + 11 + 16 * (16384 + 9))
        self.assertEqual(bounds.BUDGET, 3 * bounds.COST)
        folder = HERE.parent / "cell_deferred_delivery/observations"
        meta = json.loads((folder / "metadata.json").read_text())
        checked = 0
        for name, expected in meta["parts"].items():
            blob = (folder / name).read_bytes()
            self.assertEqual(hashlib.sha256(blob).hexdigest(), expected)
            for row in map(json.loads, blob.splitlines()):
                if row["policy"] == "reserve":
                    self.assertEqual(row["first"]["sent"], bounds.BUDGET)
                    self.assertEqual(row["second"]["sent"], bounds.COST)
                    self.assertEqual(row["second"]["clients"][0]["receipt"]["cached"], 0)
                    checked += 1
        self.assertEqual(checked, 36)

    def test_old_pins_and_explicit_reissue(self):
        results = [bounds.simulate([4, 0], [False, True], p)[0] for p in bounds.POLICIES]
        self.assertEqual([r["pending"] for r in results], [0,0,1])
        self.assertEqual([r["old_pin_deliveries"] for r in results], [1,0,0])
        self.assertEqual([r["invalidated_attempts"] for r in results], [0,1,1])
        self.assertEqual([r["discarded_response_bytes"] for r in results], [0,0,bounds.COST])
        self.assertEqual([r["sent_response_bytes"] for r in results], [4*bounds.COST]*3)

    def test_arrival_and_outage_envelopes(self):
        _, trace = bounds.simulate([2]*24,[t%4==1 for t in range(24)],"reissue_late")
        cert = bounds.certify(trace,"reissue_late",0,2,Fraction(3,4),Fraction(1,4))
        self.assertEqual(cert, {"peak_pending_upper_bound":2,"inclusive_windows_if_available":3})
        for params in [(0,1,1,1),(0,2,0,Fraction(1,4)),(0,2,0,0.2)]:
            with self.assertRaises(ValueError):
                bounds.certify(trace,"reissue_late",*params)

        with self.assertRaises(ValueError):
            bounds.certify(trace,"fixed",0,2,0,0)

    def test_no_success_is_right_censored(self):
        r, trace = bounds.simulate([1]*24,[True]*24,"reissue_late")
        self.assertEqual((r["delivered"], r["pending"], r["invalidated_attempts"]), (0,24,300))
        self.assertEqual((r["attempts_issued"], r["discarded_transfers"]), (324,69))
        self.assertIsNone(r["max_completed_windows_inclusive"])
        self.assertIsNone(bounds.certify(trace,"reissue_late",0,1,0,1)["inclusive_windows_if_available"])

    def test_zero_invalid_and_limits(self):
        self.assertEqual(bounds.simulate([0], [True], "fixed")[0]["pending"], 0)
        for a,c,p in [([],[],"fixed"),([True],[False],"fixed"),([-1],[False],"fixed"),
                      ([4097],[True],"fixed"),([1],[1],"fixed"),([1],[True],"guess"),
                      ([0]*257,[False]*257,"fixed")]:
            with self.assertRaises(ValueError):
                bounds.simulate(a,c,p)

    def test_saved_model(self):
        self.assertEqual(json.loads((HERE / "model.json").read_text()),bounds.report())


if __name__ == "__main__":
    unittest.main()
