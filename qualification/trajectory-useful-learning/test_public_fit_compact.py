from itertools import product
from random import Random
from unittest import TestCase
import public_fit_compact as a


class Compact(TestCase):
    def test_limit(self):
        for n in range(1,8):
            for row in product(range(3),repeat=n):
                encoded = a.pack(row)
                self.assertEqual(a.unpack(encoded,n),list(row))
                if n%5:
                    with self.assertRaises(ValueError):
                        a.unpack(encoded[:-1]+bytes([encoded[-1]+3**(n%5)]),n)
        for p,n in ((b"",1),(b"\x00",0),(b"\xff",5),(b"\xf3",5)):
            with self.assertRaises(ValueError):
                a.unpack(p,n)

    def test_assignment(self):
        rng = Random(4)
        for n in (1,5,16,23,91,109,991):
            keys = sorted(rng.randbytes(32) for _ in range(n))
            owner = [rng.randrange(3) for _ in keys]
            payload = a.build(keys,owner,[2,1,0])
            fn = a.load(payload)
            self.assertEqual([fn(k,None)[0] for k in keys],owner)
            newer = [(y+int(i%4==0))%3 for i,y in enumerate(owner)]
            delta = a.changes(keys,owner,newer)
            next_fn = a.update(fn,delta)
            self.assertEqual([next_fn(k,None)[0] for k in keys],newer)
            self.assertEqual([fn(k,None)[0] for k in keys],owner)
            self.assertEqual(sorted(next_fn(rng.randbytes(32),None)),[0,1,2])
            for bad in (payload[:-1],payload+b"x",b"D"+payload[1:]):
                with self.assertRaises(ValueError):
                    a.load(bad)
            for bad in (delta[:-1],delta+delta[1:],b"T"):
                with self.assertRaises(ValueError):
                    a.update(fn,bad)

    def test_no_solution(self):
        with self.assertRaises(ValueError):
            a.layout([bytes(32)]*2)
        with self.assertRaisesRegex(ValueError,"did not peel"):
            a.layout([bytes(32),bytes(31)+b"X"])

    def test_charge(self):
        for x,y,z,w in product(range(10),repeat=4):
            interval = a.crossing(x,y,z,w)
            for n in range(1,15):
                yes = bool(interval and n>=interval[0] and (interval[1] is None or n<=interval[1]))
                self.assertEqual(yes,x+y*n<z+w*n)
