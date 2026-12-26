from unittest import TestCase
from random import Random
from math import prod
from paired_alphabet import rank,unrank,size,pack,unpack,width


class Alphabet(TestCase):
    def test_enumeration(self):
        for n in range(18):
            for full in (True,False):
                seen=set()
                for a in range(n+1):
                    for c in range(n-a+1):
                        head=(a,n-a-c,c)
                        for h in (range(c,n-a+1) if full else [None]):
                            for s in (range(n+1) if full else [None]):
                                row=head+(h,s) if full else head
                                code=rank(n,full,row)
                                self.assertEqual(unrank(n,full,code),row)
                                seen.add(code)
                self.assertEqual(seen,set(range(size(n,full))))

    def test_ends(self):
        for n in (0,1,70,8122,16384,28864,53440,65535):
            for full in (False,True):
                r=size(n,full)
                for k in {0,r//2,r-1}:
                    self.assertEqual(rank(n,full,unrank(n,full,k)),k)
                self.assertRaises(ValueError,unrank,n,full,r)
                self.assertRaises(ValueError,unrank,n,full,-1)

    def test_arbitrary_mixed_blocks(self):
        rng=Random(166079)
        for _ in range(128):
            schedule=[(rng.randrange(65536),bool(rng.randrange(2))) for _ in range(rng.randrange(50))]
            rows=[unrank(n,f,rng.randrange(size(n,f))) for n,f in schedule]
            raw=pack([(n,f,x) for (n,f),x in zip(schedule,rows,strict=True)])
            self.assertEqual(unpack(schedule,raw),rows)
            product=prod(size(n,f) for n,f in schedule)
            self.assertEqual(len(raw),width(product))
            self.assertLessEqual(product,256**len(raw))
            if len(raw):
                self.assertGreater(product,256**(len(raw)-1))
            self.assertRaises(ValueError,unpack,schedule,b"\0"+raw)

    def test_invalid(self):
        self.assertRaises(ValueError,unpack,[(1,True)],bytes([8]))
        self.assertRaises(ValueError,unpack,[(0,False)],bytes([0]))
        self.assertRaises(ValueError,size,65536,True)
        for row in [(1,0,1,1,0),(0,0,1,0,0),(1,0,0,1,0),(0,1,0,0,2),
                    (False,0,1,1,0),(0,1,-1,1,0),(0,1,0)]:
            self.assertRaises(ValueError,rank,1,True,row)
        self.assertEqual(width(1),0)
        self.assertEqual(width(256),1)
        self.assertEqual(width(257),2)
