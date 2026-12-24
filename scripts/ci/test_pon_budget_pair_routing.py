"""Check historical-v4 versus current budget lane routing without changing controls."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import unittest

import run_pon_budget_controls as runner

HISTORICAL_DRIVER = "83c8c076550ee620f63a889d5f6f14f9a3192a07"
DOMAIN = "historical-v4-identical-input"
WORKFLOW = runner.ROOT / ".github/workflows/pon-budget-controls.yml"
HISTORICAL_DRIVER_SHA256 = "73c94e18183ee77a5322a6ed104be03b1dfb9207cb40bef694868427b781b596"

def git(*args):
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    return subprocess.check_output(["git", "--no-replace-objects", *args],
                                   cwd=runner.ROOT, env=env, stderr=subprocess.PIPE)

def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def historical_input_audit():
    """Require actual prior Git blobs and byte equality, not a native run claim."""
    driver = HISTORICAL_DRIVER
    original = git("show", driver + ":scripts/ci/run_pon_budget_controls.py")
    if identity(original)["sha256"] != HISTORICAL_DRIVER_SHA256:
        raise ValueError("historical driver bytes differ")
    report = {"driver": driver, "tree": git("rev-parse", driver+"^{tree}").decode().strip(),
              "driver_script": identity(original),
              "driver_tests": identity(git("show", driver+":scripts/ci/test_pon_budget_controls.py")),
              "source_pairs": {}, "native_control_processes_started": 0,
              "current_fixed_is_historical_pair": False}
    for mode,(subject,expected_tree) in runner.BEFORE_SOURCES.items():
        if git("rev-parse",subject+"^{tree}").decode().strip()!=expected_tree:
            raise ValueError("historical subject tree differs: "+mode)
        rows={}
        for relatives in runner.same_input_groups(mode).values():
            for path in relatives:
                a,b=git("show",subject+":"+path),git("show",driver+":"+path)
                subject_blob=git("rev-parse",subject+":"+path).decode().strip()
                driver_blob=git("rev-parse",driver+":"+path).decode().strip()
                if a!=b or subject_blob!=driver_blob:
                    raise ValueError("historical source-pair input differs: "+path)
                rows[path]={"blob":subject_blob,**identity(a)}
        report["source_pairs"][mode]={"subject":subject,"tree":expected_tree,"driver":driver,"inputs":rows}
    report["historical_fixed"]={"driver":driver,"subject":driver,"mode":"fixed","pair_domain":DOMAIN}
    return report

class BudgetPairRouting(unittest.TestCase):
    def setUp(self):
        self.text=WORKFLOW.read_text()
        self.component,self.historical=self.text.split("\n  historical-fixed-controls:",1)

    def test_literal_four_lanes_and_true_current_fixed(self):
        self.assertEqual(self.text.count("source: [budget-before-v3, pool-before-v3, pool-scan-before-v2, fixed]"),1)
        self.assertIn("DRIVER_SHA: ${{ matrix.source == 'fixed' && (github.event.pull_request.head.sha || github.sha) || '"
                      + HISTORICAL_DRIVER + "' }}",self.component)
        for mode,(sha,_) in runner.BEFORE_SOURCES.items():
            self.assertIn("matrix.source == '"+mode+"' && '"+sha+"'",self.component)
        self.assertIn("|| github.event.pull_request.head.sha || github.sha }}",self.component)
        self.assertIn("current-fixed-standalone",self.component)
        self.assertIn(DOMAIN,self.component)

    def test_independent_historical_fixed(self):
        self.assertNotIn("matrix.source",self.historical)
        self.assertIn("DRIVER_SHA: "+HISTORICAL_DRIVER,self.historical)
        self.assertIn("SUBJECT_SHA: "+HISTORICAL_DRIVER,self.historical)
        self.assertIn("PAIR_DOMAIN: "+DOMAIN,self.historical)
        self.assertIn('--mode fixed --out "$OUT/native"',self.historical)
        self.assertIn("pon-budget-controls-historical-fixed-",self.historical)
        self.assertIn("scope=component-controls-only",self.historical)

    def test_original_runner_and_unsuppressed_failures_both_jobs(self):
        for block in (self.component,self.historical):
            for value in ("path: driver","path: subject","fetch-depth: 0","persist-credentials: false",
                          "rustup toolchain install 1.95.0","driver/scripts/ci/test_pon_budget_controls.py",
                          "driver/scripts/ci/run_pon_budget_controls.py",'--driver-sha "$DRIVER_SHA" --source-sha "$SUBJECT_SHA"',
                          "if: always()","if-no-files-found: error","timeout-minutes: 60"):
                self.assertIn(value,block)
            self.assertNotIn("continue-on-error:",block)
        self.assertEqual(self.text.count("run_pon_budget_controls.py \\"),2)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-historical-pins",action="store_true")
    args=parser.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(BudgetPairRouting))
    if not result.wasSuccessful():raise SystemExit(1)
    if args.verify_historical_pins:print(json.dumps(historical_input_audit(),sort_keys=True))
