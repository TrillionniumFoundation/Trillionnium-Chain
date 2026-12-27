"""Cross-check every measured turn and every declared membership result."""
import copy
import unittest
import schedule as q
from schedule import S,HERE,read


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=q.o.collect(HERE/"observations")
        cls.original=read(HERE/"summary.json")
        cls.r=q.full(cls.rows)

    def test_summary(self):
        full=copy.deepcopy(self.original)
        n=0
        for t in full["projections"]["trials"]:
            for d,gaps,row in t["members"]:
                if t["max_binding_ns"]>S:
                    self.assertEqual(row,{"gamma_exceeded":True})
                    continue
                count=6 if gaps else 1
                self.assertIn(row["present_at_release_due"],(76,77)if gaps else(80,))
                a,b=row.pop("checker")
                self.assertEqual(a,b)
                self.assertEqual(a[2:],[count,[]])
                n+=1
        self.assertEqual(n,28)
        self.assertEqual(self.r,full)

    def test_read_amplification(self):
        for row in self.rows[2:]:
            tape=row[4]["tail"]
            turns=tape["switches"]
            h=[t["height"]for t in turns]
            self.assertEqual(h,[135,151,167,183,199])
            seen=[t["walked"]for t in turns]
            self.assertEqual(seen,[j-128 for j in h])
            self.assertEqual(sum(seen),8*len(h)**2-len(h))
            size=sum(packet[2]*sum(j>=packet[0]for j in h)for packet in tape["trace"])
            self.assertEqual(size,sum(t["read_total"]for t in turns))
            self.assertEqual(sum(t["historical_bytes"]for t in turns),13066880)
            self.assertEqual(size-13066880,3533740)

    def test_pairs(self):
        p=self.r["paired"]
        self.assertEqual([x["first"]for x in p],["repeat","reuse","reuse","repeat"])
        for f in p:
            delta=f["reuse_minus_repeat"]
            self.assertLess(delta["cpu"],0)
            self.assertLess(delta["wall"],0)
        self.assertEqual(sum(x["reuse_minus_repeat"]["worst"]<0 for x in p),3)
        self.assertEqual(sum(x["reuse_minus_repeat"]["longest_gap"]<0 for x in p),2)

    def test_clocks(self):
        self.assertEqual([r["label"]for r in self.r["observed"]if not r["eligible"]],["turn-3"])
        for r,t in zip(self.r["observed"],self.rows[2:],strict=True):
            trace=t[4]["tail"]["trace"]
            self.assertEqual(r["misses"],0)
            self.assertTrue(r["scheduled_ok"])
            self.assertEqual(r["worst"],max(z[14]-(10+j)*S for j,z in enumerate(trace)))
            self.assertEqual(r["cut_binding"],sum(z[8]-z[7]for z in trace if z[0]%16==7))
            self.assertEqual(r["additional_native_producer_calls"],25 if r["mode"]=="reuse"else 35)
        self.assertEqual(self.r["qualification"],"HOLD_NO_GO")
        self.assertFalse(self.r["production"])


if __name__=="__main__":
    unittest.main()
