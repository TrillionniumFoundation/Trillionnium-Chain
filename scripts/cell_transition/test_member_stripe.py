"""No model bytes or shape files are required."""
import unittest

from member_stripe import ALL, SCOPES, NAMES, digest, manifest, parse, parts, encode, recover


class TestScopes(unittest.TestCase):
    def setUp(self):
        self.data = [bytes([j+1])*(j+1) for j in ALL]
        self.rows = [(j,len(v),digest(v)) for j,v in enumerate(self.data)]

    def test_exact_cover(self):
        for m in range(len(NAMES)):
            units = parts(m,self.rows)
            self.assertEqual(len(units),(10,1,4)[m])
            self.assertEqual(sum(n for k,group,n in units),55)
            self.assertEqual(parse(m,manifest(m,self.rows)),self.rows)

    def test_locality(self):
        for m in (0,2):
            for group in SCOPES:
                units = parts(m,[self.rows[i] for i in group])
                self.assertEqual(tuple(i for k,g,n in units for i in g),group)
                for k,g,n in units:
                    self.assertEqual(k,digest(manifest(m,[self.rows[i] for i in g])))

    def test_version_delta(self):
        updated = self.rows[:-1]+[(9,10,digest(b'q'*10))]
        for m in range(len(NAMES)):
            old = {k for k,g,n in parts(m,self.rows)}
            changed = [(g,n) for k,g,n in parts(m,updated) if k not in old]
            self.assertEqual(len(changed),1)
            self.assertEqual(changed[0][1],55 if m==1 else 10)

    def test_all_two_survivors(self):
        for m in range(len(NAMES)):
            for k,group,n in parts(m,self.rows):
                src = b''.join(self.data[i] for i in group)
                pieces = encode(src)
                self.assertEqual(sum(map(len,pieces)),(3*n+1)//2)
                for missing in range(3):
                    reads=[]
                    surviving={d:pieces[d] for d in range(3) if d!=missing}
                    def pull(d,off,size):
                        reads.append(size)
                        return surviving[d][off:off+size]
                    self.assertEqual(recover(n,missing,pull),src)
                    self.assertEqual(sum(reads),n)


if __name__ == '__main__':
    unittest.main()
