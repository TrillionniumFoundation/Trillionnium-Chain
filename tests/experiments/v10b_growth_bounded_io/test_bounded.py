import unittest

import bounded as b


class Observations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=b.compare()

    def test_summary(self):
        self.assertEqual(self.raw,b.read(b.HERE/"summary.json"))

    def test_footprint(self):
        self.assertEqual(self.raw["archive"]["archive_nodes"],131490)
        self.assertEqual(self.raw["archive"]["database_bytes"],25841664)
        self.assertEqual(self.raw["archive"]["packet_bytes"],285747)
        self.assertEqual(self.raw["actual_and_exclusive_limit"],
                         dict(copied_nodes=[417,4096],point_reads=[59,1024],witness_bytes=[3722,64000]))

    def test_history(self):
        self.assertEqual([self.raw[k] for k in ("start","growth","historical_peak","active")],
                         [65520,32,65552,65520])
        self.assertFalse(self.raw["production"])
        self.assertFalse(self.raw["generated_all_from_small_genesis"])

    def test_named_executions(self):
        self.assertEqual([self.raw["services"][m]["harness_s"]for m in b.DIGEST],[88.34,91.96])
        for r in self.raw["services"].values():
            self.assertLess(r["peak_bytes"],2**31)
            self.assertLess(abs(r["cpu"]["usage_usec"]*1000/r["wall_ns"]-.25),.01)

    def test_two_leaves(self):
        def leaf(c,balance,nonce):
            return bytes([0])+bytes([c])*32+b.struct.pack("<QQ",balance,nonce)
        root=bytes(32)
        a,bid=bytes([1])*32,bytes([2])*32
        nodes={root:b"\x01"+bytes(34)+a+bid+bytes(64),a:leaf(5,0,8),bid:leaf(7,119,42)}
        accounts,visited=b.walk(nodes,root)
        self.assertEqual(accounts,{bytes([5])*32:(0,8),bytes([7])*32:(119,42)})
        self.assertEqual(visited,set(nodes))


if __name__=="__main__":
    unittest.main()
