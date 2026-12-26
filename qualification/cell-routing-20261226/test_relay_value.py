"""Counterfactual checks independent of the four-device code and training stack."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import permutations,product
from math import factorial
import os
from pathlib import Path
import tempfile
import unittest

from relay_value import (FIELDS,check_devices,digest,distribution,encode,execute,frontier,load,
                         reference,trajectory,transitions,valid)

HERE = Path(__file__).resolve().parent


class Relay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["TICKETS"])
        cls.data = load(cls.root)
        cls.steps,cls.held,cls.hist = transitions(cls.data)
        cls.result = execute(cls.root)
        cls.rows = cls.result["aggregate"]

    def test_exact(self):
        self.assertEqual((HERE/"relay_value.json").read_bytes(),encode(self.result)+b"\n")
        self.assertEqual(self.hist,{"1111":2771,"2121":700,"4411":543,"2421":41,"4421":41})
        self.assertEqual(self.rows[0],[2771,0,0,0])
        self.assertEqual(self.rows[15],[4032,64,0,8192])
        self.assertEqual(self.rows[255],[4070,26,4064,8192])
        self.assertEqual(self.rows[191],[4068,28,3168,8192])
        self.assertEqual(self.rows[187],[4068,24,3168,8192])

    def test_changed(self):
        with tempfile.TemporaryDirectory() as s:
            p = Path(s)
            (p/"peer_data.json").write_bytes((self.root/"peer_data.json").read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"input"):
                load(p)
        v = deepcopy(self.data)
        v["peer_data.json"]["rows"]["totals"][1][1] += 1
        with self.assertRaisesRegex(ValueError,"counts"):
            transitions(v)
        v = deepcopy(self.data)
        v["peer_observed.json"]["logical"][0] -= 16
        with self.assertRaisesRegex(ValueError,"traffic"):
            check_devices(v)

    def test_binding(self):
        v = deepcopy(self.data)
        row = v["peer_four.json"]["barriers"]
        participant = next(p for p in row[1] if any(x[1] for x in p["out"]))
        next(x for x in participant["out"] if x[1])[1] = "ffffffffffffffff"
        v["peer_observed.json"]["observed"] = digest(row)
        v["peer_observed.json"]["rows"][1][participant["node"]] = digest(participant)
        with self.assertRaisesRegex(ValueError,"ack binding"):
            check_devices(v)

    def test_all_feedback(self):
        valid_rows = []
        for row in product((1,2,4),repeat=4):
            try:
                valid(row)
            except ValueError:
                continue
            valid_rows.append("".join(map(str,row)))
        self.assertTrue(set(self.hist)<=set(valid_rows))
        for r in ((2,1,1,1),(4,1,1,1),(1,4,1,1),(2,2,2,1),(1,1,1,5)):
            with self.assertRaises(ValueError):
                valid(r)

    def test_simultaneous(self):
        # Both sides independently need A in the first round. Simultaneous sends
        # must both be charged even though neither creates a new recipient.
        steps = [[(2,0,0),(1,0,0),(2,0,0),(1,0,0)] for _ in range(512)]
        result = trajectory(0,steps,self.held,255)
        self.assertEqual(result,[508,4,8*48,0])
        self.assertEqual(reference(0,steps,self.held,255),[508,4,0])
        self.assertEqual(trajectory(0,steps,self.held,15),[508,4,0,0])

    def test_256(self):
        for m in range(256):
            for bit in range(8):
                after = self.rows[m|1<<bit]
                self.assertGreaterEqual(after[0],self.rows[m][0])
                self.assertGreaterEqual(after[3],self.rows[m][3])
        for m in range(0,256,16):
            self.assertEqual(self.rows[m],self.rows[0])

    def test_permutations(self):
        totals = [[0]*4 for _ in range(8)]
        for order in permutations(range(8)):
            old = 0
            for i in order:
                added = old | 1<<i
                for j in range(4):
                    totals[i][j] += self.rows[added][j]-self.rows[old][j]
                old = added
        shares = [[F(v,factorial(8)) for v in row] for row in totals]
        self.assertEqual(shares,distribution(self.rows)[0])
        self.assertEqual([sum(r[j] for r in shares) for j in range(4)],[1299,26,4064,8192])

    def test_breakpoint(self):
        cutoff,which = frontier(self.rows,range(256))
        self.assertEqual([cutoff,which],["1/448",[187,191]])
        for price,optimal in ((F(cutoff),True),(F(19,4064),False)):
            values = [r[0]-price*r[2] for r in self.rows]
            self.assertEqual(values[-1]==max(values),optimal)
            self.assertGreater(values[-1],values[15])
        for report in self.result["groups"]:
            self.assertEqual(report["all_teachers"][0],"0")
            self.assertGreater(F(report["half"]["extra"]),0)
