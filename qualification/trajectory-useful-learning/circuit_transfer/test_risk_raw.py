import unittest

from risk_raw import tick, validate, walk


class Raw(unittest.TestCase):
    def test_paths(self):
        g = dict(cut=None,root=6,nodes=[[6]]+[[k,k,0] for k in range(6)])
        self.assertEqual(validate(g),7)
        v = [None,20,30,60,None,None]
        chosen = walk(g,v)
        self.assertEqual(chosen,[None,None,60])
        self.assertEqual(tick(v,chosen),3)
        self.assertEqual(tick(v,v),-4)
        self.assertEqual(tick([None]*6,[None]*6),-4)
        with self.assertRaisesRegex(ValueError,"decision"):
            tick([None]*6,[None]*5)

    def test_invalid(self):
        with self.assertRaisesRegex(ValueError,"unresolved"):
            validate(dict(cut=None,root=1,nodes=[[6],[0,0,0]]))
        for nodes in ([[6],[0,1,0]], [[6],[1,0,0],[1,1,0]], [[6],[0,0]], [[6],[0,0,True]]):
            with self.assertRaisesRegex(ValueError,"transition"):
                validate(dict(cut=None,root=len(nodes)-1,nodes=nodes))

    def test_equal_price(self):
        g = dict(cut=200,root=2,nodes=[[6],[1,0,0,0],[0,1,0,1]])
        self.assertEqual(walk(g,[200,199]),[200])
        self.assertEqual(walk(g,[201,199]),[201,199])
        self.assertEqual(tick([201,199,199,None,None,None],[199]),-9)
