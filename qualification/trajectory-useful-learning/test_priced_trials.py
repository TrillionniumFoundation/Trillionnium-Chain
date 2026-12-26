from unittest import TestCase
from priced_trials import GRID,arms,run,panel,add,PEERS,FEE
from priced_checks import PILOT


class Compare(TestCase):
    def test_three(self):
        s=panel(b"test three","fair")
        self.assertEqual(list(arms()),["dense","bound","middle"])
        for x in s.values():
            self.assertEqual(x,s["dense"])
            self.assertEqual(x["rounds"],1)
            self.assertEqual(x["price"],100*(PILOT*PEERS+FEE))

    def test_aligned(self):
        s=panel(b"common pilot estimate","opposite")
        self.assertEqual(s["bound"],s["dense"])
        self.assertEqual(s["dense"]["proxy"],PEERS*GRID[0])
        self.assertEqual(add([([2,4,3,1],[2,1]),([0,4,5,0],[0,0])]),
                         ([2,8,8,1],[2,1]))

    def test_invalid(self):
        for v in (-1,5,True):
            self.assertRaises(ValueError,run,"ab"*32,v,1)
        self.assertRaises(ValueError,run,"ab"*16,0,1)
