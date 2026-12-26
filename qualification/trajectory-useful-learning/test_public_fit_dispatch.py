import unittest
from public_fit_dispatch import (Router,VERSION,QUERY,ORDER,pack_shard,unpack_shard,
                                 location,break_even,decoder,label_free,average)


class Dispatch(unittest.TestCase):
    def test_break_even(self):
        for a in range(5):
            for b in range(5):
                for c in range(5):
                    for d in range(5):
                        n = break_even(a,b,c,d)
                        for i in range(1,18):
                            self.assertEqual(n is not None and i>=n,
                                             all(a+j*b < c+j*d for j in range(i,30)))

    def test_short_index_is_not_an_answer(self):
        key = bytes(range(32))
        table = bytes([5,2,0,1])+key[:3]+b"\x00"+key[:3]+b"\x01"
        fn = decoder(table)
        self.assertEqual(fn(key,[]),[0,1,2])
        self.assertEqual(fn(b"a"*32,[]),[2,0,1])
        with self.assertRaises(ValueError):
            decoder(table+table[4:8])

    def test_withdraw_and_replace(self):
        q = Router()
        tag = VERSION.pack(1)
        request = b"Q"+QUERY.pack(1,0,bytes(32),*[0]*256,8)
        self.assertEqual(q.execute(request),b"X"+tag)
        install = b"I"+tag+bytes([0,2,1,0])
        q.execute(install)
        self.assertEqual(q.execute(request),ORDER.pack(1,0,2,1,0))
        q.execute(b"X"+tag)
        self.assertEqual(q.execute(request),b"X"+tag)
        with self.assertRaises(ValueError):
            q.execute(install)
        q.execute(b"I"+VERSION.pack(2)+bytes([0,0,1,2]))
        self.assertEqual(q.execute(request),b"X"+tag)

    def test_document_locations(self):
        r = dict(file="public.rs",id="47"*32,source_content_sha256="22"*32)
        raw = pack_shard([r])
        self.assertEqual(unpack_shard(raw),{bytes.fromhex("22"*32):location(r)})
        for bad in (raw[:-1],raw+raw):
            with self.assertRaises(ValueError):
                unpack_shard(bad)

    def test_ties(self):
        model = dict(base=[[0]*257]*3,router=[[0]*257]*3,deltas=[[[0]*257]*3]*3)
        self.assertEqual(label_free([0]*256+[8],model),[0,1,2])
        self.assertEqual(average({0:[1],1:[3,3]}),2)
