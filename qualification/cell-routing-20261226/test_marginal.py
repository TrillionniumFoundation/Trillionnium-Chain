import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from marginal import metric, peers, read, stream, transition, verify


class TestMarginal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["PUBLIC_TRIALS"])

    def test_report(self):
        self.assertEqual(verify(self.root),
                         json.loads(Path(__file__).with_name("marginal.json").read_text()))

    def test_source(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp)/"attribution.json"
            file.write_bytes((self.root/file.name).read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"input pin"):
                read(file.parent,"attribution")

    def test_accounting(self):
        for field in ("wire_bytes","messages","dense_bytes","star_rank0_estimate"):
            record = read(self.root,"peer_first")["retail"]
            record["runs"][-1][field] -= 1
            with self.assertRaises(ValueError):
                peers(record,7405,16)

    def test_rank(self):
        record = read(self.root,"peer_first")["airline"]
        ranks = record["runs"][-1]["per_rank"]
        ranks[1]["rank"] = 0
        with self.assertRaisesRegex(ValueError,"rank"):
            peers(record,1798,15)

    def test_confusion(self):
        for row in ([0,0,[[0,0,0]]],[0,4,[[0,3,2]]],[1,2,[[True,1,1]]]):
            with self.assertRaises(ValueError):
                metric([row],1,1)

    def test_eligibility(self):
        record = read(self.root,"attribution")["airline"]["restricted"]
        record["accepted_trials"] += 1
        with self.assertRaisesRegex(ValueError,"terminal"):
            stream(record,30)

    def test_heterogeneity(self):
        report = verify(self.root)
        self.assertFalse(report["eligible_for_payment"])
        for d in ("airline","retail"):
            for v in report[d]["quality"]["sources"].values():
                self.assertGreater(v["last"]["gain_pp"],0)
                self.assertFalse(v["all_strictly_better"])
        self.assertLess(report["airline"]["quality"]["sources"]["claude"]["shapley_pp"],0)

    def test_pairing(self):
        with self.assertRaisesRegex(ValueError,"pairing"):
            transition([0,1],[1])


if __name__=="__main__":
    unittest.main()
