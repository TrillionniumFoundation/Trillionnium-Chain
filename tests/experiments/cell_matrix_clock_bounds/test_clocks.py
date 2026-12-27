"""Cross-check every extremum by all corners and all small integer offsets."""
from itertools import product
import json
import unittest
import clock_map as m


class Bounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=[m.load(p)for p in m.folders()]
        cls.summary=m.report(m.folders())
        cls.bands=cls.summary["common"]

    def test_identity(self):
        self.assertEqual(self.summary,json.loads((m.HERE/"summary.json").read_bytes()))
        self.assertEqual(self.summary["brackets"],41)
        self.assertFalse(self.summary["production"])

    def test_saturated(self):
        for h,(a,b)in self.bands.items():
            items=[row for marks in self.rows for row in marks.values()if row["host"]==h]
            for k,admitted in ((a-1,False),(a,True),(b,True),(b+1,False)):
                ok=all(row["begin"]<=row["a"]-k<=row["b"]-k<=row["end"]for row in items)
                self.assertEqual(ok,admitted)

    def test_all_corners(self):
        for i,marks in enumerate(self.rows):
            for op,phase in (("parent","P"),("child","C")):
                rec=marks[op if op in marks else "restore"]
                requests=[marks["read"+str(j)+phase]for j in range(3)]
                start=min(x["begin"]for x in requests)
                values=[]
                for selected in product(*self.bands.values()):
                    offset=dict(zip(self.bands,selected,strict=True))
                    last=max(r["b"]-offset[r["host"]]for r in requests)
                    values.append([last-start,rec["b"]-offset["reader"]-start,
                                   rec["a"]-offset["reader"]-last])
                for name,col in zip(("ready","finish","after_last_source"),zip(*values),strict=True):
                    self.assertEqual(self.summary["trials"][i][phase][name],[min(col),max(col)])

    def test_small(self):
        n=0
        for seq in product(product(range(3),range(3,6)),repeat=3):
            marks=[dict(host="k",lo=a,hi=b)for a,b in seq]
            feasible=[k for k in range(-2,9)if all(a<=k<=b for a,b in seq)]
            self.assertEqual([min(feasible),max(feasible)],m.fit(marks)["k"])
            n+=1
        self.assertEqual(n,729)


if __name__=="__main__":
    unittest.main()
