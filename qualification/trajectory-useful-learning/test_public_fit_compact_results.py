from pathlib import Path
import json
from unittest import TestCase


class Accounting(TestCase):
    def test_every_scenario(self):
        root = Path(__file__).parent
        r = json.loads((root/"public_fit_compact_results.json").read_bytes())
        old = json.loads((root/"public_fit_order_results.json").read_bytes())
        self.assertEqual(r["training"],old["training"])
        self.assertEqual(r["seed"],old["seed"])
        self.assertFalse(r["external_consumers"] or r["production"] or r["payment"])
        self.assertTrue(all(r["checks"].values()))
        n = probes = total = 0
        for k,s in r["scenarios"].items():
            spent = 0
            moved = (2828//int(k)+1) if int(k) else 0
            self.assertEqual(s["moved"],moved)
            self.assertEqual(s["wire"]["delta"],1+33*moved)
            for label in ("train","stale"):
                self.assertEqual(s["wire"][label],8+(3*s["widths"][label]+4)//5)
            for part,row in s["partitions"].items():
                for mode,d in row.items():
                    expected = old["partitions"][part]["observations"][mode]["full_index"]
                    fixed = expected["period"]-41*expected["lookups"]
                    entries = d["methods"]
                    for name,v in entries.items():
                        n += v["items"]
                        probes += v["lookups"]
                        self.assertEqual(v["receipt"],expected["receipt"])
                        self.assertEqual(v["first"]+v["second"]+v["third"],v["items"])
                        self.assertEqual(v["items"]+v["second"]+2*v["third"],v["lookups"])
                        self.assertEqual(v["period"],fixed+41*v["lookups"])
                        self.assertEqual(v["cold"],v["period"]+v["pre"]+v["update"])
                        spent += v["cold"]
                        if name in ("delta","refresh"):
                            self.assertEqual(v["pre"],entries["stale"]["pre"])
                            self.assertEqual(v["update"],4+s["wire"][name])
                            self.assertEqual(v["items"],v["first"])
                        else:
                            self.assertEqual(v["pre"],4+s["wire"][name])
                    base = entries["stale"]
                    self.assertEqual(base["first"]+d["moved"],base["items"])
                    for m,expected_range in d["thresholds"]["upgrade"].items():
                        extra = base["period"]-entries[m]["period"]
                        cost = entries[m]["update"]
                        self.assertEqual(expected_range,[cost//extra+1,None] if extra>0 else [])
            self.assertEqual(s["total"],spent+s["setup"]+100)
            self.assertEqual(s["total"],sum(x["tx"]+x["rx"]+x["close"] for x in s["billing"]))
            total += s["total"]
        self.assertEqual((n,probes,total),(132360,193418,25319146))

    def test_direction(self):
        for direction,suffix in ((False,"times"),(True,"repeat")):
            r = json.loads(Path(__file__).with_name("public_fit_compact_"+suffix+".json").read_bytes())
            self.assertEqual(direction,r["reverse"])
            self.assertGreater(r["run"]["wall_ns"],0)
            self.assertEqual(set(r["details"]),{"0","1","2","4","16"})
