"""Keep the two build profiles, resource balances, selectors and scope distinct."""
from copy import deepcopy
import json
import unittest
import verify as v


class Original(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((v.HERE / "records.json").read_bytes())

    def test_same_summary(self):
        self.assertEqual(v.summary(self.record), json.loads((v.HERE / "summary.json").read_bytes()))

    def test_observations_required(self):
        for k in ("test", "release"):
            for j in range(4):
                with self.subTest(profile=k, position=j):
                    m = deepcopy(self.record)
                    m["runs"][k]["tests"][j]["codes"][2] = 1
                    with self.assertRaises(ValueError):
                        v.summary(m)

    def test_dependency_and_features(self):
        for k in ("test","release"):
            with self.subTest(k=k):
                m = deepcopy(self.record)
                m["runs"][k]["dependency"]["opt_level"] = "0"
                with self.assertRaises(ValueError):
                    v.summary(m)
                m = deepcopy(self.record)
                m["runs"][k]["features"].append("additional")
                with self.assertRaises(ValueError):
                    v.summary(m)

    def test_credit_identity(self):
        r = self.record["runs"]["test"]["tests"][0]
        raw = v.zlib.decompress(v.base64.b64decode(r["transcript"])).decode()
        lines = raw.split(" ... ",1)[1].splitlines()
        a,b,c = map(json.loads, lines[:3])
        v.dispatch(a,b,c)
        a["actual_cpu_flow_after"]["credited_refill_ns"] += 1
        with self.assertRaisesRegex(ValueError, "credit"):
            v.dispatch(a,b,c)


if __name__ == "__main__":
    unittest.main()
