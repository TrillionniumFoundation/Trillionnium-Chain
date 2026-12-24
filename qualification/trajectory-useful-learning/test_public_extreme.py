"""Exact small games and historical aggregate checks. No raw trajectory required."""
from fractions import Fraction as F
from itertools import product
import json
from random import Random
import unittest
from unittest.mock import patch

import public_extreme as game
import public_extreme_run as run
from public_extreme_run import oracle

RESULT = "469123be3dc73dd2085faebd4f462c9bb9b90551f2df1aac8387ca159fda98c4"


def read(blocks,control=(0,0)):
    m = len(blocks[0]).bit_length()-1
    def score(d,ids,start,end):
        return [sum(blocks[d][i][start:end]) for i in ids]
    bounds = [[1]*len(b[0]) for b in blocks]
    screened = game.scan(m,bounds,control,score,True)
    full = game.scan(m,bounds,control,score,False)
    groups,phi,_ = run.quantify(m,screened,max(map(len,bounds)))
    run.compare(m,full,screened,groups,phi,max(map(len,bounds)))
    return screened,full,groups,phi


class Exact(unittest.TestCase):
    def test_all_two_chunk_edges(self):
        # One mask bit on each side. Row one and row seventeen vary independently.
        saved = 0
        for bits in product((0,1),repeat=8):
            raw = [[bits[j]]+[0]*15+[bits[j+1]] for j in range(0,8,2)]
            x0,x1,y0,y1 = map(sum,raw)
            states,full,pairs,phi = read([raw[:2],raw[2:]])
            expected = F(min(x0,y1)-min(x0,y0)+min(x1,y1)-min(x1,y0),2)
            self.assertEqual(phi,(expected,))
            self.assertEqual(pairs,{(i,j) for i,x in enumerate((x0,x1))
                                    for j,y in enumerate((y0,y1)) if x>y})
            saved += sum(t.rows-s.rows for s,t in zip(states,full))
        self.assertGreater(saved,0)

    def test_all_two_by_two_binary_games(self):
        for cells in product((0,1),repeat=8):
            blocks = [[[v] for v in side] for side in (cells[:4],cells[4:])]
            _,_,_,phi = read(blocks)
            self.assertEqual(phi,oracle.minimum(cells[:4],cells[4:])[2:])

    def test_different_lengths_and_shifted_control(self):
        stream = Random(49015)
        for _ in range(40):
            panels = [[[stream.randrange(2) for _ in range(n)] for _ in range(8)] for n in (35,49)]
            control = (16,27)
            _,_,_,phi = read(panels,control)
            scores = [[sum(z)-c for z in p] for p,c in zip(panels,control)]
            self.assertEqual(phi,oracle.minimum(*scores)[3:])

    def test_observed_incumbent_is_unsafe(self):
        # One exact y=1 cannot prove that every y is >=1. The partial other y can be 0.
        a,b = (game.Prefix.initial(1,[1],0) for _ in range(2))
        a.add([0,1],0,1,[1,0])
        b.add([0],0,1,[1])
        self.assertEqual(max(a.upper),b.lower[0])
        self.assertRaises(ValueError,game.identify,a,b)
        self.assertEqual(game.active(a,b,True),([],[1]))
        b.add([1],0,1,[0])
        self.assertEqual(game.identify(a,b),({(0,1)},1))

    def test_ambiguous_before_last_read(self):
        worlds = []
        for y in ((0,1),(1,0)):
            a,b = (game.Prefix.initial(1,[1]*17,0) for _ in range(2))
            a.add([0,1],0,16,[1,1])
            b.add([0,1],0,16,[0,0])
            self.assertRaises(ValueError,run.quantify,1,(a,b),17)
            a.add([0,1],16,17,[0,0])
            b.add([0,1],16,17,list(y))
            worlds.append(run.quantify(1,(a,b),17)[1][0])
        self.assertEqual(worlds,[1,-1])

    def test_discarded_rows_do_not_determine_airline(self):
        z = [0]*16
        worlds = []
        for tail in (0,1):
            a,b = [[z+[0],z+[tail]],[[1]*17,[1]*17]]
            partial,full,pairs,phi = read((a,b))
            self.assertEqual(partial[0].offsets,[16,16])
            self.assertEqual((pairs,phi),(set(),(F(),)))
            worlds.append(oracle.minimum(*(s.lower for s in full))[0])
        self.assertEqual(worlds,[0,1])

    def test_no_external_prior_needed(self):
        with patch.object(run.native.observed.prior,"_sealed",side_effect=AssertionError):
            self.assertEqual(read([[[1],[1]],[[0],[1]]])[3],(F(1),))


class Validity(unittest.TestCase):
    def test_hist_conflicting_actions_and_abstention(self):
        x,y = (0,)*64,(1,)+(0,)*63
        keys,hist = game.histogram([x,x,x,y],[0,1,1,0],[[0],[1,2,3]],2,6)
        self.assertEqual(keys,[x,y])
        self.assertEqual(hist,[(3,2),(1,0)])
        self.assertEqual(sum(map(max,hist)),4)
        self.assertLess(sum(map(max,hist)),6)

    def test_lex_and_label_limits(self):
        x,y = (0,)*64,(0,)*63+(1,)
        self.assertEqual(game.histogram([y,x],[0,1],[[0],[1]],2,2)[0],[x,y])
        for groups in ([[0],[0]],[[0]],[[0,1],[]],[[False],[1]]):
            self.assertRaises(ValueError,game.histogram,[x,y],[0,1],groups,2,2)
        for arg in (([x,y],[0,1],1),([x,y],[0,-1],2),([x,y],[True,0],2),
                    ([x,(1,)*63],[0,1],2),([x,(2,)*64],[0,1],2)):
            self.assertRaises(ValueError,game.histogram,*arg[:2],[[0],[1]],2,arg[2])

    def test_bad_or_duplicate_block_unchanged(self):
        s = game.Prefix.initial(1,[1]*17,0)
        for args in (([0,1],0,1,[1,2]),([1,0],0,1,[1,1]),([0,0],0,1,[0,1]),
                     ([0],0,17,[0]),([0],1,2,[0]),([0],0,1,[True]),([1],0,1,[])):
            self.assertRaises(ValueError,s.add,*args)
        self.assertEqual(s.rows,0)
        s.add([1],0,1,[1])
        self.assertRaises(ValueError,s.add,[1],0,1,[1])
        s.upper[0] -= 1
        self.assertRaises(ValueError,s.verify)

    def test_dense_support_refuses(self):
        a,b = (game.Prefix.initial(7,[1],0) for _ in range(2))
        for s,v in ((a,1),(b,0)):
            s.add(list(range(128)),0,1,[v]*128)
        self.assertRaises(ValueError,game.identify,a,b)


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = run.HERE/"public_extreme_results.json"
        assert run.cpu.digest(path) == RESULT
        cls.row = json.loads(path.read_bytes())

    def test_sealed_inputs(self):
        record = self.row
        self.assertEqual(record["plan"],game.PLAN)
        self.assertEqual(record["sources"],run.pins())
        summaries = [record["screen_result"][k] for k in run.bench.ROLES]
        self.assertEqual(run.previous(record["full_limits"],summaries),record["audit"])
        self.assertEqual([s["strict_pairs"] for s in summaries],[66,0])
        self.assertEqual([s["exact_zeros"] for s in summaries],[0,12])
        for s in summaries:
            self.assertEqual(s["positive"]+s["negative"],s["strict_signs"])
            self.assertEqual(float(F(s["hit_fraction"])),s["unit_hit_probability"])

    def test_timing_recheck(self):
        file = run.HERE/"public_extreme_recheck.json"
        self.assertEqual(run.cpu.digest(file),"67339e40e5eb62555c8b22ded426a99066e2395d7b75d658c7deb5f492412eea")
        record = json.loads(file.read_bytes())
        self.assertEqual(record["source"],RESULT)
        self.assertTrue(record["equal_except_times"])
        self.assertEqual(set(record["recheck_work"]),set(self.row["work"])-{"binary"})
        for side in (self.row["work"],record["recheck_work"]):
            for name in record["recheck_work"]:
                work = side[name]
                self.assertEqual(work["cpu_ns"],work["analyst_ns"]+1000*work["children_us"])
                self.assertGreater(work["wall_ns"],0)

    def test_work_accounting(self):
        work = self.row["work"]
        self.assertEqual(work["shared_fit"]["regional_masks"],8192)
        self.assertEqual(work["legacy_spots"]["expanded_winners"],35420)
        self.assertEqual(work["original_consumer_and_inventory"]["logits"],119493)
        for name in ("screen","full"):
            w = work[name]
            pieces = [a for t in w["coverage"].values() for a in t.values()]
            self.assertEqual(sum(a["untouched"] for a in pieces),0)
            self.assertEqual(sum(a["rows"] for a in pieces),w["scored"])
            self.assertEqual(w["stdout_bytes"],w["scored"]+4)
            self.assertEqual(w["pipe_bytes"],w["stdin_bytes"]+w["stdout_bytes"])
            self.assertEqual(w["coordinates"],sum(t["airline"]["rows"]*15+t["retail"]["rows"]*16
                                                   for t in w["coverage"].values()))
        self.assertEqual(work["full"]["scored"]-work["screen"]["scored"],868222)

    def test_research_only(self):
        self.assertEqual(self.row["previous_decision"],"Aborted")
        self.assertEqual(self.row["new_independent_groups"],0)
        self.assertIsNone(self.row["real_beneficiary"])
        for flag in ("admission","credit","reward","production","consensus"):
            self.assertIs(self.row[flag],False)


if __name__ == "__main__":
    unittest.main()
