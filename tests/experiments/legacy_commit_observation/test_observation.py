"""Source, coverage, interval and restart checks."""
import json
import unittest
from build import STORE, altered
from measure import ORDER
from verify import ROOT, HERE, single, boundary, calculate


def rows(name):
    return [json.loads(s) for s in (HERE/(name+".jsonl")).read_text().splitlines()]


class Legacy(unittest.TestCase):
    def test_controls(self):
        cases = rows("64")
        for i,entry in enumerate(cases):
            arm = ORDER[i//4][i%4]
            self.assertEqual("commit_wall" in single(entry,64,arm),arm==3)

    def test_commit_syntax(self):
        old = (ROOT/STORE).read_text()
        new = altered(ROOT)[STORE]
        for token in ["tx.commit()", "observation.finish_sql_result", "commit_result?",
                      "transaction_result?", "reorg_post_write_readback("]:
            self.assertGreater(old.count(token),0)
            self.assertEqual(old.count(token), new.count(token))

    def test_missing_commit(self):
        row = rows("64")[2]
        row["after"]["sites"]["atomic"][0] -= 1
        with self.assertRaises(ValueError):
            single(row,64,3)

    def test_incomplete_cpu(self):
        row = rows("256")[2]
        row["after"]["sites"]["admission_persistence"][3] = 1
        with self.assertRaises(ValueError):
            single(row,256,3)

    def test_wrong_generation(self):
        data = rows("checkpoints")
        data[0][0][-1] = 0
        with self.assertRaises(ValueError):
            boundary(rows("reference"),data)

    def test_order_balance(self):
        for pos in zip(*ORDER):
            self.assertEqual(sorted(pos),[0,0,1,1,2,2,3,3])

    def test_complete(self):
        self.assertEqual(calculate()["clean_reopens"],32)


if __name__ == "__main__":
    unittest.main()
