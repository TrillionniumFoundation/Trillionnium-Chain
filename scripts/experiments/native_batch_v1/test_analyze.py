import unittest

from analyze import HERE, audit, read, report


class Batch(unittest.TestCase):
    def setUp(self):
        self.a = read(HERE / "widths.jsonl")
        self.b = read(HERE / "groups.jsonl")

    def test_paired(self):
        d = report(self.a, self.b)
        self.assertEqual(len(d["paired"]), 4)
        self.assertEqual(d["widths"]["64/1"]["bytes"], 249488)
        self.assertEqual(d["groups"]["32/1"]["bytes"], d["groups"]["32/16"]["bytes"])

    def test_missing_run(self):
        with self.assertRaises(ValueError):
            audit(self.a[:-1], False)

    def test_swapped(self):
        self.b[10], self.b[11] = self.b[11], self.b[10]
        with self.assertRaises(ValueError):
            audit(self.b, True)

    def test_different_tip(self):
        self.b[-1]["tip"] = "00" * 32
        with self.assertRaises(ValueError):
            audit(self.b, True)

    def test_unmatched_stream(self):
        for row in self.b:
            row["stream"] = "00" * 32
        with self.assertRaises(ValueError):
            report(self.a, self.b)

    def test_extra_stage(self):
        self.a[0]["stage_ns"].append(1)
        with self.assertRaises(ValueError):
            audit(self.a, False)

    def test_clock(self):
        self.b[21]["elapsed_ns"] = self.b[21]["submit_ns"]
        with self.assertRaises(ValueError):
            audit(self.b, True)

    def test_wrong_group(self):
        self.b[18]["group"] = 32
        with self.assertRaises(ValueError):
            audit(self.b, True)

    def test_counting_proofs_twice(self):
        self.a[9]["bytes"] += self.a[9]["proof"]
        with self.assertRaises(ValueError):
            audit(self.a, False)


if __name__ == "__main__":
    unittest.main()
