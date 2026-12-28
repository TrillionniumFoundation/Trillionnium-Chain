"""Tiny positive tests with duplicated members and a retained-reader rollback."""
from hashlib import sha256
from pathlib import Path
import sys,tempfile,unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from snapshots import Snapshots


def make(head):
    group=[b'abcd']*9+[head]
    wire=b'HCT1\0\n'+b''.join(bytes([i])+len(data).to_bytes(2,'big')+sha256(data).digest()
                                for i,data in enumerate(group))
    return sha256(wire).hexdigest(),wire,{sha256(b).hexdigest():b for b in group}


class TestSnapshots(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.a,self.wa,self.data=make(b'v1')
        self.b,self.wb,other=make(b'v2')
        self.data.update(other)
        self.path=Path(self.tmp.name)/'db.sqlite'
        self.s=Snapshots(self.path,capacity=8,chunk=2,slots=2,readers=3)
        self.addCleanup(self.s.close)

    def fill(self):
        while self.s.prefetch(lambda k,a,n:self.data[k][a:a+n]):
            self.s.commit_one()

    def test_one_copy_many_positions(self):
        self.assertTrue(self.s.prepare(self.a,self.wa))
        self.assertEqual(self.s.state()['reserved'],6)
        self.assertTrue(self.s.prepare(self.b,self.wb))
        self.assertEqual(self.s.state()['reserved'],8)
        self.assertIsNone(self.s.publish(self.a))
        self.fill()
        self.assertEqual(self.s.tally['verified'],8)
        self.assertEqual(self.s.publish(self.a),1)
        with self.s.acquire() as reader:
            for i in range(9):
                self.assertEqual(reader.read(i,2,2),b'cd')
        self.assertEqual(self.s.publish(self.b),2)
        self.assertEqual(self.s.state()['reserved'],6)

    def test_explicit_rollback_without_refetch(self):
        self.s.prepare(self.a,self.wa)
        self.fill()
        self.assertEqual(self.s.publish(self.a),1)
        with self.s.acquire() as old:
            self.s.prepare(self.b,self.wb)
            self.fill()
            self.assertEqual(self.s.publish(self.b),2)
            with self.s.acquire() as middle:
                self.assertTrue(self.s.prepare(self.a,self.wa))
                self.assertEqual(self.s.publish(self.a),3)
                self.assertEqual(self.s.publish(self.a),3)
                with self.s.acquire() as newest:
                    self.assertEqual([r.epoch for r in (old,middle,newest)],[1,2,3])
                    self.assertEqual([r.read(9,0,2) for r in (old,middle,newest)],
                                     [b'v1',b'v2',b'v1'])
                self.assertEqual(self.s.tally['received'],8)
            self.assertEqual(self.s.state()['reserved'],6)
        self.assertEqual([r[1] for r in self.s.history()],[self.a,self.b,self.a])


if __name__=='__main__':
    unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout,verbosity=2))
