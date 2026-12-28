"""Normal point sequences for the same-clock two-process accounting tool."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paired_transfer import interval, split


def point(time):
    return [time - 1, time // 2, time // 3, time]


def sample(deadline, read=85, end=99, reply=True):
    return {
        "client_origin": 1000,
        "server_origin": 1000,
        "client": list(map(point, [1, 10, read, end])),
        "server": list(map(point, [18, 74])),
        "complete_reply": reply,
        "deadline": deadline,
    }


class Clocks(unittest.TestCase):
    def test_documented_example(self):
        path = Path(__file__).with_name("example_transfer.json")
        row = json.loads(path.read_text(encoding="utf-8"))[0]
        self.assertEqual(split(row), split(sample(101)))

    def test_complete(self):
        x = split(sample(101))
        self.assertEqual(list(x["within_request"].values()), [9, 8, 56, 11, 14])
        self.assertEqual(x["charged"], 98)
        self.assertEqual(x["client_all"]["process"], 49)
        self.assertEqual(x["server_dispatch_through_prepared"]["process"], 28)

    def test_every_cut_in_one_series(self):
        for deadline in range(1, 102):
            x = split(sample(deadline))
            counts = [0] * 5
            for t in range(1, min(99, deadline)):
                counts[sum(t >= x for x in (10, 18, 74, 85))] += 1
            self.assertEqual(counts, list(x["within_request"].values()))

    def test_natural_completion_after_window(self):
        x = split(sample(58, 62, 62, False))
        self.assertEqual(x["charged"], 57)
        self.assertEqual(x["server_after_deadline"], 16)
        self.assertEqual(x["whole_client_after_deadline"], 4)
        self.assertEqual(x["within_request"]["service"], 40)
        self.assertEqual(x["server_dispatch_through_prepared"]["wall"], 56)

    def test_brackets(self):
        x = interval([100, 30, 18, 105], [140, 60, 42, 145])
        self.assertEqual(x["wall_less_process"], 10)
        self.assertEqual(x["residual_bracket"], [5, 15])


if __name__ == "__main__":
    unittest.main()
