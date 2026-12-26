import unittest
import numpy as np
import public_transport_native as n


class TransportNative(unittest.TestCase):
    def setUp(self):
        self.rows = [(bytes([(j+i)%2 for j in range(64)]),i%3) for i in range(64)]
        self.matrix = n.observations(self.rows)

    def test_roundtrip(self):
        self.assertNotEqual(n.identity("visibility"), n.identity("codec"))
        raw = n.compact(self.matrix)
        self.assertEqual(len(raw),2340)
        self.assertTrue(np.array_equal(n.restore(raw),self.matrix))
        for size in (1,2,15,63):
            a = n.observations(self.rows[:size])
            self.assertTrue(np.array_equal(n.restore(n.compact(a)),a))

    def test_invalid(self):
        invalid = [self.matrix[:-1],self.matrix.astype(float),self.matrix*2]
        for i,j,v in [(0,1,2),(2,2,1),(4,64,32+1),(65,64,0),(66,7,-1)]:
            x = self.matrix.copy()
            x[i,j] = v
            invalid.append(x)
        for x in invalid:
            with self.assertRaises(ValueError):
                n.compact(x)
        raw = n.compact(self.matrix)
        for item in (raw[:-1],raw+b"x",bytes(len(raw)),bytes([65])*len(raw)):
            with self.assertRaises(ValueError):
                n.restore(item)

    def test_ridge(self):
        matrix = n.observations([(bytes(64),1)]*4)
        weights = n.solve(matrix)
        self.assertEqual(weights,[[0]*65,[0]*64+[n.Q//2],[0]*65])

    def test_rows(self):
        for rows in ([],[(bytes(63),1)],[(bytes([2])*64,1)],[(bytes(64),True)],[(bytes(64),3)]):
            with self.assertRaises(ValueError):
                n.observations(rows)
