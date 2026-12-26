"""Shape tests only. Real journal acceptance requires the native probe."""
import unittest

from public_prefix import encoded,check,HEAD,EXPORT


class Prefix(unittest.TestCase):
    def sample(self,n):
        scope = bytes(range(32))
        record = bytes(20)+scope+bytes(1377)+scope if n else b""
        root = scope if n else bytes(32)
        return [n,scope,record,encoded(HEAD,n,root),encoded(EXPORT,n,root)]

    def test_forms(self):
        for i in (0,1,2,32):
            row = self.sample(i)
            check(*row)
            self.assertNotEqual(row[3],row[4])
            with self.assertRaises(ValueError):
                check(*row[:3],row[4],row[3])

    def test_sidecars(self):
        for n in (0,1,32):
            for side in (3,4):
                for j in range(84):
                    row = self.sample(n)
                    raw = bytearray(row[side])
                    raw[j] ^= 1
                    row[side] = bytes(raw)
                    with self.assertRaises(ValueError):
                        check(*row)

    def test_scope_and_sizes(self):
        for ix,z in [(1,bytes(32)),(1,b""),(2,b""),(2,bytes(1460)),(0,2)]:
            row = self.sample(1)
            row[ix] = z
            with self.assertRaises(ValueError):
                check(*row)

    def test_limited_role(self):
        row = self.sample(1)
        row[2] = row[2][:100]+b"x"+row[2][101:]
        check(*row)  # structural agreement alone is insufficient
