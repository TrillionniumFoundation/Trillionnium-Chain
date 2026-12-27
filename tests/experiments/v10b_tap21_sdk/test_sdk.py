"""Receipt integrity checks for the two local TAP 21 SDK observations."""
import unittest
from verify_sdk import HERE,check,read,verify_cases


class Profiles(unittest.TestCase):
    def test_control(self):
        result=check()
        self.assertEqual(result["distinct_positive_pairs"],18)
        self.assertEqual(result["qualification"],"HOLD_NO_GO")
        self.assertEqual(result["outcomes"]["rust"]["accepted"],37)
        self.assertEqual(result["outcomes"]["sdk"]["accepted"],42)
        self.assertFalse(result["full_updater"])

    def test_repeat_identity(self):
        first=read(HERE/"dev.json")
        second=read(HERE/"release.json")
        self.assertEqual(first["observations"],second["observations"])
        self.assertNotEqual(first["oracle_sha256"],second["oracle_sha256"])

    def test_accounting(self):
        rows=read(HERE/"dev.json")["observations"]
        for trial in [rows[:-1],rows[1:]+rows[-1:]]:
            with self.assertRaises(ValueError):
                verify_cases(trial)
        rows[0]["expected"]=None
        with self.assertRaises(ValueError):
            verify_cases(rows)


if __name__=="__main__":
    unittest.main()
