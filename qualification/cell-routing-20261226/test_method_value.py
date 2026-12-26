from copy import deepcopy
from fractions import Fraction as F
from itertools import combinations
import os
from pathlib import Path
import random
import unittest

from edit_game import solve,dot
from method_value import load,counts,normals,rays,strict,evaluate,collapse,scenarios,NAMES


class Prices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load(Path(os.environ["PUBLIC_METHODS"]))
        cls.loss = counts(cls.doc)

    def test_independent_geometry(self):
        rng = random.Random(52835)
        for n in (3,4):
            for _ in range(5):
                z = {i:[rng.randrange(10) for j in range(n)] for i in range(5)}
                for key in z:
                    u = normals(z,key)
                    ref = set()
                    for rows in combinations(u,n-1):
                        v = solve([*rows,[1]*n],[0]*(n-1)+[1])
                        if v and all(dot(v,r)>=0 for r in u):
                            ref.add(tuple(v))
                    self.assertEqual({tuple(F(k,sum(p)) for k in p) for p in rays(u)},ref)

    def test_duplicates(self):
        z = {"a":[0,1,0],"b":[0,1,0],"c":[2,2,2]}
        u = normals(z,"a")
        self.assertEqual(len(rays(u)),3)
        self.assertIsNone(strict(u,rays(u)))
        self.assertEqual(rays(normals(z,"c")),[])

    def test_mutations(self):
        for field in ("wrong","perfect","exact","balanced","n","groups"):
            v = deepcopy(self.doc)
            v["results"][NAMES[0]+"/self"][field] += 1
            with self.assertRaises(ValueError):
                counts(v)

    def test_prices(self):
        panel = scenarios(self.loss)
        for k,item in panel.items():
            a = collapse(self.loss["logged"],k=="coupled")
            b = collapse(self.loss["self"],k=="coupled")
            for name,z in (("logged",a),("student",b)):
                doc = item[name]
                for key,rec in doc["cells"].items():
                    p = rec["interior"]
                    if p:
                        self.assertGreater(min(p),0)
                        self.assertTrue(all(dot(p,z[key])<dot(p,row) for h,row in z.items() if h!=key))
                witness = doc["worst"]
                p = witness["price"]
                picked = witness["selected"]
                self.assertEqual(dot(p,z[picked]),min(dot(p,t) for t in z.values()))
                self.assertEqual(F(witness["supremum"]),
                                 F(dot(p,b[picked])-min(dot(p,t) for t in b.values()),sum(p)))
        self.assertEqual(panel["coupled"]["logged"]["worst"]["supremum"],"522")

    def test_unit_price(self):
        p = [1,1,1,1]
        for v in self.loss.values():
            coupled = collapse(v,True)
            for k,(a,b,c,d) in v.items():
                self.assertEqual(sum(coupled[k]),dot(p,v[k])+c)

    def test_interior_example(self):
        a,b = [collapse(self.loss[k],True) for k in ("logged","self")]
        p = [64*10000+930,41*10000+83,5707]
        best = lambda tab:min((dot(p,v),k) for k,v in tab.items())[1]
        self.assertEqual(best(a),"bp/bp")
        self.assertEqual(best(b),"never")
        self.assertGreater(F(dot(p,b[best(a)])-dot(p,b[best(b)]),sum(p)),470)
