import unittest
import public_fit_heads as heads


class BranchEvidence(unittest.TestCase):
    def test_union_ceiling(self):
        data = heads.compare()
        self.assertEqual(list(data),[243,289,293])
        self.assertEqual(data[289],data[293])
        for row in data.values():
            self.assertEqual(row["upper"],29)
            self.assertLessEqual(row["maximum"],row["paths"])
            self.assertLess(row["upper"],3*20)
        self.assertEqual(data[293]["blobs"]-data[243]["blobs"],4)
