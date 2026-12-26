import json
import unittest
import hsc


class HSC(unittest.TestCase):
    def test_reference(self):
        data = json.loads((hsc.ROOT/"hsc.json").read_bytes())
        self.assertFalse(data["payment"] or data["production"])
        self.assertEqual(data["meta"]["source"],hsc.hgm.digest((hsc.ROOT/"hsc.hepta").read_bytes()))
        self.assertEqual(len(data["cases"]),24)
        for key,body,n,code,want in hsc.cases():
            a = data["cases"][key]
            self.assertEqual(a["input_bytes"],len(body))
            self.assertEqual(a["status"],code)
            self.assertEqual(a["body"],hsc.hgm.digest(want))
            self.assertEqual(a["buffer"],hsc.hgm.digest(want+b"\xa5"*(n-len(want))))

    def test_geometry(self):
        k = 0
        for i in range(655):
            for j in range(i,655):
                self.assertEqual(k,i*(1309-i)+2*j)
                k += 2
        self.assertEqual(k,429680)
        for i in range(655):
            for y in range(10):
                self.assertEqual(k,429680+20*i+2*y)
                k += 2
        self.assertEqual(k,hsc.SIZE)
