from pathlib import Path
import json
from hashlib import sha256
import unittest

HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE/("public_fit_withdraw_"+name+".json")).read_bytes())


class Rejoin(unittest.TestCase):
    def test_claims(self):
        report = read("results")
        for name,digest in report["sources"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),digest)
        self.assertEqual(sum(report["files"]),189)
        self.assertEqual(sum(report["rows"]),1601)
        self.assertTrue(report["full_equal"])
        self.assertFalse(report["live"] or report["payment"])
        self.assertEqual(len(report["exits"]),7)
        for i,case in enumerate(report["exits"]):
            self.assertEqual(case["cell"],i)
            self.assertEqual(case["remaining"]+report["rows"][i],1601)
            self.assertEqual(case["remaining_files"]+report["files"][i],189)
            self.assertEqual(case["refreshed_cells"],6)
            self.assertTrue(case["fresh_equal"] and case["rejoined"])
            self.assertGreater(case["stale"]["predictions"],0)
            self.assertLessEqual(case["stale"]["predictions"],case["stale"]["routes"])

    def test_bytes(self):
        report = read("results")
        r = report["receipt"]
        for v in [r["init"],r["first"],r["second"]]+[a[k] for a in report["exits"]
                                                    for k in ("removal","reinstatement")]:
            self.assertEqual(sum(x for k,x in v.items() if k!="bytes"),v["bytes"])
        self.assertEqual(r["first"]["bytes"]+r["second"]["bytes"],1819475)
        self.assertEqual(sum(r["raw_by_cell"]),3*189+1601*257)
        self.assertEqual(sum(r["zlib_by_cell"]),69983)
        self.assertEqual(r["second"]["request"],7*5*3*3*257*2)

    def test_clock(self):
        for which in ("times","repeat"):
            run = read(which)
            cpu = sum(run[k]["worker_compute_ns"] for k in ("bootstrap","fit"))
            self.assertEqual(len(run["exits"]),7)
            for t in run["exits"]:
                cpu += t["withdrawal"]["worker_compute_ns"]+t["rejoin_workers_ns"]
            self.assertGreater(cpu,0)
            self.assertEqual(cpu,run["total"]["worker_compute_ns"])
