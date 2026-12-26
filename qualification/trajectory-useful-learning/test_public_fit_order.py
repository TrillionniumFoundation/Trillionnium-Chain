from collections import Counter
from fractions import Fraction as F
from itertools import permutations
from unittest import TestCase

from public_fit_order import adjacent,ahead,history_mean,pairing
from public_fit_order_run import arrangements,client
from public_fit_dispatch import ASK,MISS


class Exact(TestCase):
    def test_moments(self):
        for n in range(2,8):
            ranks = [[0,1,2],[2,1,0],[1,0,2],[0,2,1],[2,0,1],[0,1,2],[1,2,0]][:n]
            labels = [1,1,2,0,0,0,1][:n]
            null = pairing(ranks,labels)
            items = list(permutations(range(n)))
            cols = []
            for p in items:
                pos = [ranks[i].index(y)+1 for i,y in zip(p,labels,strict=True)]
                cols.append(dict(first=pos.count(1),lookups=sum(pos)))
            for key in null:
                row = null[key]
                xs = [c[key] for c in cols]
                mean = F(sum(xs),len(items))
                var = sum((v-mean)**2 for v in xs)/len(items)
                self.assertEqual((mean,var),(F(row["mean"]),F(row["variance"])))
                count = sum((v<=xs[0] if key=="lookups" else v>=xs[0]) for v in xs)
                self.assertLessEqual(F(count,len(items)),F(row["cantelli"]))
                self.assertEqual(sum(row["cyclic"].values()),n)
            sums = Counter()
            for p in items:
                for j,i in enumerate(p):
                    last = labels[p[j-1]] if j else None
                    sums["matches"] += labels[i]==last
                    rank = [k for k in ranks[i] if k!=last]
                    if last is not None:
                        rank.insert(0,last)
                    sums["first"] += rank[0]==labels[i]
                    sums["lookups"] += 1+rank.index(labels[i])
            self.assertEqual(adjacent(labels)["expectation"],str(F(sums.pop("matches"),len(items))))
            self.assertEqual({k:str(F(v,len(items))) for k,v in sums.items()},history_mean(ranks,labels))

    def test_feedback(self):
        events = []
        class Shard:
            def __init__(self,i):
                self.i = i

            def ask(self,msg):
                seq,key = ASK.unpack(msg)
                events.append((self.i,seq))
                return MISS.pack(seq,1)+b"where" if self.i==key[0] else MISS.pack(seq,0)
        peers = [Shard(i) for i in range(3)]
        packets = [(bytes([i])*32,()) for i in (2,2,0,1)]
        result = client(peers,packets,"last",lambda key,x:[0,1,2])
        self.assertEqual([x[3] for x in result],[[0,1,2],[2,0,1],[2,0,1],[0,1,2]])
        self.assertEqual(events,[(0,0),(1,0),(2,0),(2,1),(2,2),(0,2),(0,3),(1,3)])

    def test_input(self):
        self.assertRaises(ValueError,ahead,[0,1,1],2)
        self.assertRaises(ValueError,ahead,[0,1,2],3)
        self.assertEqual(ahead((1,0,2),2),[2,1,0])
        for v in arrangements(10,"x","consumer").values():
            self.assertEqual(sorted(v),list(range(10)))
