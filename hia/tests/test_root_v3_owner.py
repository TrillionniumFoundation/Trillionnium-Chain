"""Complete original RootV3 verifier ownership and actual kernel controls."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class RootV3Owner(unittest.TestCase):
    def test_actual_dual_family_verification_private_budget_and_kernel_refusals(self):
        supplied = os.environ.get("TRNM_HIA_ROOT_V3_OUTPUT")
        output = (Path(tempfile.mkdtemp(prefix="trnm-hia-root-v3-")) / "observations"
                  if supplied is None else Path(supplied))
        self.assertTrue(output.is_absolute(), "RootV3 evidence output must be absolute")
        output.mkdir(mode=0o700)
        repository = Path(__file__).resolve().parents[2]
        stages = [
            ("qualification", ["-m", "hia.platform.root_v3.qualify", "--output", str(output / "qualification")]),
            ("independent-reader", ["-m", "hia.platform.root_v3.verify", "--directory", str(output / "qualification"),
                                    "--output", str(output / "independent-reader.json")]),
        ]
        for name, arguments in stages:
            with (output / (name + ".stdout.raw")).open("xb") as stdout, (output / (name + ".stderr.raw")).open("xb") as stderr:
                result = subprocess.run([sys.executable, "-B", *arguments], cwd=repository,
                                        stdout=stdout, stderr=stderr, timeout=900, check=False)
            self.assertEqual(result.returncode, 0, f"{name}: complete evidence retained in {output}")
        report = json.loads((output / "qualification/report.json").read_text())
        reader = json.loads((output / "independent-reader.json").read_text())
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["source_after"]["status"], "PASS")
        self.assertEqual(len(report["controls"]), 14)
        self.assertEqual(reader["status"], "PASS")
        self.assertEqual(reader["controls"], 14)
        self.assertEqual(reader["kernel_controls"], 9)
        self.assertFalse(reader["trusted_current_root_authority"])
        self.assertFalse(reader["hosted_ci_claim"])


if __name__ == "__main__":
    unittest.main()
