import unittest
from fractions import Fraction as Q
from itertools import product
from residual_minor import obstruction,inverse


class Minor(unittest.TestCase):
    def test_identity_strict(self):
        m = [[int(i==j) for j in range(5)] for i in range(5)]
        def ask(e):
            return obstruction(4,list(range(5)),list(range(5)),m,[[e]*5]*5)
        self.assertEqual(ask(Q(1,6)),("excluded",Q(5,6)))
        self.assertEqual(ask(Q(1,5)),("unknown",1))
        # At equality subtract the constant 1/5 matrix. Rank is now four.
        self.assertIsNone(inverse([[v-Q(1,5) for v in row] for row in m]))

    def test_nonsymmetric_bounds(self):
        a = [[0,2],[3,4]]
        e = [[Q(1,9),Q(1,9)],[Q(1,7),0]]
        tag,bound = obstruction(1,[0,1],[0,1],a,e)
        self.assertEqual(tag,"excluded")
        self.assertEqual(bound,Q(4,27)+Q(1,21))
        self.assertEqual(obstruction(1,[1,0],[1,0],a,e),(tag,bound))
        for sign in product((-1,1),repeat=4):
            g = [[a[i][j]+e[i][j]*sign[i*2+j] for j in range(2)] for i in range(2)]
            self.assertNotEqual(g[0][0]*g[1][1],g[0][1]*g[1][0])

    def test_unknown_exists(self):
        a = [[1,0],[0,0]]
        self.assertEqual(obstruction(1,[0,1],[0,1],a,a),("unknown",None))
        self.assertEqual(obstruction(0,[0],[0],a,[[0]]),("excluded",0))

    def test_fail_closed(self):
        for v in (False,True,0.,float('inf'),Q(1,2**1025),2**1025,"1"):
            with self.assertRaises(ValueError):
                obstruction(0,[0],[0],[[v]],[[0]])
        for pos in ([-1],[False],[0,0],[1],[]):
            with self.assertRaises(ValueError):
                obstruction(0,pos,[0],[[1]],[[0]])
        with self.assertRaises(ValueError):
            obstruction(0,[0],[0],[[1]],[[-1]])
        with self.assertRaises(ValueError):
            obstruction(1,[0,0],[1,0],[[1,0],[1,0]],[[1,0],[1,0]])
