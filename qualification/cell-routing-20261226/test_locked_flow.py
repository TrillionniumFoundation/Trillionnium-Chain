"""Frozen offer masks, both pair orders, tight continuations and malformed records."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import permutations
import random
from unittest import TestCase

from locked_flow import BAD,BASE,INDEX,MASKS,POS,Flow,capacity,load,verified


def push(flow,k,n):
    source,mask = k.split("/")
    return flow.push(source,int(mask),n)


class FrozenFlow(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load()
        cls.clean = Flow(cls.doc)

    def check_prefix(self,flow,history,previous):
        self.assertTrue(all(a>=b for a,b in zip(flow.paid,previous,strict=True)))
        # Rebuild all counterfactual budgets directly from the immutable inputs.
        w = [sum(flow.games[k].worth[s]*n for k,n in history) for s in range(16)]
        self.assertEqual(flow.game.worth,tuple(w))
        m1,m8 = w[13]-w[12],w[11]-w[3]
        left = max(F(0),w[9]-m1-m8)
        for s in MASKS:
            pay = sum(flow.paid[INDEX[s,i]] for i in BASE if i&s)
            self.assertEqual(w[s]-pay,left if s==9 and not flow.closed else 0)
        if left and not flow.closed:
            self.assertEqual([flow.paid[INDEX[9,i]] for i in (1,8)],[m1,m8])
        if not flow.closed:
            self.assertEqual(left,2*flow.pending[BAD])

    def test_every_single_and_both_pair_orders(self):
        self.assertEqual((len(self.clean.games),len(self.clean.pair)),(105,48))
        for k,g in self.clean.games.items():
            flow = deepcopy(self.clean)
            inc = push(flow,k,1)
            self.assertEqual(inc,flow.single[k])
            self.check_prefix(flow,[(k,1)],(0,)*32)
            before = flow.paid
            flow.close()
            self.check_prefix(flow,[(k,1)],before)
            if k in self.clean.pair:
                for order in permutations([(k,1),(BAD,capacity(g.worth))]):
                    flow = deepcopy(self.clean)
                    for name,n in order:
                        push(flow,name,n)
                    self.assertEqual(flow.paid,flow.pair[k])
                    self.assertEqual(flow.pending,{})
                    self.assertFalse(any(flow.close()))

    def test_two_extensions_pin_distinct_caps(self):
        flow = deepcopy(self.clean)
        push(flow,BAD,3)
        push(flow,"t_seen/5",F(1,7))
        push(flow,"dev/10",F(1,9))
        r = flow.pending[BAD]
        self.assertGreater(r,0)
        for k,n,player in (("t_seen/5",2*r,8),("dev/10",2*r/5,1)):
            extension = deepcopy(flow)
            push(extension,k,n)
            self.assertEqual(capacity(extension.game.worth),0)
            self.assertEqual(extension.game.worth[9],flow.game.worth[9])
            self.assertFalse(any(extension.close()))
            self.assertEqual(extension.paid[INDEX[9,player]],flow.paid[INDEX[9,player]])
        close = flow.close()
        self.assertEqual(close,tuple(r if s==9 else 0 for s,i in POS))
        self.assertEqual(max(flow.paid[INDEX[s,i]]-flow.paid[INDEX[s|j,i]]
                             for s,i in POS for j in BASE if not s&j),r)

    def test_fractional_and_repeated_stream(self):
        flow = deepcopy(self.clean)
        history = []
        rng = random.Random(528)
        actions = [(k,F(rng.randrange(1,6),rng.randrange(2,9))) for k in flow.games]
        rng.shuffle(actions)
        steps = [(BAD,18),(BAD,F(1,32))]+actions[:19]+[(BAD,64)]+actions[19:]+[(BAD,1000)]
        for k,n in steps:
            before = flow.paid
            growth = push(flow,k,n)
            history.append((k,n))
            self.assertEqual(growth,tuple(a-b for a,b in zip(flow.paid,before,strict=True)))
            self.check_prefix(flow,history,before)
        before = flow.paid
        flow.close()
        self.check_prefix(flow,history,before)

    def test_no_retroactive_join_or_mint(self):
        flow = deepcopy(self.clean)
        push(flow,"t_seen/9",1)
        self.assertEqual(flow.game.worth[15],4)
        self.assertEqual(flow.paid[INDEX[15,2]]+flow.paid[INDEX[15,4]],0)
        self.assertEqual(sum(flow.paid[INDEX[9,i]] for i in (1,8)),4)
        push(flow,"dev/10",1)
        self.assertEqual(flow.game.worth[15],9)
        self.assertFalse(any(flow.close()))

    def test_invalid_or_late_events_keep_state(self):
        flow = deepcopy(self.clean)
        for a,n in ((True,1),(16,1),(0,1),(9,True),(9,F(0)),(9,-1),(9,0.5)):
            with self.assertRaises(ValueError):
                flow.push("dev",a,n)
        with self.assertRaises(ValueError):
            flow.push("missing",3)
        self.assertEqual(flow.__dict__,self.clean.__dict__)
        self.assertFalse(any(flow.close()))
        with self.assertRaises(ValueError):
            flow.close()
        with self.assertRaises(ValueError):
            push(flow,BAD,1)

    def test_corrupt_pairs_or_shares(self):
        for k in ("single","paired"):
            doc = deepcopy(self.doc)
            tag = next(iter(doc[k]))
            for bad in ("0/2","-1",True,"12"):
                doc[k][tag][0] = bad
                with self.assertRaises(ValueError):
                    verified(doc)
            del doc[k][tag]
            with self.assertRaises(ValueError):
                verified(doc)
        doc = deepcopy(self.doc)
        doc["single"][BAD][INDEX[9,1]] = "1"
        doc["single"][BAD][INDEX[9,8]] = "1"
        with self.assertRaises(ValueError):
            verified(doc)

    def test_no_credit_on_ineligible_offer_even_if_other_bounds_hold(self):
        from locked_flow import prefix
        k = "dev/7"
        doc = deepcopy(self.doc)
        # A feasible first-pass joint solution before checking per-offer eligibility.
        row = ("0 0 63/2 29/2 0 23/2 2 13/2 4 63/2 45/2 4 0 18 0 0 "
               "0 63/2 29/2 0 9/2 9 18 9/2 9 27 9/2 15 77/2 27 9/2 15").split()
        flow = self.clean
        c = capacity(flow.games[k].worth)
        pay = tuple(map(F,row))
        self.assertEqual(prefix(flow.games[k].plus(flow.games[BAD],c),pay),0)
        self.assertTrue(all(w>=max(x,c*y) for w,x,y in zip(pay,flow.single[k],
                                                          flow.single[BAD],strict=True)))
        j = INDEX[15,8]
        self.assertEqual(pay[j]-c*flow.single[BAD][j],6)
        doc["paired"][k] = row
        with self.assertRaises(ValueError):
            verified(doc)
