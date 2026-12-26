import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from public_generation import EXITS
from public_segments import Segments
from public_step_run import FIXED


class Tests(unittest.TestCase):
    def read(self,key):
        return json.loads(Path(__file__).with_name("public_segments_"+key+".json").read_bytes())

    def test_scratch_without_registration_is_refused(self):
        with TemporaryDirectory() as path:
            root = Path(path)
            folder = root/"work"/"native"
            folder.mkdir(parents=True)
            (root/"published").mkdir()
            file = folder/"snapshot"
            file.write_bytes(b"unowned")
            with self.assertRaises(ValueError):
                Segments("unused",root,FIXED.scope).count()
            self.assertEqual(file.read_bytes(),b"unowned")

    def test_limits(self):
        rows = self.read("cost")
        self.assertEqual([r["n"] for r in rows],[0,1,2,4,8,16,32])
        for r in rows:
            n = r["n"]
            cold = 168+1629*n
            cumulative = 1461*n*(n+1)//2
            self.assertEqual(r["published"],cold)
            self.assertEqual(r["original_projected"],168*(n+1)+cumulative)
            self.assertEqual(r["cold"],[cold,n+1,cumulative,n+1])
            calls = 1+sum(i+1 for i in range(1,n+1))
            work = 168+sum(168+1629*i for i in range(1,n+1))
            total = sum(1461*i*(i+1)//2 for i in range(1,n+1))
            self.assertEqual(r["writer_total"],[work,calls,total,calls+n+1])

    def test_interruption(self):
        study = self.read("results")
        self.assertFalse(study["real_consumer"] or study["settlement"])
        self.assertEqual(len(study["exits"]),2)
        self.assertEqual(set(study["refused"]),{"missing-middle","earlier","missing-suffix",
                                                "unknown-work","partial-suffix"})
        for i,obs in enumerate(study["exits"]):
            self.assertEqual(set(obs),set(EXITS))
            for k,v in obs.items():
                landed = k in ("no-reply","after-rename")
                self.assertEqual(v["before"],i+landed)
                self.assertEqual(v["after"],i+1)
                self.assertEqual(len(v["work"]),1 if landed else 3)
                self.assertTrue(all(z==v["work"][0] for z in v["work"]))
                self.assertEqual(v["replies"],[["duplicate" if landed else "applied",i+1],
                                               ["duplicate",i+1]])
            race = study["races"][i]
            self.assertEqual(race["same"],[["applied",i+1],["duplicate",i+1]])
            self.assertEqual(race["different"],[["applied",i+1],["stale",None]])
