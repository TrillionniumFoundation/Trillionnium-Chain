import unittest
from candidate_overlay import (BASE, UPSTREAM, REPLAY, RESEARCH, MATCHER, MIXED,
                               oid, read, join)


class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base,cls.pr,cls.replay,cls.study = (read(k) for k in (BASE,UPSTREAM,REPLAY,RESEARCH))

    def test_reconstruct(self):
        result = join(self.base,self.pr,self.replay,self.study)
        self.assertEqual(oid(result),MIXED)
        self.assertEqual(result[MATCHER],self.replay[MATCHER])

    def test_no_matcher_reversion(self):
        changed = dict(self.replay)
        changed[MATCHER] = self.pr[MATCHER]
        with self.assertRaises(ValueError):
            join(self.base,self.pr,changed,self.study)

    def test_no_mode_change(self):
        changed = dict(self.study)
        name = b"qualification/cell-routing-20261226/review_risk.py"
        mode,obj = changed[name]
        changed[name] = b"100755" if mode==b"100644" else b"100644",obj
        with self.assertRaisesRegex(ValueError,"integrated file tree"):
            join(self.base,self.pr,self.replay,changed)

    def test_no_additional_source(self):
        with self.assertRaises(ValueError):
            join(self.base,self.pr,self.replay,{**self.study,b"unexpected":self.study[MATCHER]})

    def test_no_silent_omission(self):
        changed = dict(self.study)
        del changed[b"qualification/cell-routing-20261226/review_risk.py"]
        with self.assertRaises(ValueError):
            join(self.base,self.pr,self.replay,changed)


if __name__=="__main__":
    unittest.main()
