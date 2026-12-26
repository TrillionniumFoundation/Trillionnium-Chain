import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from public_generation import EXITS, Generations
from public_step_run import FIXED


class GenerationTests(unittest.TestCase):
    def setUp(self):
        self.r = json.loads(Path(__file__).with_name("public_generation_results.json").read_bytes())

    def test_every_observation(self):
        self.assertFalse(self.r["authority"] or self.r["settlement"])
        self.assertEqual(self.r["original"],["unknown"]*2)
        self.assertEqual(len(self.r["exits"]),2)
        self.assertEqual(set(self.r["refused"]),{"gap","missing","earlier","inconsistent"})
        for i,rows in enumerate(self.r["exits"]):
            self.assertEqual(rows.keys(),EXITS.keys())
            for name,row in rows.items():
                visible = name in ("after-rename","no-reply")
                self.assertEqual((row["before"],row["after"]),(i+visible,i+1))
                self.assertEqual(row["retries"],[
                    ["duplicate" if visible else "applied",i+1],["duplicate",i+1]])
                for stage,k in (("initial",i+visible),("final",i+1)):
                    files = row[stage]["published"]
                    self.assertEqual(files["files"],4*(k+1))
                    self.assertEqual(files["bytes"],168*(k+1)+1461*k*(k+1)//2)
                self.assertEqual(row["initial"]["objects"],row["final"]["objects"])
                self.assertEqual(row["initial"]["work"],row["final"]["work"])
                self.assertEqual(row["initial"]["work"]["files"]==0,visible)

    def test_all_races(self):
        self.assertEqual(len(self.r["races"]),2)
        for i,results in enumerate(self.r["races"]):
            applied = ["applied",i+1]
            self.assertEqual(results["same"],[applied,["duplicate",i+1]])
            self.assertEqual(results["different"],[applied,["stale",None]])

    def test_no_initial_or_partial_state(self):
        with TemporaryDirectory() as s:
            p = Path(s)
            (p/"published").mkdir()
            (p/"work"/"0").mkdir(parents=True)
            client = Generations(p/"unused",p,FIXED.scope)
            with self.assertRaises(ValueError):
                client.count()
            (p/"published"/"0").mkdir()
            with self.assertRaises(ValueError):
                client.count()
            with self.assertRaises(ValueError):
                client.load("other")

    def test_stage_control(self):
        with self.assertRaises(ValueError):
            Generations("unused",Path("."),FIXED.scope,"not-a-phase")
