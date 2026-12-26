"""Check the layout control, data preservation, schedule and observed costs."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import unittest

import verify_layout as v
import layout_summary as s

SOURCE=None
DATA=v.HERE/"observations"


class Design(unittest.TestCase):
    def test_counterbalance(self):
        cases=list(v.cases())
        self.assertEqual(len(cases),10)
        for batch in (64,256):
            seq=[layout for name,b,n,pair,layout in cases if b==batch and n==128]
            self.assertEqual(seq[0],seq[3])
            self.assertEqual(seq[1],seq[2])
            self.assertNotEqual(seq[0],seq[1])
        for h in (48,128):
            rows=[x for x in v.schedule(128) if x[0]==h]
            self.assertEqual(Counter((slot,mask) for _,_,slot,mask in rows),
                             Counter({(s,m):4 for s in (0,1) for m in (0,4)}))
            for r in range(8):
                self.assertEqual(sorted(m for _,i,_,m in rows if r==i),[0,4])

    def test_fixture_dimensions(self):
        for n,total in [(16,72),(48,272),(128,792)]:
            self.assertEqual(sum(v.row_count(i) for i in range(1,n+1)),total)
        self.assertEqual(s.comparison(7_000_000,14_000_000),[7,14,2])

    def test_fresh_tables(self):
        pairs=[]
        for layout in v.LAYOUTS:
            db=sqlite3.connect(":memory:")
            try:
                db.execute(v.setup.DDL+(" WITHOUT ROWID" if layout=="keyed" else ""))
                rows=[(bytes([i]),f"account:{k}",b"12",b"13") for i in range(8) for k in range(4)]
                db.executemany("INSERT INTO deltas VALUES(?,?,?,?)",reversed(rows))
                db.commit()
                material=db.execute("SELECT block,key,before,after FROM deltas ORDER BY block,key").fetchall()
                self.assertEqual(material,rows)
                pairs.append(material)
            finally:
                db.close()
        self.assertEqual(*pairs)

    def test_original_source(self):
        if SOURCE is None:
            self.skipTest("specify --source to reconstruct the isolated V10b source")
        root=SOURCE.resolve()
        data=v.setup.candidate(root)
        v.setup.check_input(root,data)
        text=data[v.setup.SOURCE].decode()
        for anchor,hook in reversed(list(v.setup.changes())):
            self.assertTrue(hook.lstrip().startswith("#[cfg(test)]"))
            self.assertEqual(text.count(hook+anchor),1)
            text=text.replace(hook+anchor,anchor)
        self.assertEqual(v.digest(text.encode()),v.setup.ORIGINAL)
        self.assertEqual(text.count(v.setup.DDL+";"),1)
        tests=data[v.setup.prepare.PATH]
        self.assertTrue(tests.endswith(v.setup.module()))
        self.assertEqual(v.digest(tests[:-len(v.setup.module())]),v.setup.prepare.ORIGINAL)


class Evidence(unittest.TestCase):
    def test_exact_observations(self):
        trials=v.read(DATA)
        self.assertEqual(len(trials),10)
        self.assertEqual(sum(len(x[2]) for x in trials.values()),260)
        self.assertEqual(s.report(DATA),(v.HERE/"summary.json").read_bytes())
        self.assertTrue(all(p.stat().st_size<50_000 for p in DATA.iterdir()))

    def test_cross_checks(self):
        trials=v.read(DATA)
        key=list(trials)[0]
        obj={"layout":trials[key][0],"replay":{"sample":trials[key][1]}}
        for field in ("ddl","wr","journal","sync","plan","pages"):
            other=deepcopy(obj)
            other["layout"]["final"][field]=[] if field=="plan" else None
            with self.subTest(field=field),self.assertRaises(ValueError):
                v.raw_details(other,16,"rowid")
        other=deepcopy(obj)
        other["layout"]["inserts"][0][0]+=1
        with self.assertRaises(ValueError):
            v.raw_details(other,16,"rowid")
        trials[key][0]["logical"]="0"*64
        with self.assertRaises(ValueError):
            v.compare(trials)

    def test_raw_walk_identity(self):
        raw=(DATA/"smoke-rowid-table.z64").read_bytes()
        obj=json.loads(v.prior.decode(raw))
        reference=v.references()[64,16]
        v.walks(obj,16,reference)
        obj["factors"]["rows"][0][10][6]+=1
        with self.assertRaises(ValueError):
            v.walks(obj,16,reference)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    args,tail=p.parse_known_args()
    SOURCE=args.source
    unittest.main(argv=[__file__,*tail])
