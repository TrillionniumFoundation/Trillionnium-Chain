"""Exact cross checks for delivery coalitions, output budgets and missing observations."""
from copy import deepcopy
from fractions import Fraction as F
import json
from unittest import TestCase

import sunk_check as checker
import sunk_market as game


class Frozen(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=json.loads((checker.HERE/"sunk_offer.json").read_bytes())
        cls.data=cls.doc["gross"]
        cls.first=cls.doc["results"][0]
        cls.w={k:checker.internal(t,0) for k,t in cls.data.items()}

    def test_every_nonempty_withholding_set_not_just_a_chain(self):
        # Mutating the search mask as the loop advanced once lost these cases.
        for d in range(16):
            found=list(game.submasks(d))
            self.assertEqual(sorted(found),[i for i in range(1,16) if i&d==i])
        self.assertIn(9,list(game.submasks(11)))
        self.assertIn(2,list(game.submasks(10)))

    def test_old_feasibility_witness_fails_for_one_missing_message(self):
        # Old candidate at 13/2. Mask 14 pays sender 2 only 6, while
        # withholding at 12 gave it 0. Both were checked as total budgets.
        previous={12:[0,0,3,F(13,2)],14:[0,6,0,10]}
        for d,pay in previous.items():
            self.assertLessEqual(sum(pay),32+game.realized(self.data["dev"],(11,3,4,8),d))
        self.assertLess(previous[14][1]-previous[12][1],F(13,2))
        changed=deepcopy(self.first)
        changed["bonus"]="13/2"
        with self.assertRaises(ValueError):
            checker.validate(changed,self.data,self.w)

    def test_signal_collision_makes_a_binding_difference(self):
        g=(11,3,4,8)
        a=self.data["v_new"]
        b=self.data["v_seen"]
        self.assertEqual(game.realized(a,g,6),game.realized(b,g,6))
        self.assertEqual(self.w["v_new"][6][15],30)
        self.assertEqual(game.realized(b,g,15),-11)
        # Withhold 1 and 8 together. Their observed delivery matches state 6.
        self.assertEqual(15^9,6)
        self.assertEqual(30+2-game.realized(b,g,15),43)
        self.assertEqual(checker.key(g,2,"total","v_new",-1),checker.key(g,6,"total","v_seen",-1))

    def test_complete_and_exact(self):
        self.assertEqual(checker.verify(self.doc),[1708,2583,2583,1708,1708,2583])
        self.assertEqual(set(game.networks()),set(checker.catalog_cached))
        for k,p in self.data.items():
            self.assertEqual(game.rights(p,0),self.w[k])
            self.assertEqual(game.rights(p,1),checker.internal(p,1))

    def test_mutated_certificates_are_rejected(self):
        for case in range(7):
            row=deepcopy(self.doc["results"][1])
            if case==0:
                row["allocation"][0][-1][0]="1/1000000000000000000000"
                row["allocation"][0][-1][1]="1000000"
            elif case==1:
                row["exceptions"].pop()
            elif case==2:
                row["exceptions"][0]["combination"][0][-1]="-1"
            elif case==3:
                row["ceiling"].pop()
            elif case==4:
                row["network"]=[1,3,5,9]
            elif case==5:
                row["allocation"].append(row["allocation"][0])
            else:
                row["reserve"]="33"
            with self.assertRaises(ValueError):
                checker.validate(row,self.data,self.w)
