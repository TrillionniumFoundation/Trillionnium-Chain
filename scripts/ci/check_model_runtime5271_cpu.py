#!/usr/bin/env python3
"""Run only the explicit Transformers 5.27.1 CPU migration controls.

This entry never runs a pretrained campaign, broad protocol suite or hosted job.
The 24 loader, 5 ordinary-entry, 8 profile and 3 legacy-merge controls use
local synthetic data.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import unittest


SCHEMA = 'trnm-runtime5271-cpu-selected-check-v1'
GROUPS = (
    # The ordinary entry establishes Torch's one-time inter-op configuration.
    ('test_llm_runtime_5271_torch', 5),
    ('test_llm_base_material_5271_v4_torch', 24),
    ('test_llm_runtime_5271_profile', 8),
    ('test_llm_runtime_5271_legacy_merges', 3),
)
QUALIFICATIONS = {
    'public_network_ready': False,
    'authenticated_inference_accepted': False,
    'independent_accepted': False,
    'prospective_accepted': False,
    'public_reward_eligible': False,
    'full_pretrained_campaign': False,
    'new_hosted_campaign': False,
    'cell_hepta_release_qualified': False,
    'production_activation': False,
}


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    report = dict(schema=SCHEMA, expected_tests=40, tests_run=0,
                  qualifications=dict(QUALIFICATIONS), result='REFUSED')
    if os.environ.get('TRNM_TRANSFORMERS5271_TENSOR_TESTS') != '1':
        report['error'] = 'RUNTIME5271_EXPLICIT_TENSOR_OPT_IN_REQUIRED'
        print(json.dumps(report, sort_keys=True))
        return 2
    scripts = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(scripts))
    try:
        # Both modules are data-only at import. Establish policy before importing
        # any optional model packages or loading the selected test modules.
        import llm_runtime_pilot as runtime
        import llm_base_material_5271_v4 as material
        runtime.establish_cpu_offline_policy()
        material.runtime_guard()
        report.update(model_runtime=runtime.model_runtime_profile(),
                      runner_source_sha256=runtime.file_sha(__file__),
                      runtime_components=runtime.run_components())
        loader = unittest.TestLoader()
        groups = [(name, expected, loader.loadTestsFromName(name))
                  for name, expected in GROUPS]
        report['groups'] = [dict(module=name, expected=expected,
                                 discovered=suite.countTestCases(),
                                 source_sha256=runtime.file_sha(scripts / (name + '.py')))
                            for name, expected, suite in groups]
        if loader.errors or any(suite.countTestCases() != expected
                                for _, expected, suite in groups):
            report.update(error='RUNTIME5271_TEST_SELECTION_CHANGED', loader_errors=loader.errors)
            print(json.dumps(report, sort_keys=True))
            return 2
        suite = unittest.TestSuite(group for _, _, group in groups)
        if suite.countTestCases() != 40:
            raise ValueError('RUNTIME5271_TEST_COUNT')
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        passed = (result.testsRun == 40 and result.wasSuccessful() and not result.skipped)
        report.update(result='PASS' if passed else 'FAIL', tests_run=result.testsRun,
                      skipped=len(result.skipped),
                      skipped_names=[str(test) for test, _ in result.skipped],
                      failure_names=[str(test) for test, _ in result.failures],
                      error_names=[str(test) for test, _ in result.errors])
        print(json.dumps(report, sort_keys=True))
        return 0 if passed else 1
    except Exception as error:
        report.update(error_type=type(error).__name__, error=str(error))
        print(json.dumps(report, sort_keys=True))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
