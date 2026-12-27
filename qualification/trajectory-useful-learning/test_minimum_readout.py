import itertools
import struct
import unittest
from minimum_readout import nearest,verify


class TestMinimum(unittest.TestCase):
    def test_ties(self):
        cases = [(0,1,1<<150),(0x80000000,-1,1<<150),(2,3,1<<150),
                 (1<<23,(1<<24)-1,1<<150),(0x3f800000,(1<<24)+1,1<<24),
                 (0x3f800002,(1<<24)+3,1<<24),(0x40000000,(1<<25)-1,1<<24),
                 (0x7f7fffff,((1<<24)-1)<<104,1)]
        for w,n,d in cases:
            self.assertTrue(nearest(w,n,d))
            self.assertFalse(nearest(w^1,n,d))
        self.assertFalse(nearest(0x80000000,0,1))
        self.assertFalse(nearest(0x7f7fffff,((1<<25)-1)<<103,1))
        self.assertFalse(nearest(0x7f800000,1<<128,1))
        self.assertFalse(nearest(0xffc00000,-1,1))

    def test_small(self):
        # Independent two-row solve by determinants, including both signs and scales.
        for a,b,c,d in itertools.product(range(-2,3),repeat=4):
            det = a*d-b*c
            if not det:
                continue
            # Y=[1,-1], (A^-1 Y)^T=((d+b),-a-c)/det.
            n,m = d+b,-a-c
            raw = struct.pack("<ff",2*n/det if n else 0,2*m/det if m else 0)
            coef = ((n*d-m*c,-n*b+m*a),)
            self.assertTrue(verify(((a,b),(c,d)),((1,),(-1,)),1,coef,det*det,raw))

    def test_redundant(self):
        a,y = ((1,0),(1,0)),((1,),(1,))
        self.assertTrue(verify(a,y,0,((1,0),),1,struct.pack("<ff",1,0)))
        # Adding a nonzero orthogonal component keeps the two predictions but fails.
        self.assertRaises(ValueError,verify,a,y,0,((1,0),),1,struct.pack("<ff",1,1))
        self.assertRaises(ValueError,verify,a,((1,),(2,)),0,((1,0),),1,struct.pack("<ff",1,0))

    def test_edit(self):
        args = [((1,0,1),(0,1,1)),((1,-1),(2,-2)),0,((0,3),(0,-3)),3,
                struct.pack("<6f",0,1,1,0,-1,-1)]
        self.assertTrue(verify(*args))
        for i,bad in [(0,((True,0,1),(0,1,1))),(0,((0,1,1),(1,0,1))),
                      (1,((1,-1),(2,-3))),(2,True),(2,41),(3,((0,3),)),
                      (3,((0,3),(0,1<<1024))),(4,0),(4,1<<1024),
                      (5,args[-1][:-1]),(5,args[-1]+b"0")]:
            a = args.copy()
            a[i] = bad
            self.assertRaises(ValueError,verify,*a)
        for i in range(len(args[-1])):
            a = args.copy()
            wire = bytearray(a[-1])
            wire[i] ^= 1
            a[-1] = bytes(wire)
            self.assertRaises(ValueError,verify,*a)
