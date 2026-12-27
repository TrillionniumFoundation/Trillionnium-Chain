"""Offline denominator tests and optional independent Git readback."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

import registers as r

D = r.HERE / "records"
SOURCE = None


def table(name):
    with (D/name).open() as f:
        return list(csv.DictReader(f, delimiter="\t"))


def cut(rows, name):
    return {q["path"] for q in rows if name in q["roles"].split(",")}


class Correspondence(unittest.TestCase):
    def setUp(self):
        self.files = table("identical.tsv")
        self.delta = table("changed.tsv")
        self.summary = json.loads((D/"index.json").read_bytes())

    def test_frozen(self):
        for key, digest in {
            "identical.tsv":"a5b981511f5a7bf1010162f3062951304ccde918dfeffcf8ff6e5715629b6cc6",
            "changed.tsv":"3fa06a94ab429730c946d6322036206c25069627b363a32a6067ebfd0c5bd5f6",
            "index.json":"9b9061563adef4735814e4e6bc44022e3bf9a7ca1db3ad304386a89348d39070"
        }.items():
            self.assertEqual(sha256((D/key).read_bytes()).hexdigest(), digest)
        self.assertEqual(self.summary["trees"], r.TREES)
        self.assertEqual(self.summary["native_trials_run_here"], 0)
        self.assertEqual(self.summary["official_readers_run_here"], 0)

    def test_old_locked_paths(self):
        original, scope = r.original()
        routes = cut(self.files, "routes")
        gates = cut(self.files, "gates")
        self.assertEqual(routes | gates, set(original["files"]))
        self.assertEqual(sorted(routes & gates), scope["shared"])
        self.assertEqual((len(routes), len(gates), len(routes | gates)), (44,57,95))
        for row in self.files:
            k = row["path"]
            if k in original["files"]:
                self.assertEqual(original["files"][k], [row["both_blob"],row["sha256"]])
        self.assertEqual({k: [len(v["source_paths"]), v["status"]] for k,v in original["gates"].items()},
                         self.summary["registers"]["gates"])

    def test_rosters(self):
        self.assertEqual(len(self.files), len(set(z["path"] for z in self.files)))
        self.assertEqual(len(self.files), 148)
        groups = self.summary["groups"]
        for name in ("gates","routes","joint","fixed","support","contracts","lifetime","context"):
            self.assertEqual(len(cut(self.files, name)), groups[name])
        for label, count in groups["overlap"].items():
            a, b = label.split("+")
            self.assertEqual(len(cut(self.files,a) & cut(self.files,b)), count)
        lifetime = cut(self.files, "lifetime")
        self.assertEqual(len(lifetime-(cut(self.files,"gates")|cut(self.files,"routes"))), 11)
        self.assertEqual(len(self.summary["lifetime"]["current_vs_frozen_changed"]), 9)
        self.assertIsNone(self.summary["lifetime"]["qualification"]["actual_lifetime_failure_bound"])
        self.assertEqual(groups["joint"], 23)
        self.assertLess(cut(self.files,"fixed"),cut(self.files,"joint"))
        self.assertLess(cut(self.files,"contracts"),cut(self.files,"support"))

    def test_no_promotions(self):
        spec = self.summary["joint"]
        self.assertEqual(spec["qualification"], "HOLD_NO_GO")
        self.assertIs(spec["production_activation"], False)
        self.assertIs(spec["security_probability_calibrated"], False)
        self.assertIsNone(spec["actual_lifetime_failure_bound"])
        self.assertEqual({k:len(v) for k,v in spec["unknown_parameters"].items()},
                         {"clocks":3,"delivery":3,"lifetime":3,"participation":4,"resources":5})
        self.assertTrue(all(z is None for q in spec["unknown_parameters"].values() for z in q.values()))
        self.assertEqual(Counter(z["status"] for z in spec["obligations"].values()), {"open":13})
        self.assertEqual({z["contract"] for z in spec["obligations"].values()},cut(self.files,"contracts"))
        self.assertTrue(all(x["failure_bound"] is None for x in spec["properties"].values()))
        self.assertEqual(len(spec["properties"]),5)
        self.assertEqual(len(self.summary["reference"]["transition_unclosed"]),18)
        self.assertTrue(all(v is False for v in self.summary["reference"]["assertions"].values()))
        self.assertTrue(all(v is False for v in self.summary["successor"]["flags"].values()))

    def test_changes(self):
        prior = self.summary["joint"]["historical_to_current"]
        self.assertEqual(len(prior), 4)
        self.assertEqual(len(self.delta),10)
        self.assertEqual(Counter(z["status"] for z in self.delta), {"A":4, "M":6})
        self.assertEqual(Counter(z["row_change"] for z in self.delta),
                         {"register":2,"added-row":3,"updated-row":5})
        self.assertFalse({z["path"] for z in self.delta}.intersection(z["path"] for z in self.files))
        for z in self.files:
            if z["path"] in prior:
                then = prior[z["path"]]
                self.assertNotEqual(then["historical_sha256"], z["sha256"])
                self.assertEqual(then["current_sha256"], z["sha256"])
                self.assertNotEqual(then["historical_blob"], z["both_blob"])
        extra = self.summary["successor"]
        self.assertEqual(extra["preserved"]+extra["updated"], extra["v10_entries"])
        self.assertEqual(extra["v10_entries"]+extra["added"], extra["v11_entries"])

    def test_selected_git(self):
        if SOURCE is None:
            self.skipTest("pass --repo to check immutable Git objects")
        g = r.Repository(SOURCE)
        guest = "trillionnium/crates/trnm-crypto-primitives/guests/w1-risc0/backend-manifest.json"
        for rev, field in [(r.OLD,"v10b_blob"),(r.NEW,"v11_blob")]:
            expected = {x["path"]:x["both_blob"] for x in self.files}
            expected.update({z["path"]:z[field] for z in self.delta if z[field] != "0"*40})
            observed = {}
            for line in g.git("ls-tree", "-r", rev, "--", *sorted(expected), guest).decode().splitlines():
                identity, name = line.split("\t")
                observed[name] = identity.split()[2]
            self.assertEqual(observed, expected)
            spec = json.loads(g.git("show", rev+":"+r.J))
            self.assertEqual(spec["unknown_parameters"], self.summary["joint"]["unknown_parameters"])
            self.assertEqual(spec["properties"], self.summary["joint"]["properties"])
            for key, value in self.summary["joint"]["obligations"].items():
                self.assertEqual({k:spec["obligations"][key][k] for k in value},value)
            for path, oid in expected.items():
                self.assertRegex(oid, r"^[0-9a-f]{40}$")
        changed = g.git("diff","--name-only","--no-renames", r.OLD,r.NEW).decode().splitlines()
        self.assertEqual(changed,[x["path"] for x in self.delta])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path)
    SOURCE = parser.parse_args().repo
    unittest.main(argv=["test_reuse"], verbosity=2)
