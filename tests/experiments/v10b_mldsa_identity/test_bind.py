"""Finite interoperability observations and identification tests only."""
import copy
from pathlib import Path
import sys
import unittest

import bind
import annotate

D = bind.D
source = None


class Results(unittest.TestCase):
    def setUp(self):
        self.dev = bind.c.read(D/"dev.json")
        self.release = bind.c.read(D/"release.json")

    def test_compare(self):
        s = annotate.compare(self.dev,self.release,source)
        self.assertEqual(s,bind.c.read(D/"summary.json"))
        self.assertTrue(s["version_label_correction_required"])
        self.assertFalse(s["whole_chain_pq_qualified"])

    def test_preserve_label(self):
        self.dev["original"]["canonical_backend"] = self.dev["observation"]
        with self.assertRaisesRegex(ValueError,"unchanged original"):
            annotate.check(self.dev)

    def test_profile_identity(self):
        self.dev["binary"] = self.release["binary"]
        with self.assertRaisesRegex(ValueError,"executed example"):
            annotate.compare(self.dev,self.release)

    def test_scope(self):
        self.release["original"]["independent_security_accepted"] = True
        with self.assertRaisesRegex(ValueError,"unchanged original"):
            annotate.compare(self.dev,self.release)

    def test_build(self):
        for field in ("kind","filename","sha256"):
            with self.subTest(field=field):
                d = copy.deepcopy(self.dev)
                d["cargo"]["ml_dsa"][field] = "other"
                with self.assertRaises(ValueError):
                    annotate.check(d)

    def test_no_inference_from_equal_name(self):
        a = self.dev["lock"]
        member = dict(name=bind.NAME,version=a["crate_version"],id="local",source=None)
        dep = dict(name=bind.LIB,version=a["version"],id=self.dev["resolved"],source=a["source"])
        edge = dict(name="ml_dsa",pkg=dep["id"],dep_kinds=[dict(kind=None,target=None)])
        graph = dict(packages=[member,dep],workspace_members=["local"],
                     resolve=dict(nodes=[dict(id="local",deps=[edge])]))
        self.assertEqual(bind.edge(graph,a),("local",dep["id"]))
        edge["dep_kinds"][0]["kind"] = "dev"
        with self.assertRaisesRegex(ValueError,"normal direct"):
            bind.edge(graph,a)
        graph["resolve"]["nodes"][0]["deps"].clear()
        with self.assertRaisesRegex(ValueError,"resolved edge"):
            bind.edge(graph,a)

    def test_ambiguous_lock(self):
        p = self.dev["lock"]
        package = dict(name=p["crate"],version=p["crate_version"],dependencies=[p["dependency"]])
        dep = dict(name=p["dependency"],version=p["version"],source=p["source"],checksum=p["checksum"])
        lock = dict(package=[package,dep])
        self.assertEqual(bind.lock_version(lock),p)
        lock["package"].append(dict(dep,version="0.1.1"))
        with self.assertRaisesRegex(ValueError,"one locked dependency"):
            bind.lock_version(lock)

    def test_digest_and_version(self):
        self.release["resolved"] = self.release["resolved"].replace("0.1.3","0.1.1")
        with self.assertRaisesRegex(ValueError,"locked id"):
            annotate.compare(self.dev,self.release)
        self.dev["logs"]["metadata"] = "n/a"
        with self.assertRaisesRegex(ValueError,"digest shape"):
            annotate.check(self.dev)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--source"]:
        source = Path(sys.argv[2]).resolve()
        del sys.argv[1:3]
    unittest.main()
