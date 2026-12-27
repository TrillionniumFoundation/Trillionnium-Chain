"""Cross-check collector, original checker projections and scheduled clock accounting."""
import copy
import unittest
import successive as q
from successive import s,HERE,read
S=10**9


def plain(obj):
    out=copy.deepcopy(obj)
    for trial in out["trials"]:
        for _,_,x in trial["members"]:
            x.pop("checker",None)
    return out


class Series(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=s.collect(HERE/"observations")
        cls.original=read(HERE/"membership.json")
        cls.report=q.report(cls.rows)

    def test_receipt(self):
        self.assertEqual(self.report,plain(self.original))
        self.assertEqual(len(self.rows),10)
        self.assertEqual(sum(len(x["tail"]["switches"])for *_,x,_ in self.rows),42)
        self.assertEqual(q.m.G,S)
        self.assertFalse(self.original["production"])

    def test_coverage(self):
        tested=0
        for f in self.original["trials"]:
            for d,gaps,x in f["members"]:
                if f["max_binding_ns"]>S:
                    self.assertEqual(x,{"gamma_exceeded":True})
                    continue
                count=6 if gaps else 1
                self.assertEqual(len(x["window"]),count)
                self.assertEqual(x["present_at_release_due"],76 if gaps else 80)
                self.assertEqual(x["absent"],int(gaps and d==8*S))
                for v in x["checker"]:
                    self.assertEqual(v[2],count)
                    self.assertEqual(v[3],[])
                self.assertEqual(x["checker"][0],x["checker"][1])
                tested+=1
        self.assertEqual(tested,4)

    def test_absolute_clocks(self):
        for row,trial in zip(self.rows[2:],self.original["trials"],strict=True):
            x=row[4]
            t=x["tail"]["trace"]
            self.assertEqual(len(t),80)
            delays=[a[14]-(10*S+i*x["cadence"]) for i,a in enumerate(t)]
            self.assertEqual(max(delays),trial["worst_due"])
            self.assertEqual(max(a[8]-a[7] for a in t),trial["max_binding_ns"])
            for horizon in trial["plan"]["budgets"]:
                limit=horizon["deadline_ns"]
                self.assertEqual(sum(y>limit for y in delays),horizon["misses"])
                self.assertEqual(sum(a[14]-a[8]>limit for a in t),horizon["from_ready_misses"])

    def test_paired_bytes(self):
        self.assertEqual([x["mode"]for x in self.report["trials"]],
                         ["window","full","full","window","window","full","full","window"])
        for f in self.report["trials"]:
            self.assertEqual([t["height"]for t in f["handoffs"]],[135,151,167,183,199])
            self.assertEqual((f["written"],f["read"]),
                             (77879308,0)if f["mode"]=="full"else(20189005,13066880))
            for t in f["handoffs"]:
                self.assertEqual(t["save_ns"]+t["no_reader_ns"],t["all_ns"])
                self.assertEqual(t["no_reader_ns"],sum(t[k]for k in
                                 ("close_ns","open_ns","reconstruct_ns","recheck_ns")))

    def test_unchanged_views(self):
        for row in self.rows[2:]:
            x=q.joint.view_clock(row[4])
            if max(r[8]-r[7] for r in x["tail"]["trace"])>q.m.G:
                for gaps in (True,False):
                    with self.assertRaisesRegex(ValueError,"measured live binding interval"):
                        q.serial(x,6*S,gaps)
                continue
            a,ap,_=q.serial(x,6*S,False)
            b,bp,_=q.serial(x,6*S,True)
            self.assertEqual(ap,bp)
            def same(doc):
                return [{k:y for k,y in r.items()if k!="seq"}for r in doc["events"]if r.get("node")!="reader"]
            self.assertEqual(same(a),same(b))
            self.assertEqual(len(q.entry.series(a)),1)
            self.assertEqual(len(q.entry.series(b)),6)


if __name__=="__main__":
    unittest.main()
