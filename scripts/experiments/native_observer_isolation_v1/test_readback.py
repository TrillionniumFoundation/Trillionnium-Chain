import json
import unittest

from readback import HERE, SRC, report, summarize
from replay import names, read_result


class TestReadback(unittest.TestCase):
    def test_actual(self):
        result = report()
        self.assertEqual([result["discovery.jsonl"][k]["failed_rounds"] for k in ("2", "1")], [5, 0])
        self.assertEqual([result["paired.jsonl"][k]["failed_rounds"] for k in ("shared", "isolated")], [6, 0])
        self.assertEqual([result["paired.jsonl"][k]["cases"] for k in ("shared", "isolated")], [300, 300])

    def test_incomplete(self):
        rows = list(map(json.loads, (HERE / "paired.jsonl").read_text().splitlines()))
        for revised in (rows[1:], rows[::-1], rows + [rows[0]]):
            with self.assertRaises(ValueError):
                summarize(revised)
        for field, value in [("processes", 15), ("target", "0" * 64), ("cases", []), ("failures", ["x"])]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                summarize([{**rows[0], field: value}] + rows[1:])

    def test_exact(self):
        case = names(SRC)[0]
        row = f"test {case} ... FAILED\ntest result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 14 filtered out;"
        self.assertEqual(read_result(row, 101, [case]), [case])
        for output, code in [(row, 0), (row + "\n" + row, 101), (row.replace("14 filtered", "0 filtered"), 101),
                             (row.splitlines()[0], 101), ("", 0)]:
            with self.assertRaises(ValueError):
                read_result(output, code, [case])


if __name__ == "__main__":
    unittest.main()
