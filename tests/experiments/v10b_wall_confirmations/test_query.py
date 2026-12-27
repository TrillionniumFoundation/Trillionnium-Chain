"""Audit requested view metadata and new current-time confirmations."""
import unittest
import json
from itertools import groupby
import compare_now as m
from compare_now import c,HERE,S


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=c.collect(HERE/"observations")
        cls.full=m.report(cls.rows)

    def test_digest(self):
        self.assertEqual(self.full,json.loads((HERE/"summary.json").read_bytes()))
        self.assertEqual([x["all_queries"]["n"]for x in self.full["trials"]],[75,75,435,435])
        self.assertFalse(self.full["production"])
        self.assertEqual(sum(r["call_argument_checks"]for r in self.full["trials"]),768)

    def test_frames(self):
        for trial,row in zip(self.full["trials"],self.rows,strict=True):
            x=row[4]
            n=len(x["rows"])
            t=x["tail"]
            frames=t["elapsed_reads"]
            g=c.H.history(n,256)["timestamp"]
            clocks=[(h,g+10*n+w//S) for k,h,a,b,w in t["clocks"] if k=="read-start"]
            self.assertEqual(clocks,[(z[2],z[3])for z in frames])
            for role,batch,h,tick,confirmed,items,size,tag in frames:
                self.assertEqual(confirmed,h-batch>=6)
                self.assertEqual(items,256)
                self.assertGreaterEqual(tick+120,g+10*h)
                self.assertGreater(size,items)
                self.assertEqual(len(bytes.fromhex(tag)),32)
            info=trial["all_queries"]
            self.assertEqual(info["confirmed"],sum(z[4]for z in frames))
            self.assertEqual(info["bytes"],sum(z[6]for z in frames))
            self.assertEqual(info["equal"],sum(z[3]==g+10*z[2]for z in frames))

    def test_controls(self):
        for trial,row in zip(self.full["trials"],self.rows,strict=True):
            frames=row[4]["tail"]["elapsed_reads"]
            n=trial["blocks"]//16
            counts=trial["role_counts"]
            self.assertEqual(counts["active"]["n"],20*n)
            self.assertEqual(counts["active"]["confirmed"],10*n)
            self.assertEqual(counts["retiring"]["confirmed"],n)
            for k in ("old","new"):
                self.assertEqual(counts[k]["n"],7*n)
                self.assertEqual(counts[k]["confirmed"],n)
            ordered=sorted(frames,key=lambda a:(a[1],a[2]))
            for k,group in groupby(ordered,key=lambda a:(a[1],a[2])):
                part=list(group)
                self.assertEqual(len(set(z[3]for z in part)),len(set(z[7]for z in part)))
                self.assertEqual(len(set((z[4],z[5])for z in part)),1)

    def test_pairwise(self):
        for trial,row in zip(self.full["trials"],self.rows,strict=True):
            frames=row[4]["tail"]["elapsed_reads"]
            for pair in trial["paired"]:
                prev,next_=pair["roles"]
                old=[z for z in frames if z[0]==prev]
                new=[z for z in frames if z[0]==next_]
                self.assertEqual(len(old),len(new))
                self.assertEqual(pair["different"],sum(a[7]!=b[7]for a,b in zip(old,new,strict=True)))
                self.assertEqual(pair["different"],sum(a[3]!=b[3]for a,b in zip(old,new,strict=True)))


if __name__=="__main__":
    unittest.main()
