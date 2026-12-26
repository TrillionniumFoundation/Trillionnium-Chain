from itertools import combinations, product
import unittest

from fleet_audit import ROLES, exhaustive, readers, verify_jobs


class Rotation(unittest.TestCase):
    def test_permutation_space(self):
        options = [list(combinations([j for j in ROLES if i != j], 2)) for i in ROLES]
        for plan in product(*options):
            r = readers(plan)
            obtained = [{i} for i in ROLES]
            for missing, workers in enumerate(plan):
                for owner in workers:
                    obtained[owner].update(set(ROLES)-{missing})
            self.assertEqual(r["distinct_pairs"], sum(map(len, obtained))-4)
            if r["peak"] == 2:
                self.assertTrue(all(v == set(ROLES) for v in obtained))
        self.assertEqual(sum(exhaustive()["counts"].values()), 3**4)

    def test_roles(self):
        a = [[(h+1) % 4, (h+2) % 4] for h in ROLES]
        self.assertEqual(readers(a), dict(assignments=[2]*4, cross_copies=16, distinct_pairs=12, peak=2))
        for invalid in ([0, 2], [1, 1], [1], [1, 9]):
            with self.assertRaises(ValueError):
                readers([invalid]+a[1:])

    def test_terminal_provenance(self):
        rows = [dict(stage=k, role=i, request_id=f"{j:064x}", response_id=f"{j+12:064x}",
                     terminal="succeeded", output_complete=True, code=0, bytes=5, script_bytes=7,
                     cpu_ns=19) for j, (k, i) in enumerate(product(("leaf", "root"), ROLES))]
        self.assertEqual(verify_jobs(rows)["root"], dict(bytes=20, script_bytes=28, cpu_ns=76))
        for patch in ({"role": 1}, {"output_complete": False}, {"code": 1},
                      {"request_id": rows[2]["request_id"]}):
            with self.assertRaises(ValueError):
                verify_jobs([{**rows[0], **patch}]+rows[1:])
