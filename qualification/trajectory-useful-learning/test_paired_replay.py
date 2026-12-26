import unittest
from paired_replay import evaluate,build,experiments,Trace


class Replay(unittest.TestCase):
    def test_scalar(self):
        s=Trace(None)
        for i in (4,5):
            x=evaluate(*experiments()[i],517+i,build(),s,4,4)
            self.assertGreaterEqual(x["frames"],64)
            self.assertLessEqual(x["pairs"],4*build()["pairs"])
            self.assertLessEqual(sum(x["unanimous"].values()),4)
            self.assertGreaterEqual(sum(x["any"].values()),4)
        self.assertEqual(s.n%28,0)
