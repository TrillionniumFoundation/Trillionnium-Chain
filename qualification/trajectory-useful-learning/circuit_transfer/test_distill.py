from fractions import Fraction as Q
from itertools import product
import unittest

from distill import shares, consistency, reply_audit, BIND, SCENES


class Distill(unittest.TestCase):
    def test_conservation_and_permutation(self):
        for r,a,b,s in product([Q(x,3) for x in range(4)], repeat=4):
            v = shares((r,a,b,s))
            w = shares((r,b,a,s))
            self.assertEqual(sum(v["order"]), s-r)
            for k in ("order","initial","final"):
                self.assertEqual(v[k][::-1],w[k])
        with self.assertRaises(ValueError):
            shares((Q(0),Q(0),Q(0),Q(2)))

    def test_average_positive_harmful_last(self):
        v = shares([Q(0),Q(1),Q(1),Q(2,3)])
        self.assertEqual(v["order"],(Q(1,3),Q(1,3)))
        self.assertEqual(v["final"],(-Q(1,3),-Q(1,3)))

    def test_errors(self):
        x = dict(right_tool=2,right_reply=4,false_tool=1,missed_tool=2,wrong_tool=1,hits=6,
                 gain_tool=0,lost_tool=0,gain_reply=0,lost_reply=0,changed=0,full="3/5",tools="2/5",reads=10)
        consistency(x,x,10,5,1,6,10)
        for k,z in (("right_tool",3),("lost_tool",1),("reads",9),("wrong_tool",-1),("tools","7/6")):
            with self.assertRaises(ValueError):
                consistency({**x,k:z},x,10,5,1,6,10)

    def test_padding_and_identity(self):
        lock = dict(probes={t:3 for t in SCENES},requests=list(range(4)),votes=list(range(4)))
        jobs = [dict(role=i,terminal="succeeded",code=0,complete=True,request=i,response=i,payload=10,
                     cpu_ns=1,bytes=14,script_bytes=200) for i in range(4)]
        receipt = dict(independent_owners=False,profile="hepta-public-votes-v1",jobs=jobs,
                       lock=BIND["probe_lock.json"])
        self.assertEqual(reply_audit(lock,receipt)["responses"],60)
        for k,v in (("payload",8),("complete",False),("request",1),("code",1),("response",3)):
            copy = [{**jobs[0],k:v}]+jobs[1:]
            with self.assertRaises(ValueError):
                reply_audit(lock,{**receipt,"jobs":copy})
