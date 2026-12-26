"""Check treatment design, fixture arithmetic, archives, and optionally the source projection."""
import argparse
from collections import Counter
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
import re
import unittest

import verify_delta as v
import summarize as s

SOURCE=None
DATA=v.HERE/"observations"


def erase(text):
    # Independently erase the method wrappers, the two calls inside temporary
    # expressions and the miss branch. Preserve the original operations.
    text=text.removeprefix("mod observed {\nuse super::super::super::super::*;\n").removesuffix("}\n")
    text=re.sub(r"let tick(\d+)=meter\.begin\(\1\);\n", "", text)
    text=re.sub(r"\nmeter\.finish\((\d+),tick\1\);", "", text)
    text=re.sub(r"\n +meter\.finish\((\d+),tick\1\);", "", text)
    # Round-trip the precise expression inside each block. Do not substitute
    # a hardcoded expression, which could conceal an altered operation.
    text=re.sub(r"while let Some\(row\) = \{\s*let value=([^;]+);\s*value\s*\} \{",
                r"while let Some(row) = \1 {",text)
    text=re.sub(r"let candidate = \{\s*let value=([^;]+);\s*value\s*\};\s*let leaf = match candidate",
                r"let leaf = match \1",text)
    text=re.sub(r"None => \{\s*let value=([^;]+);\s*value\s*\},",
                r"None => \1,",text)
    return re.sub(r"measured_(\w+)\(meter(?::&super::Meter)?,",r"\1(",text)


class Design(unittest.TestCase):
    def test_balance(self):
        records=list(v.schedule(128))
        self.assertEqual(len(records),128)
        self.assertEqual(len(list(v.schedule(16))),8)
        for height in (48,128):
            slots=[[m for h,r,i,m in records if (h,r)==(height,rnd)] for rnd in range(8)]
            for pos in zip(*slots,strict=True):
                self.assertEqual(sorted(pos),list(range(8)))
            self.assertEqual(Counter((a,b) for row in slots for a,b in zip(row,row[1:])),
                             Counter(permutations(range(8),2)))
            self.assertEqual(Counter(j//8%2 for j,x in enumerate(records) if x[0]==height and x[2]==0),
                             Counter({0:4,1:4}))

    def test_fixture_arithmetic(self):
        # Simulate value presence, including the owner's creation upon first maturity.
        owner=False
        rows=present=0
        for h in range(1,129):
            shapes=[(True,True),(False,True)]  # supply and reward
            if (h-1)%16<10:
                shapes += [(True,True)]*4
            if h>20:
                shapes += [(True,False),(owner,True)]
                owner=True
            rows+=len(shapes)
            present+=sum(a+b for a,b in shapes)
            for misses in (0,rows):
                k=h+1
                self.assertEqual(v.calls(h,rows,misses),
                                 [k,k+rows,rows,present,present,rows,misses,rows,rows,k,k,k])
            if h in (16,48,128):
                self.assertEqual((rows,present),{16:(72,128),48:(272,467),128:(792,1347)}[h])

    def test_disjoint(self):
        self.assertEqual(sorted(i for xs in s.GROUPS.values() for i in xs),list(range(12)))
        # A ratio of medians would be 4/3 for this pairing.
        self.assertEqual(s.paired([2,4,24],[1,3,12]),[2,1.33333,2])

    def test_reader_projection(self):
        if SOURCE is None:
            self.skipTest("specify --source for byte comparison with a detached V10b checkout")
        root=SOURCE.resolve()
        raw=(root/v.setup.PARENT).read_bytes()
        self.assertEqual(v.digest(raw),v.setup.INPUT)
        self.assertEqual(v.digest(v.setup.module(raw)),v.setup.ADDED)
        self.assertEqual(v.digest(v.setup.candidate(root)),v.setup.PATCHED)
        src=raw.decode()
        blocks=[]
        for k in ("fn visit_deltas","fn stored_delta_root_observed","fn verify_record",
                  "pub(super) fn verify_history_with_readback"):
            begin=src.index(k+"(")
            blocks.append(src[begin:src.index("\n}",begin)+3])
        measured=v.setup.observed(src)
        self.assertEqual(erase(measured),"".join(blocks))
        self.assertEqual(Counter(re.findall(r"meter\.begin\((\d+)\)",measured)),Counter(map(str,range(12))))
        self.assertEqual(Counter(re.findall(r"meter\.finish\((\d+),",measured)),Counter(map(str,range(12))))


class Evidence(unittest.TestCase):
    def test_observations(self):
        data=list(v.read(DATA))
        self.assertEqual([(b,n,len(xs)) for b,n,xs in data],[(64,16,1),(64,128,2),(256,128,2)])
        self.assertEqual(sum(len(row) for _,_,xs in data for rounds in xs.values() for row in rounds.values()),264)
        self.assertEqual(s.report(DATA),(v.HERE/"summary.json").read_bytes())

    def test_distinguishes_measurements(self):
        rows=json.loads(v.prior.decode((DATA/"smoke-stages.z64").read_bytes()))
        refs=v.references()[64,16]
        v.parse_run(rows,refs,16)
        def changed(select,path):
            cp=deepcopy(rows)
            row=next(r for r in cp["rows"] if r[3]==select)
            node=row
            for k in path[:-1]:
                node=node[k]
            node[path[-1]]+=1
            return cp
        for mask,path in [(0,[11,0,0]),(2,[11,0,2]),(3,[11,0,4]),(3,[11,1,6]),
                          (7,[6]),(6,[9,4]),(4,[10,9]),(5,[10,19]),(1,[2])]:
            with self.subTest(mask=mask,path=path):
                with self.assertRaises(ValueError):
                    v.parse_run(changed(mask,path),refs,16)
        cp=deepcopy(rows)
        r=next(r for r in cp["rows"] if r[3]==2)
        r[11][1][0]=r[10][20]+1
        with self.assertRaises(ValueError):
            v.parse_run(cp,refs,16)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    args,tail=parser.parse_known_args()
    SOURCE=args.source
    unittest.main(argv=[__file__,*tail])
