"""Reconcile the captured wire totals, phase accounting and frozen numerical experiment."""
import json
import unittest

from public_native_fit import HERE
from public_native_fit_run import sha


def read(name):
    return json.loads((HERE/name).read_bytes())


class Recorded(unittest.TestCase):
    def test_frames(self):
        report = read("public_fit_compact_results.json")
        base = read("public_fit_withdraw_results.json")["receipt"]
        for name,digest in report["programs"].items():
            self.assertEqual(sha(HERE/name),digest)
        self.assertEqual(report["workers"],7)
        self.assertEqual(report["stop_bytes"],35)
        cases = report["methods"]
        old = cases["separate"]["wire"]["full"]["per_command"]
        self.assertEqual((old["G"],old["R0"]),(base["first"]["bytes"],base["second"]["bytes"]))
        for key,entry in cases.items():
            self.assertTrue(entry["models_match"])
            self.assertEqual((entry["withdrawals"],entry["rejoined"]),(7,7))
            w = entry["wire"]
            self.assertEqual(w["bootstrap"]["bytes"],base["init"]["bytes"])
            for phase,row in w.items():
                n = row.get("commands",0)
                self.assertEqual(row["bytes"],row.get("written",0)+row.get("read",0))
                self.assertEqual(row.get("written",0),5*n+row.get("request_payload",0))
                self.assertEqual(row.get("read",0),12*n+row.get("reply_payload",0))
                if phase!="audit":
                    self.assertEqual(sum(row["per_command"].values()),row["bytes"])
            if key in ("rows","moments","eager","resend"):
                self.assertEqual(w["full"]["reply_payload"],sum(base["zlib_by_cell"]))
            for j in range(7):
                exit_row = w["exit_"+str(j)]
                self.assertEqual(exit_row["per_command"]["E"],17)
                if key in ("rows","moments","eager"):
                    self.assertEqual(exit_row["bytes"],17)
                    self.assertEqual(w["rejoin_"+str(j)]["bytes"],base["zlib_by_cell"][j]+17)
                if key=="resend":
                    self.assertEqual(exit_row["bytes"],w["full"]["bytes"]-base["zlib_by_cell"][j])

    def test_cost(self):
        report = read("public_fit_compact_results.json")
        for i,path in enumerate(("public_fit_compact_times.json","public_fit_compact_repeat.json")):
            timing = read(path)
            self.assertEqual(timing["reverse_order"],bool(i))
            for k,m in report["methods"].items():
                self.assertEqual(timing[k].keys(),m["wire"].keys())
                for observation in timing[k].values():
                    self.assertGreater(observation["wall_ns"],0)
                    self.assertGreaterEqual(observation["worker_compute_ns"],0)
            self.assertEqual(sum(timing["eager"]["prepare_"+str(j)]["worker_compute_ns"] for j in range(7)),0)


if __name__=="__main__":
    unittest.main()
