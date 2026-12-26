import unittest
import check_harnesses as h


class Harness(unittest.TestCase):
    def setUp(self):
        self.x=h.c.read(h.D/"records.json")
        self.t=self.x["targets"]

    def test_pass(self):
        self.assertEqual(h.verify(self.x),h.c.read(h.D/"summary.json"))

    def test_fixture_claim(self):
        self.x["preparation"]["paired"]=True
        self.assertRaises(ValueError,h.verify,self.x)

    def test_terminal(self):
        self.x["first_timeout"]["terminal"]=True
        self.assertRaises(ValueError,h.verify,self.x)

    def test_missing_group(self):
        self.t.pop("pq_root_v3_native")
        self.assertRaises(ValueError,h.verify,self.x)

    def test_registry(self):
        self.t["pq_parent_cli"]["registry"]=self.t["pq_tls_cli"]["registry"]
        self.assertRaises(ValueError,h.verify,self.x)

    def test_repeated_terminal(self):
        self.t[h.DURATION]["execution"]=self.x["first_timeout"]["data"]
        self.assertRaises(ValueError,h.verify,self.x)

    def test_provider(self):
        self.x["provider"]["cli_sha256"]="0"*64
        self.assertRaises(ValueError,h.verify,self.x)

    def test_mixed_summary(self):
        self.t["pq_parent_cli"]["summary"][0][1]="3"
        self.assertRaises(ValueError,h.verify,self.x)


if __name__=="__main__":
    unittest.main()
