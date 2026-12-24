"""Repository-relative wrapper around the unmodified historical campaign.

Only output location and the old-study preservation path list are adapted.
The original runner, reference and preregistration remain exact byte copies.
New execution receipts do not replace or rewrite the archived observations.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import time


SOURCE = Path(__file__).resolve().parent
REPOSITORY = SOURCE.parents[1]
EVIDENCE = REPOSITORY / 'evidence/cell-static-reservation-audit-20261217'
FROZEN_NAMES = ('static_capacity_reference.py', 'run_static_campaign.py', 'preregistration.json')
PRIOR_ARTIFACTS = {
    'formal/cell-deadline-capacity-v1/cell_deadline_flow_v1.py':
        'e541a76f82ff7cca83f7f38a9a236823417f5ca23f986ed3dd4baee1ff9e790f',
    'docs/development/specs/pon/CELL_DEADLINE_CAPACITY_V1.md':
        'fd7ce1dc8b52d4e7d7366ef43bd1a3e9921e5b74e7cdea1d926d229d3b61c99e',
    'evidence/cell-deadline-capacity-audit-20261217/local-reference-result.json':
        '80b3545ec9ff938d55c97c8cff08c3cac183ac74a575b2997969e3f7d7337b01',
    'evidence/cell-deadline-capacity-audit-20261217/independent-math-result.json':
        'dd81a35be759450e92f0da749d9417fb7d103b4f2e55c87dccf2c20fabb8721f',
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path,
                        help='new output directory outside the repository; never overwritten')
    args = parser.parse_args()
    require(__debug__, 'The frozen research campaign requires Python assertions; do not use -O.')
    output = args.output.resolve()
    require(not output.exists(), 'Output path already exists; choose a new directory.')
    require(not output.is_relative_to(REPOSITORY), 'Output directory must be outside the repository.')
    archived = json.loads((EVIDENCE/'static_campaign_result.json').read_text())
    require(archived['status'] == 'PASS', 'Archived campaign is not PASS.')
    source_hashes = {name: digest(SOURCE/name) for name in FROZEN_NAMES}
    require(source_hashes == archived['source_sha256'], 'Frozen campaign/source identity mismatch.')
    require(digest(EVIDENCE/'static_comparisons.jsonl.gz') == archived['compressed_records_sha256'],
            'Archived comparison bytes do not match the original receipt.')
    preserved_paths = tuple(REPOSITORY/path for path in PRIOR_ARTIFACTS)
    prior_hashes = {name: digest(REPOSITORY/name) for name in PRIOR_ARTIFACTS}
    require(prior_hashes == PRIOR_ARTIFACTS, 'Published prior-study identity differs; do not rewrite its history.')
    output.mkdir(parents=True, exist_ok=False)
    for name in FROZEN_NAMES:
        shutil.copyfile(SOURCE/name, output/name)
    receipt = dict(schema='cell-static-portable-wrapper-v1', status='STARTED',
        wrapper_sha256=digest(Path(__file__)), frozen_source_sha256=source_hashes,
        original_result_sha256=digest(EVIDENCE/'static_campaign_result.json'),
        prior_published_artifact_sha256=prior_hashes,
        adaptation={'output_directory': str(output),
                    'preservation_paths': list(PRIOR_ARTIFACTS),
                    'algorithm_or_instance_changes': False},
        python=sys.version, original_execution_source_rewritten=False,
        network_executed=False, production_data_availability=False,
        adaptive_online_scheduler_implemented=False)
    began = time.monotonic()
    try:
        # A fresh CLI process imports the staged, unmodified source. Python cache
        # writes are disabled so the repository remains read-only during the run.
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(output))
        spec = importlib.util.spec_from_file_location('_static_portable_execution', output/'run_static_campaign.py')
        campaign = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(campaign)
        campaign.PRESERVE = preserved_paths
        campaign.main()
        actual = json.loads((output/'static_campaign_result.json').read_text())
        require(actual['status'] == 'PASS', 'Rerun did not pass.')
        for key in ('counts', 'negative_inputs_refused', 'auxiliary_y_plan_comparisons',
                    'sequential_records_sha256', 'compressed_records_sha256', 'source_sha256'):
            require(actual[key] == archived[key], 'Rerun differs from original: '+key)
        require({name: digest(SOURCE/name) for name in FROZEN_NAMES} == source_hashes,
                'Repository source changed during execution.')
        require({name: digest(REPOSITORY/name) for name in PRIOR_ARTIFACTS} == prior_hashes,
                'Prior published study changed during execution.')
        receipt.update(status='PASS', counts=actual['counts'],
            sequential_records_sha256=actual['sequential_records_sha256'],
            compressed_records_sha256=actual['compressed_records_sha256'],
            rerun_result_sha256=digest(output/'static_campaign_result.json'),
            original_comparison_bytes_reproduced=True,
            previous_study_unchanged=True, frozen_sources_unchanged=True)
    except Exception as error:
        receipt.update(status='FAIL', error_type=type(error).__name__, error=str(error))
        raise
    finally:
        receipt['wrapper_wall_seconds'] = time.monotonic()-began
        (output/'portable_wrapper_receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({'portable_wrapper_status': receipt['status'],
                      'output': str(output), 'instances': receipt['counts']['instances']}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
