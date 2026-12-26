import unittest
import verify_limits as q


class Quota(unittest.TestCase):
    def setUp(self):
        self.a=q.c.read(q.D/"workspace.json")
        self.r=self.a[0]["rows"][0]

    def rejected(self):
        self.assertRaises(ValueError,q.profile,"workspace",self.a)

    def test_all(self):
        self.assertEqual(q.summary(),q.c.read(q.D/"summary.json"))

    def test_group(self):
        self.r["same_cgroup"]=None
        self.rejected()

    def test_actual_limit(self):
        self.r["limits"]["cpu.max"]="max 100000"
        self.rejected()

    def test_swap(self):
        self.r["limits"]["memory.swap.max"]="max"
        self.rejected()

    def test_reader(self):
        self.r["reader_exit"]=1
        self.rejected()

    def test_credit_scope(self):
        self.r["after"]["cpu"]["usage_usec"]=self.r["before"]["cpu"]["usage_usec"]+1
        self.rejected()

    def test_no_pool(self):
        self.a.pop(0)
        self.rejected()

    def test_binary(self):
        self.a[0]["exe"]=q.binary_ids()["release"]
        self.rejected()

    def test_sequence(self):
        self.a[1],self.a[2]=self.a[2],self.a[1]
        self.rejected()


if __name__=="__main__":
    unittest.main()
