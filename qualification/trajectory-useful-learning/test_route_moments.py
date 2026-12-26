from itertools import combinations, product
import unittest
from route_moments import Space,example


class Identified(unittest.TestCase):
    def test_all_binary_tables(self):
        s=Space([1,2,3])
        for scores in product([0,1],repeat=5):
            terms=s.coefficients(scores)
            for t,y in zip(s.trees,scores,strict=True):
                self.assertEqual(y,sum(z for a,z in terms.items() if set(a)<=set(t)))
            w=s.witness(scores)
            k=w["order"]
            self.assertEqual(k,max(map(len,terms),default=0))
            if not k:
                self.assertEqual(scores,(w["constant"],)*5)
                continue
            j=s.labels.index(w["maxima"])
            for d in range(k):
                for group in combinations([1,2,3],d):
                    self.assertEqual(0,sum(sign for i,sign in s.signs[j]
                                           if set(group)<=set(s.trees[i])))

    def test_signed_and_irregular(self):
        s=Space([1,2,4,5,8,9])
        for i,key in enumerate(s.labels):
            scores=[-3+7*int(set(key)<=set(t)) for t in s.trees]
            self.assertEqual(s.coefficients(scores),{():-3,key:7} if key else {():4})
        f=s.grades([(1<<1,2),(1<<8,-1)])
        terms=s.coefficients(f)
        self.assertEqual(f,tuple(sum(z for k,z in terms.items() if set(k)<=set(t)) for t in s.trees))

    def test_four_layers_independent_reconstruction(self):
        s=Space(range(1,16))
        self.assertEqual(example(4)["parity_gap"],"1/128")
        scores=[(n*73)%41-19 for n in range(677)]
        c=s.coefficients(scores)
        self.assertEqual(sum(s.dimensions().values()),677)
        self.assertEqual([sum(v for a,v in c.items() if set(a)<=set(t)) for t in s.trees],scores)
        self.assertEqual(s.dimensions()[2],71)

    def test_invalid(self):
        for nodes in ((1,4),(1,1),(False,),range(1,17)):
            with self.assertRaises(ValueError):
                Space(nodes)
        with self.assertRaises(ValueError):
            Space([1,2]).grades([(1<<7,1)])
        with self.assertRaises(ValueError):
            Space([1]).coefficients([1,False])
        self.assertEqual(Space([]).witness([0]),dict(order=0,constant=0))
