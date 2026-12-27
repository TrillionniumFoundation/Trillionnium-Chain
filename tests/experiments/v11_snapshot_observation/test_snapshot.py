"""Check the direct-compiler evidence and rerun the named reader on retained transcripts."""
from pathlib import Path
import argparse
import json
import re
import subprocess
import sys
import tempfile
import unittest
from compile_test import TREE,HEAD,BASE,IMAGE,digest,SCOPE
from run_checks import CHECKER

HERE=Path(__file__).resolve().parent
REPO=None
BIN="b33e6911364e8d17750488c5743cb06225c7752987be4da116294cb92a4ef2a0"


class Readback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build=json.loads((HERE/"build.json").read_bytes())
        cls.tests=json.loads((HERE/"tests.json").read_bytes())

    def test_build(self):
        r=self.build
        self.assertEqual((r["head"],r["tree"],r["base"],r["prior_image"]),(HEAD,TREE,BASE,IMAGE))
        self.assertEqual((r["binary"],self.tests["binary"],r["listed"],r["exit"]),(BIN,BIN,1704,0))
        self.assertEqual(r["flags"],["--edition=2021","--crate-name","trnm_pon_node","--test",
            "src/lib.rs","--cfg",'feature="default"',"-C","opt-level=1","-C","debuginfo=0",
            "-C","overflow-checks=yes","-C","debug-assertions=yes"])
        self.assertTrue(r["compiler"].startswith("rustc 1.95.0 "))
        self.assertGreater(r["elapsed_ns"],0)
        self.assertEqual(len(r["dependencies"]),21)
        for k,entry in r["dependencies"].items():
            self.assertRegex(entry["name"],"^lib"+k+"-[0-9a-f]{16}[.]rlib$")
            self.assertEqual(len(bytes.fromhex(entry["sha256"])),32)
            self.assertEqual(len(bytes.fromhex(entry["fingerprint"])),8)
        self.assertFalse(any((r["cargo_build"],r["production"],self.tests["production"],self.tests["hosted"])))

    def test_exact(self):
        t=self.tests
        self.assertEqual(t["checker"],CHECKER)
        names=[z["name"]for z in t["exact"]]
        self.assertEqual(len(set(names)),39)
        self.assertEqual(len(names),39)
        for row in t["exact"]:
            name=row["name"]
            self.assertTrue(name.startswith(SCOPE))
            self.assertEqual((row["exit"],row["reader_exit"]),(0,0))
            self.assertEqual(row["verdict"],dict(result="PASS",executed_tests=1,
                           scope="named-libtest-execution-only",test=name))
            self.assertGreater(row["elapsed_ns"],0)
            self.assertRegex(row["body"],r"\A\nrunning 1 test\ntest "+re.escape(name)+
                            r" \.\.\. ok\n\ntest result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; "
                            r"1703 filtered out; finished in [\d.]+s\n\n\Z")
        self.assertIn(SCOPE+"tests::registry_snapshot_does_not_omit_unrelated_accepted_connections",names)
        self.assertEqual(sum("::snapshot_lock_tests::"in x for x in names),3)

    def test_groups(self):
        groups=self.tests["groups"]
        self.assertEqual([x["threads"]for x in groups],[1,4,4,1])
        for z in groups:
            self.assertGreater(z["elapsed_ns"],0)
            self.assertEqual(z["exit"],0)
            methods=re.findall(r"^test (\S+) \.\.\. ok$",z["body"],re.M)
            self.assertEqual(sorted(methods),sorted(x["name"]for x in self.tests["exact"]))
            self.assertIn("39 passed; 0 failed; 0 ignored; 0 measured; 1665 filtered out;",z["body"])

    def test_first_party_reader(self):
        if REPO is None:
            self.skipTest("supply --source to rerun V11 reader")
        git=lambda *a:subprocess.check_output(["git",*a],cwd=REPO,text=True).strip()
        self.assertEqual((git("rev-parse","HEAD"),git("rev-parse","HEAD^{tree}"),git("status","--porcelain")),
                         (HEAD,TREE,""))
        reader=REPO/"scripts/ci/check_required_native_test.py"
        self.assertEqual(digest(reader),CHECKER)
        with tempfile.TemporaryDirectory()as d:
            for i,z in enumerate(self.tests["exact"]):
                path=Path(d)/str(i)
                path.write_bytes(z["body"].encode())
                r=subprocess.check_output([sys.executable,"-B",reader,path,"--test",z["name"]],cwd=REPO)
                self.assertEqual(json.loads(r),z["verdict"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    a,extra=p.parse_known_args()
    REPO=a.source.resolve()if a.source else None
    unittest.main(argv=[sys.argv[0]]+extra)
