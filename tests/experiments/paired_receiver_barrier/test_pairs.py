"""Regression checks on timing algebra and fixed development histories."""
import json
import unittest
from itertools import product
from receiver_replay import PARTS, ORDER, validate
from verify import combine, pair, calculate


class Timing(unittest.TestCase):
    def test_interval_enumeration(self):
        windows = [(i,j) for i in range(6) for j in range(i+1,7)]
        for a,b in product(windows,repeat=2):
            x,y = set(range(*a)),set(range(*b))
            self.assertEqual(combine(6,a,b), (len(x)+len(y), len(x&y),
                                              6-len(x|y), max(len(x),len(y))))

    def test_service_variation(self):
        a = dict(wall_ns=12,combined_service_ns=10,overlap_ns=0,outside_ns=2,
                 first_confirmation_ns=10,max_height_ns=6,process_cpu_ns=10)
        b = dict(wall_ns=5,combined_service_ns=8,overlap_ns=4,outside_ns=1,
                 first_confirmation_ns=4,max_height_ns=3,process_cpu_ns=9)
        split = pair(a,b)
        self.assertEqual(split["gain_ns"],7)
        self.assertEqual(split["overlap_ns"],4)
        self.assertEqual(split["service_change_ns"],2)
        self.assertEqual(split["outside_change_ns"],1)

    def test_rotation(self):
        for pos in zip(*ORDER):
            self.assertEqual(sorted(pos),[0,0,1,1,2,2,3,3])


class Native(unittest.TestCase):
    def setUp(self):
        self.row = json.loads(PARTS[0].read_bytes())

    def test_confirmed_once(self):
        self.row["trials"][0][-1] *= 2
        with self.assertRaises(ValueError):
            validate(self.row,1)

    def test_serial_causality(self):
        self.row["trials"][0][1][0][3][0] = 0
        with self.assertRaises(ValueError):
            validate(self.row,1)

    def test_checkpoint(self):
        self.row["trials"][1][2][1][2] -= 1
        with self.assertRaises(ValueError):
            validate(self.row,1)

    def test_same_packets(self):
        self.row["ids"][0] = self.row["ids"][1]
        with self.assertRaises(ValueError):
            validate(self.row,1)

    def test_paired_summary(self):
        result = calculate()
        self.assertEqual(len(result["paired"]["paired_ratios"]),16)
        sums = result["paired"]["sum_ns"]
        self.assertEqual(sums["gain_ns"],sums["overlap_ns"]+sums["service_change_ns"]
                         +sums["outside_change_ns"])


if __name__=="__main__":
    unittest.main()
