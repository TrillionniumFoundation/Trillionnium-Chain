import json
import unittest

from summarize import HERE, analyze, read


class Check(unittest.TestCase):
    def setUp(self):
        self.rows = list(map(json.loads, (HERE / "resident2.jsonl").read_text().splitlines()))
        self.roster = json.loads((HERE / "../tcp/roster.json").read_text())

    def test_balanced(self):
        record = read()
        self.assertEqual(record["actions"], {"adopt": 64, "no_update": 64})
        self.assertEqual(record["independent_operators"], 0)

    def refuses(self, rows):
        with self.assertRaises(ValueError):
            analyze(rows, self.roster)

    def test_no_drops_or_reordering(self):
        self.refuses(self.rows[:-1])
        self.refuses(list(reversed(self.rows)))
        self.refuses(self.rows[:4]*32)

    def test_version_and_outputs(self):
        first = self.rows[0]
        for changes in (dict(used=first["parent"]), dict(max_abs=1.e-6), dict(max_abs=float("nan")),
                        dict(candidate=first["parent"]), dict(unique_chunks=67), dict(refs=131)):
            self.refuses([{**first, **changes}, *self.rows[1:]])
        self.rows[4]["used"] = self.rows[4]["candidate"]
        self.refuses(self.rows)

    def test_accounting(self):
        first = self.rows[0]
        for changes in (dict(suppliers=2), dict(downloaded=0), dict(us=0), dict(requests=513),
                        dict(connections=True), dict(cached_chunks=1)):
            self.refuses([{**first, "cold": {**first["cold"], **changes}}, *self.rows[1:]])
        self.rows[0]["update"]["cached_chunks"] = 65
        self.refuses(self.rows)


if __name__ == "__main__":
    unittest.main()
