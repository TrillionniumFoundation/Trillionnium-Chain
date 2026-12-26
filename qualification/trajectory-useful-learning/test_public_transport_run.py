import json
import unittest

import public_transport_fit as fit
import public_transport_receiver as rx
import public_transport_run as run
from public_transport_source import HERE, PARTS, digest


class TransportOutcome(unittest.TestCase):
    def test_power(self):
        self.assertFalse(run.sign([1]*19)["gate"])
        self.assertFalse(run.sign([1]*6+[0]*14)["gate"])
        self.assertTrue(run.sign([1]*7+[0]*13)["gate"])
        self.assertEqual(run.sign([0]*20)["one_sided"],"1")
        self.assertFalse(run.sign([1]*19+[-20])["gate"])

    def test_locked_result(self):
        data = (HERE/"public_transport_results.json").read_bytes()
        r = json.loads(data)
        self.assertEqual(digest(data),"8176888ea160c52b8b52c407ffa940c582205346c00b7e5dfb159a67a6dfed93")
        self.assertEqual(r["training"],rx.LOCK)
        self.assertEqual(r["pins"],run.sources())
        self.assertEqual(r["fit_commit"],run.FIT_COMMIT)
        self.assertEqual(set(r["panels"]),set(PARTS[2:]))
        self.assertFalse(any(r[k] for k in ("real_users","admission","payment","consensus","all_panels_passed")))
        self.assertEqual(sum(p["inventory"]["retained_rows"] for p in r["panels"].values()),3117)
        self.assertEqual(sum(p["inventory"]["transported"] for p in r["panels"].values()),183)
        maximum = 0
        for name,panel in r["panels"].items():
            count = panel["inventory"]["transported"]
            chosen = panel["policies"]["learned"]
            self.assertEqual(set(panel["policies"]),set(fit.POLICIES))
            for method,out in panel["policies"].items():
                self.assertEqual(out["consumer"],chosen["consumer"])
                self.assertEqual(sum(out["choices"]),count)
                self.assertEqual(out["consumer"]["rows"],panel["inventory"]["retained_rows"])
                cost = out["cost"]
                self.assertEqual(cost["deployment"],33+{"learned":780,"buckets":16}.get(method,0))
                self.assertEqual(cost["frames"],out["bytes"]+count*(rx.FRAME.size+32))
                self.assertEqual(cost["control"],rx.CONTROL.size+33*count)
                self.assertEqual(cost["reply"],rx.RESULT.size+rx.MATRIX.size+rx.HEAD.size)
                self.assertEqual(cost["total"],sum(cost[k] for k in ("frames","control","deployment","reply")))
            for comparison in panel["versus"].values():
                ref = panel["policies"][comparison["reference"]]
                self.assertEqual(ref["correct"]-chosen["correct"],-comparison["accuracy"]["net"])
                self.assertEqual(comparison["net_after_deployment"],ref["cost"]["total"]-chosen["cost"]["total"])
                self.assertFalse(comparison["pass_both"])
                self.assertLess(comparison["maximum_net_saving"],0)
            maximum += panel["versus"]["accuracy"]["maximum_variable_saving"]
            hia = r["receiving_heads"]["results"]
            self.assertEqual(hia[name]["coordinates"],195)
            self.assertEqual(hia["altered-"+name]["status"],103)
        self.assertEqual(maximum,398)
        self.assertLess(maximum,rx.HEAD.size)
