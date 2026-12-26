"""Regression checks for retained accounting evidence. No Node build is needed."""
from copy import deepcopy
import json
import unittest

from verify import BACKENDS, HERE, SIZES, validate, verify


class TestAccounting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = HERE / "observations"
        cls.rows = {}
        for path in cls.folder.glob("*.jsonl"):
            for line in path.read_text().splitlines():
                r = json.loads(line)
                cls.rows[r["backend"], r["cut"]] = r

    def reject(self, cut, *path, value):
        for backend in BACKENDS:
            with self.subTest(backend=backend, cut=cut, field=path):
                row = deepcopy(self.rows[backend,cut])
                target = row
                for part in path[:-1]:
                    target = target[part]
                target[path[-1]] = value
                with self.assertRaises(ValueError):
                    validate(row,backend,cut)

    def test_summary(self):
        self.assertEqual(verify(self.folder), dict(
            interruptions=50, ordinary_recoveries=34, separate_sponsorship=16,
            repair_tasks=36, repaired=7744, disconnected_reads=50,
            initial_copy=24806, local_holds=57200, payments=0, production=False))

    def test_conservation_on_each_side(self):
        for b in BACKENDS:
            for k in range(26):
                row = self.rows[b,k]
                last = row["offline"]["after"]
                repair = row.get("repair", {}).get("repairs", [])
                self.assertEqual(last["copied"]+last["repaired"],sum(SIZES))
                self.assertEqual(last["repair_limit"],sum(repair))
                self.assertEqual(last["claims"], 4+len(repair))
                self.assertEqual(last["sequence"], 4*last["claims"])
                self.assertEqual(last["pending"],0)
                self.assertEqual(last["storage"],2*sum(SIZES))

    def test_control_readback(self):
        self.reject(0,"direct","outcome","read",value=0)

    def test_marker(self):
        self.reject(11,"exit","stage",value="copy")
        self.reject(22,"exit","exit",value=0)

    def test_empty_catalog_before_reserve(self):
        self.reject(9,"persisted","generation",value=1)

    def test_retry_intents_and_charges(self):
        self.reject(11,"retry","after","sequence",value=9)
        self.reject(14,"restored_retry","after","money",value=1200)
        self.reject(13,"retry","after","pending",value=3)

    def test_physical_prefix(self):
        self.reject(15,"persisted","objects",0,1,value=0)
        self.reject(17,"persisted","objects",1,2,value=200)

    def test_full_repair_set(self):
        self.reject(14,"repair","repairs",value=[234,200])
        self.reject(15,"repair","repairs",value=[200,234])
        self.reject(18,"repair","after","repair_limit",value=216)

    def test_logical_vs_occupied(self):
        self.reject(10,"retry","before","slots",value=651)
        self.reject(16,"repair","after","storage",value=651)
        self.reject(18,"repair","after","byte_blocks",value=16925)

    def test_journal_completion(self):
        self.reject(21,"final","events",value="010101013333444")
        self.reject(23,"final","journal",value="0"*64)
        self.reject(25,"retry","outcome","replay",value="Pending")

    def test_disconnected_read(self):
        self.reject(20,"offline","source",value=True)
        self.reject(19,"offline","outcome","read",value=650)
        self.reject(12,"offline","after","height",value=40)


if __name__ == "__main__":
    unittest.main()
