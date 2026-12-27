import struct
import unittest
from checked_rows import CheckedRows


def row(code):
    return tuple(4 if code>>i&1 else -4 for i in range(8))


class Tests(unittest.TestCase):
    def setUp(self):
        self.a = tuple(tuple(int(i==j) for j in range(8)) for i in range(8))
        self.table = b"".join(struct.pack("<8f",*row(i)) for i in range(256))
        self.ok = CheckedRows(self.a,0,self.a,1,self.table)

    def test_exhaustive(self):
        for i in range(256):
            y = tuple((v,) for v in row(i))
            self.assertTrue(self.ok.check(self.a,y,0,self.table[32*i:32*i+32]))
            self.assertRaises(ValueError,self.ok.check,self.a,y,0,struct.pack("<8f",*row(i^1)))

    def test_identity(self):
        x = self.a
        y = tuple((4,)*28 for _ in x)
        wire = struct.pack("<8f",*row(255))*28
        self.assertTrue(self.ok.check(x,y,0,wire))
        for a in (x[:-1],x[::-1],((True,)+x[0][1:],)+x[1:],((0,)*8,)+x[1:]):
            self.assertRaises(ValueError,self.ok.check,a,y,0,wire)
        for invalid in [False,1]:
            self.assertRaises(ValueError,self.ok.check,x,y,invalid,wire)
        for b in [wire[:-1],wire+b"x",bytearray(wire)]:
            self.assertRaises(ValueError,self.ok.check,x,y,0,b)
        for v in (3,4.0,True):
            self.assertRaises(ValueError,self.ok.check,x,((v,)*28,)+y[1:],0,wire)

    def test_prepare(self):
        x,t = self.a,self.table
        for v in [t[:-1],t+b"x",bytes(len(t)),t[::-1],t[:-1]+bytes([t[-1]^1])]:
            self.assertRaises(ValueError,CheckedRows,x,0,x,1,v)
        for q in (x[::-1],x[:-1],((1<<1016,)*8,)+x[1:]):
            self.assertRaises(ValueError,CheckedRows,x,0,q,1,t)
        self.assertRaises(ValueError,CheckedRows,x,0,x,True,t)
        self.assertRaises(ValueError,CheckedRows,((0,),),0,((1,),),1,bytes(8))
