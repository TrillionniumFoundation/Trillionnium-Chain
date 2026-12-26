"""Offline scope, retained evidence and finite scheduling checks."""
from hashlib import sha256
import json
import unittest

from packing import grouped, model
from scope import HERE, MAIN, CANDIDATE, CELL, FUNCTIONS, TESTS, definition, declarations, P, N


class FakeTree:
    files = {"source.rs":1}

    def __init__(self, raw):
        self.raw = raw

    def read(self, p):
        return self.raw


class Scope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE/"results.json").read_bytes())

    def test_scope(self):
        self.assertEqual(self.data["source"],[MAIN,CANDIDATE])
        self.assertEqual(sha256((HERE/"results.json").read_bytes()).hexdigest(),
                         "bbaea1c7d6b33f38b9aadaf1625b8a9cf8040b83be94041e28e7c5e55187f279")
        self.assertEqual(list(map(sum, zip(*self.data["by_area"].values()))),self.data["paths"])
        self.assertEqual(self.data["paths"], [1383,128,229,280])
        self.assertEqual(sum(len(x.split()) for x in FUNCTIONS.values()),56)
        self.assertEqual(self.data["function_counts"],dict(same=31,body=10,added=15))

    def test_dependencies(self):
        b = self.data["build"]
        self.assertEqual((len(b["departed"]),len(b["entered"])),(17,16))
        self.assertEqual(b["packages"][0]-len(b["departed"])+len(b["entered"]),b["packages"][1])
        self.assertTrue(all(v["debug-assertions"] and v["overflow-checks"] and v["opt-level"]==3
                            for v in b["test_profiles"].values()))
        self.assertEqual(self.data["callers"]["cell_snapshot"]["project_inputs"], [1372,128,0,280])

    def test_direct_and_nested(self):
        methods = self.data["functions"][P+".rs"]
        self.assertEqual(methods["confirmations_with_progress"][0],"same")
        self.assertEqual(methods["read_active_with_readback"][0],"body")
        self.assertEqual(methods["persist_admission_execution"][0],"body")
        self.assertEqual(self.data["functions"][CELL+"store.rs"]["pack_file"][0],"same")
        self.assertEqual(self.data["tests"]["persistence"]["edited"][N+"src/native_authenticated_tests.rs"],
                         ["native_inactive_page_parents_use_checked_material_without_early_activation"])

    def test_declared_test_counts(self):
        self.assertEqual(sum(map(len,TESTS.values())),34)
        groups = self.data["tests"]
        for group in groups.values():
            self.assertEqual(group["total"],list(map(sum,zip(*group["files"].values()))))
        self.assertEqual(list(map(sum,zip(*(v["total"] for v in groups.values())))),[126,1,104,0])

    def test_definition_scope(self):
        source = "#[test]\n#[ignore]\nfn t() {\n    if true {\n    }\n}\n"
        self.assertEqual(definition(FakeTree(source),"source.rs","t")[1],[3,6])
        self.assertIn("t",declarations(FakeTree(source),"source.rs"))
        with self.assertRaises(ValueError):
            definition(FakeTree(source*2),"source.rs","t")

    def test_chunk_widths(self):
        for n in range(1, 1027):
            x = list(range(n))
            batches = grouped(x,8)
            self.assertEqual(batches,[x[i:i+8] for i in range(0,n,8)])
            self.assertEqual(len(batches),(n+7)//8)

    def test_model(self):
        result = model()
        self.assertEqual(result,json.loads((HERE/"packing.json").read_bytes()))
        self.assertEqual(result["calls"]["16-dense"],[1030,134,131072])
        self.assertFalse(result["candidate_executed"])


if __name__=="__main__":
    unittest.main()
