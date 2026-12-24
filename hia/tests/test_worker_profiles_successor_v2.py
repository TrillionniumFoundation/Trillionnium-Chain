"""Fail-closed versioned producer and carrier controls."""
import unittest
from pathlib import Path
from hia.platform.worker_profiles_successor_v2 import closure,derive

class WorkerProfilesSuccessor(unittest.TestCase):
    def test_exact_retained_producer_derivation(self):
        derive.verify()
        self.assertEqual(derive.exact_replace("old","old","new"),"new")
        for invalid in ("none","old old"):
            with self.assertRaises(ValueError):derive.exact_replace(invalid,"old","new")

    def test_prior_roster_and_cycle_refusal(self):
        rows=closure.prior_paths()
        self.assertEqual(len(rows),20)
        self.assertEqual(len(set(rows)),20)
        self.assertTrue(all(not row.startswith(closure.CURRENT) for row in rows))
        for name in (closure.CURRENT+"new.hex","/tmp/source","../source"):
            with self.assertRaises(ValueError):closure.read(Path.cwd(),name)

if __name__=="__main__":unittest.main()
