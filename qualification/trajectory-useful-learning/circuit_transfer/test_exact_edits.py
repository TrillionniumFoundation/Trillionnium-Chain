from itertools import product
from fractions import Fraction as F
import unittest

from exact_edits import dot,legal,project,Q,rival


class ExactEdits(unittest.TestCase):
    def test_direct_and_oblique(self):
        self.assertEqual(project([((0,1),0),((0,1),1)],2),("C",None))
        self.assertEqual(project([((1,0),0),((0,1),0),((1,1),1)],2),("D",None))
        self.assertEqual(project([((1,1),1)],2),(1,(F(1,2),F(1,2))))

    def test_tiny_rivals(self):
        for x in product(range(2),repeat=3):
            if not any(x):
                continue
            for target in range(-2,3):
                rows=[(x,target)]
                _,u=project(rows,3)
                lower=dot(u,u)
                for value in range(1,7):
                    if value-1-lower>=1:
                        continue
                    vectors=product(range(-2,3),repeat=3)
                    strictly_better=any(dot(y,y)<value and dot(x,y)==target for y in vectors)
                    self.assertEqual(rival(rows,u,value)[0],strictly_better)

    def test_boundary(self):
        row=[((1,1),Q)]
        self.assertTrue(legal((0,0),(0,Q),row))
        self.assertFalse(legal((0,0),(0,Q-1),row))
        self.assertFalse(legal((8*Q,0),(0,Q),row))
        self.assertFalse(legal((0,0),(0,Q+1),[((1,1),Q+1)]))
