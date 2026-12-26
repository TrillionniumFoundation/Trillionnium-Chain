import json
import unittest

from verify import cost, floor, frames, examine, HERE, KNOWN, SHIFTS


class SchedulingTests(unittest.TestCase):
    def test_formula(self):
        total = 0
        for n in range(257):
            for hits in range(n+1):
                miss = n-hits
                full = cost(n, hits, False)
                reduced = cost(n, hits, True)
                saving = sum(full) - sum(reduced)
                self.assertEqual(saving, 169*n - 203*miss - 7*int(miss > 0))
                for rtt in [1, 8]:
                    nanoseconds = sum(floor(rtt,x) for x in full) - sum(floor(rtt,x) for x in reduced)
                    self.assertEqual(nanoseconds, 100*saving - (1000000*rtt if miss else 0))
                total += 1
        self.assertEqual(total, 33153)

    def test_crossing(self):
        self.assertEqual(sum(cost(256,240,False))-sum(cost(256,240,True)), 40009)
        self.assertEqual(40009*100, 4000900)
        self.assertEqual(sum(cost(0,0,True)), 49553)
        self.assertEqual(cost(256,256,True)[1:3], [0,0])

    def test_rotation(self):
        for column in range(6):
            self.assertEqual(sorted((r+SHIFTS[column])%6 for r in range(6)), list(range(6)))
        self.assertEqual(KNOWN[::2], KNOWN[1::2])

    def test_frame_clock(self):
        row = [[[20,502000,502005]], [[10,501000,501001]]]
        count, items = frames(row,0,[20,10],1,1003006)
        self.assertEqual(count,1)
        self.assertEqual(len(items),2)
        for sizes, rtt, elapsed in [([21,10],1,1003006),([20,10],8,1003006),([20,10],1,1003005)]:
            with self.assertRaises(ValueError):
                frames(row,0,sizes,rtt,elapsed)

    def test_complete(self):
        z = examine(HERE/"observations")
        self.assertEqual(json.loads(json.dumps(z)),json.loads((HERE/"summary.json").read_bytes()))
        for rtt, time in [(1,-30009000),(8,39991000)]:
            arms = z["rtt_ms"][rtt]["differences"]
            self.assertEqual(arms["3-2"]["requested_ns"], time)
            self.assertEqual(arms["5-4"]["requested_ns"], -43264000)
            self.assertEqual(arms["3-0"]["both"], 82322)
            self.assertEqual(arms["5-0"]["both"], 81932)


if __name__ == "__main__":
    unittest.main()
