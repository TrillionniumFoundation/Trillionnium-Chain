"""Cross-check statistics against the ungrouped original rows."""
import unittest
from inputs import D,load,read,PLAN
import cost


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all=load()[2:]
        cls.doc=cost.main()

    def test_schedule(self):
        self.assertEqual([[r[1],r[2]]for r in self.all],PLAN)
        for j in (454,459):
            pairs=[r for r in self.doc["process_pairs"]if r["index"]==j]
            self.assertEqual([x["first"]for x in pairs],[100,25,25,100])
            self.assertEqual(sorted(i for a in pairs for i in a["ids"]),[r[0]for r in self.all if r[1]==j])

    def test_ranks(self):
        for size in range(1,63):
            observations=list(range(1,size+1))[::-1]
            for q in range(1,101):
                v=cost.rank(observations,q)
                self.assertLess((v-1)*100,q*size)
                self.assertGreaterEqual(v*100,q*size)

    def test_rows(self):
        for group in self.doc["groups"]:
            index,pct=group["index"],group["quota"]
            rows=[r for i,k,p,c,s in self.all if (k,p)==(index,pct)for r in s]
            for data in group["values"]:
                if index==459:
                    arms=(0,1)
                    fields={"wall":"elapsed_ns","thread":"thread_cpu_ns"}
                    records=[r for r in rows if r["kind"]=="root" and r["accounts"]==data["accounts"]
                             and (r["temperature"]=="warm")==data["warm"]]
                else:
                    arms=("original","current")
                    fields={"wall":"elapsed_ns"}
                    records=[r for r in rows if r.get("case")==data["case"]]
                for label,key in fields.items():
                    a,b=([r[key]for r in records if r["arm"]==arm]for arm in arms)
                    self.assertEqual(len(a),len(b))
                    x=data[label]
                    self.assertEqual(x["base"]["n"],len(a))
                    self.assertEqual(x["current"]["n"],len(b))
                    self.assertEqual(x["wins"],sum(left>right for left,right in zip(a,b,strict=True)))
                    self.assertEqual(x["ratio_of_sums"],round(sum(a)/sum(b),6))
                    if label=="wall":
                        self.assertEqual(sum(r["wins"]for r in data["by_first"]),x["wins"])

    def test_independent_scopes(self):
        self.assertFalse(self.doc["whole_node_performance_qualified"])
        self.assertFalse(self.doc["independent_hosts"])
        self.assertEqual(self.doc,read(D/"summary.json"))


if __name__=="__main__":
    unittest.main()
