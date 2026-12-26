from fractions import Fraction as F
from itertools import product
import unittest
import public_retry_pairs as p


class RetryTests(unittest.TestCase):
    def test_prefix_events(self):
        # Saturate success counts only after each prefix has passed its threshold.
        def succeeds(x):
            a = [0]*948
            b = [0]*29
            for out,counts,ends in ((a,x[:3],[939,943,947]),(b,x[3:],[26,27,28])):
                for k,n in zip(ends,counts):
                    out[k] = n
            # Success with b late failures allowed requires enough early
            # successes at 947 - 4*b AND enough late successes at 26+b.
            return any(947-4*j-sum(a[:948-4*j])>=936
                       and 26+j-sum(b[:27+j])>=26 for j in range(3))
        patterns = p.patterns()
        for x in product(range(13),range(5),range(5),range(4),range(2),range(2)):
            covered = any(all(i>=j for i,j in zip(x,w)) for w in patterns)
            self.assertEqual(not succeeds(x),covered,x)

    def test_budget(self):
        for a,b in product(range(50),repeat=2):
            self.assertEqual(8374*a+33330*b<=96089,a+4*b<=11)

    def test_critical(self):
        k,m = p.certificate()
        self.assertEqual(k,F(104215,12))
        self.assertEqual(m,F(1051,8))
        bound = F(1,20)/k
        self.assertEqual(p.tight(bound),F(19,20))
        self.assertLess(p.tight(bound+F(1,10**10)),F(19,20))
        self.assertGreater(p.tight(F(1,10**6)),F(99,100))

    def test_reject_bad_certificate(self):
        with self.assertRaises(ValueError):
            p.certificate(costs={**p.COVER,(0,0):F(1,67)})
        with self.assertRaises(ValueError):
            p.certificate(masses={**p.PACK,19:7})
        with self.assertRaises(ValueError):
            p.tight(F(1,1000))
