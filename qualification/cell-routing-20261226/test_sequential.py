from copy import deepcopy
import unittest

from label_check import catalog
from payout_check import get,ALL,PANELS
from sequential_check import audit,price,signal,expand
from trade_reader import Purchase,Close,read


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = get("sequential_trees.json")
        cls.row = expand(cls.table)[-1]

    def test_all(self):
        result = audit(self.table)
        self.assertEqual(result,get("sequential_results.json"))
        self.assertEqual([r["worst"] for r in result["records"]],
                         [7,7,7,4,7,7,7,5,7,7,7,5])

    def test_interact(self):
        states = 0
        for row in expand(self.table):
            mode = row["observation"]
            for f,policy in zip(row["fees"],row["rules"],strict=True):
                _,_,x,t = catalog(f-1)
                for d in ALL:
                    for j in PANELS:
                        q, = [k for k,m in enumerate(row["groups"][d]) if m>>j&1]
                        p = policy[d][q]
                        log = []
                        z = 0
                        while (action:=read(p,d,mode,log)) is not None:
                            self.assertIsInstance(action,Purchase)
                            i = action.buyer
                            v = price(t[j],i,action.external | (1<<i),f)
                            self.assertGreater(v,0)
                            log.append(signal(v,mode))
                            z += v
                            self.assertLessEqual(len(log),4)
                        self.assertEqual(read(p,d,mode,log,z),Close(z,x[d][j]))
                        states += 1
        self.assertEqual(states,1792)

    def test_branch(self):
        root = self.row["rules"][1][15][0]
        self.assertEqual(read(root,15,"net",[]),Purchase(0,10))
        self.assertEqual(read(root,15,"net",[2]),Purchase(1,4))
        self.assertEqual(read(root,15,"net",[12]),Purchase(2,1))
        self.assertEqual(read(root,15,"net",[2,2,8],12),Close(12,(4,2,4,2)))
        self.assertEqual(read(root,15,"net",[12,8,18],38),Close(38,(10,3,21,4)))

    def test_bad_transcripts(self):
        root = self.row["rules"][1][15][0]
        for d,m,r,z in ((15,"net",[2],12),(15,"net",[3],None),(15,"net",[True],None),
                        (15,"net",[2,2,8,2],12),(15,"net",[2,2,8],38),
                        (15,"sign",[2],None),(14,"net",[12],None),(True,"net",[],None)):
            with self.subTest(event=(d,m,r,z)),self.assertRaises(ValueError):
                read(root,d,m,r,z)

    def test_reject_tampering(self):
        for field in ("count","buy","next","credit"):
            row = deepcopy(self.table)
            r = row["records"][0]
            tree = row["pool"][r["rules"][0][15][0]]
            if field=="count":
                r["partition_counts"][0][-1] = 0
            elif field=="buy":
                tree["buy"][0] = True
            elif field=="next":
                tree["next"] *= 2
            else:
                while "next" in tree:
                    tree = tree["next"][0][1]
                tree["pay"][0][1][0] += 1
            with self.assertRaises(ValueError):
                audit(row)


if __name__=="__main__":
    unittest.main()
