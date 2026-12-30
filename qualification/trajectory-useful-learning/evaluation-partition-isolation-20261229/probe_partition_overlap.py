"""Reproduce producer/verifier partition checks with fabricated model fixtures.

--source-ref loads only evaluation_bundle.py from the named local Git revision;
unchanged dependencies and fixture constructors come from this checkout.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import types


ROOT = Path(__file__).resolve().parents[3]
FORMAL = ROOT / 'formal/pon-nakamoto-v1'
sys.path.insert(0, str(FORMAL))

from contract_wire import H, canonical
from evaluation import CONTROL_ORDER
from test_evaluation_bundle import model, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-ref')
    args = parser.parse_args()
    source_path = 'formal/pon-nakamoto-v1/evaluation_bundle.py'
    if args.source_ref:
        revision = subprocess.check_output(
            ['git', 'rev-parse', '--verify', args.source_ref + '^{commit}'],
            cwd=ROOT, text=True).strip()
        source = subprocess.check_output(['git', 'show', revision + ':' + source_path], cwd=ROOT)
    else:
        revision = 'worktree'
        source = (ROOT / source_path).read_bytes()
    implementation = types.ModuleType('partition_overlap_probe_source')
    exec(compile(source, source_path, 'exec'), implementation.__dict__)
    current, candidate = model(0), model(1)
    controls = {name: copy.deepcopy(current) for name in CONTROL_ORDER}
    partitions = {name: rows(name) for name in ('train', 'calibration', 'evaluation')}
    inputs = dict(source_commit='ab' * 20, round_number=1, parent_release='00' * 32,
                  current=current, candidate=candidate, controls=controls)
    original, _ = implementation.freeze_bundle(**inputs, partitions=partitions)
    observations = []
    for field in ('id', 'source_content_sha256'):
        for count in (1, len(partitions['evaluation'])):
            changed = copy.deepcopy(partitions)
            for index in range(count):
                changed['evaluation'][index][field] = changed['calibration'][index][field]
            try:
                implementation.freeze_bundle(**inputs, partitions=changed)
                producer = 'ACCEPTED'
            except ValueError as error:
                producer = str(error)
            bundle = json.loads(original)
            bundle['partitions']['evaluation'] = implementation.partition_manifest(changed['evaluation'])
            raw = canonical(bundle)
            observation = dict(field=field, overlap_rows=count, producer=producer)
            try:
                result = implementation.evaluate_bundle(
                    raw, H('evaluation-bundle-v3', raw).hex(), changed['evaluation'],
                    'evaluation', calibration_rows=changed['calibration'])
                observation.update(verifier='ACCEPTED', cluster_gate=result['primary']['cluster_gate'],
                                   marginal_value=result['value_claim']['marginal_value'],
                                   public_reward_eligible=result['public_reward_eligible'])
            except ValueError as error:
                observation.update(verifier=str(error))
            observations.append(observation)
    print(json.dumps(dict(schema='evaluation-partition-overlap-diagnostic-v1',
                          implementation_revision=revision, implementation_path=source_path,
                          implementation_sha256=hashlib.sha256(source).hexdigest(),
                          scope='fabricated-input-validation-only', observations=observations), indent=2))


if __name__ == '__main__':
    main()
