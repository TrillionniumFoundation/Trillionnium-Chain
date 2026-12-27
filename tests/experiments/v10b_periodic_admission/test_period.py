"""Independent finite-state checks of periodic and one-pass deadline decisions."""
import itertools
from pathlib import Path
import unittest
import period as m


def exact(a,w,b,lead,spacing,budget):
    # Idle time at the beginning of a request is clamped, relative to that request.
    producer=0
    consumer=max(b-lead,0)
    seen=set()
    one=None
    while (producer,consumer) not in seen:
        seen.add((producer,consumer))
        for x,y in zip(a,w,strict=True):
            producer+=x
            consumer=max(producer,consumer)+y
            if consumer>budget:
                return False if one is None else one,False
            producer=max(0,producer-spacing)
            consumer=max(0,consumer-spacing)
        one=True
    return True,True


class Periodic(unittest.TestCase):
    def test_state_space(self):
        cases=0
        for n in (1,2,3):
            for v in itertools.product((1,3),repeat=2*n):
                a,w=v[:n],v[n:]
                for b in (0,4,8):
                    for lead in (1,3):
                        for d in range(2,10):
                            f,_=m.frontier(a,w,b,lead,d,False)
                            r,_=m.frontier(a,w,b,lead,d)
                            self.assertEqual(r,m.binary(a,w,b,lead,d))
                            for p in range(9):
                                want=exact(a,w,b,lead,p,d)
                                self.assertEqual((f is not None and f<=p,r is not None and r<=p),want)
                                cases+=1
        self.assertEqual(cases,36288)

    def test_mixed_path(self):
        # A local burst around the cycle boundary can bind more tightly than either mean.
        a=[1,1,1,4,4]
        w=[4,1,1,1,1]
        cut,reason=m.frontier(a,w,0,0,6)
        self.assertEqual(cut,4)
        self.assertEqual(m.frontier(a,w,0,0,6,False)[0],3)
        self.assertEqual(reason[1:4],[3,4,5])
        self.assertEqual(reason[0],"path")
        self.assertEqual(cut,m.binary(a,w,0,0,6))

    def test_endpoint(self):
        self.assertIsNone(m.frontier([1],[2],6,4,3)[0])
        self.assertEqual(m.frontier([1],[2],5,4,3)[0],2)
        self.assertIsNone(m.worst([1],[2],5,4,1))
        self.assertEqual(m.worst([1],[2],5,4,2),3)
        self.assertEqual(m.frontier([1],[2],5,4,3,False)[0],0)

    def test_invalid(self):
        for a,w in [([],[]),([1,1],[1]),([2],[0]),([0],[5]),([1.0],[3])]:
            with self.assertRaises(ValueError):
                m.frontier(a,w,0,0,6)

    def test_archive(self):
        import cycles
        self.assertEqual(cycles.report(),cycles.r.read(Path(__file__).with_name("result.json")))


if __name__=="__main__":
    unittest.main()
