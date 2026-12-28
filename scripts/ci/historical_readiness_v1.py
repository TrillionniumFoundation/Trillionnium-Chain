"""Historical v1 orchestration for its exact reviewed public path projection.

Run in a fresh process inside the original measured worktree. Its validator
owns source, environment, pipeline, store, socket and attribution semantics.
The retained file inventory and command predicates must both hold. Only
the v1 and nested regression path tokens have different representations.
"""
import importlib.util
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from check_client_confirmation_evidence import validate as baseline_validate
from check_public_readiness_evidence import validate_artifacts
from evidence_projection import READINESS, interpret_commands


def original_validator(root):
    script = root / 'scripts/ci/check_public_readiness_evidence.py'
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    digest = '5a959a30e89afc02d23db726d381aba7c0114f1b590a59914cde0aaa0f0636b2'
    if head != READINESS or script.is_symlink() or sha256(script.read_bytes()).hexdigest() != digest:
        raise ValueError('unexpected readiness v1 validator')
    sys.path.insert(0, str(script.parent))
    spec = importlib.util.spec_from_file_location('measured_readiness_v1', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The v1 command matrix is preserved, including its original build arguments,
# pipeline sizes, confirmed transfers, exact socket invocation and authority flags.
def validate(root, folder):
    h = original_validator(root)
    h.require(not folder.is_symlink(), 'symlink evidence root')
    manifest = h.load(h.safe(folder,'manifest.json'))
    h.require(manifest['schema'] == 'trnm-public-readiness-evidence-v1', 'manifest schema')
    validate_artifacts(root,folder,manifest)
    for name in manifest['files']:
        if name.endswith('.json'):
            h.scope_flags(h.load(h.safe(folder,name)))
    report = h.load(h.safe(folder,'qualification.json'))
    h.require(report['schema'] == 'trnm-public-readiness-engineering-v1', 'qualification schema')
    for value in (manifest,report):
        h.require(value['source_clean'] is True and value['all_commands_passed'] is True, 'failed/dirty engineering run')
        for flag in h.FLAGS: h.require(value[flag] is False, 'unsupported authority '+flag)
    h.require(report['source_clean_after'] is True and 'error' not in report, 'incomplete run')
    commit = h.validate_source(root,report,manifest)
    h.validate_environment(root,report,h.load(h.safe(folder,'baseline/qualification.json')))
    interpret_commands(report)
    records = report['results']
    required = {'full-native-reference-regression','pipeline-build','bounded-model-attribution',h.SOCKET_RUN,h.NEGATIVE_RUN,h.SOURCE_NEGATIVE_RUN,h.SOURCE_PREPARATION_RUN,*h.TESTS} | {'pipeline-'+p+'-'+a for p,a in h.CASES}
    h.require(len(records) == len(required) and {r['name'] for r in records} == required, 'command matrix')
    by_name = {r['name']:r for r in records}
    for row in records:
        h.require(type(row['returncode']) is int and row['returncode'] == 0 and row['timed_out'] is False, 'failed command')
        h.integer(row['elapsed_ns'],1)
        h.require(row['vram_bytes'] is None and row['log'] in manifest['files'] and isinstance(row['command'],list) and row['command'], 'command evidence')
        if row['peak_rss_kib'] is not None: h.integer(row['peak_rss_kib'],1)
        text = h.safe(folder,row['log']).read_text()
        if row['name'] in h.TESTS:
            h.require(row['command'][0].endswith('python3') and row['command'][1:] == ['formal/pon-nakamoto-v1/'+row['name']+'.py'], 'Python invocation')
            h.require(re.search(r'(?m)^Ran [1-9]\d* tests?\b',text) and re.search(r'(?m)^OK\s*$',text), 'Python actual outcome')
        if row['name'] in (h.NEGATIVE_RUN,h.SOURCE_NEGATIVE_RUN):
            target = 'scripts/ci/test_public_readiness_evidence.py' if row['name'] == h.NEGATIVE_RUN else 'scripts/ci/test_evidence_sources.py'
            h.require(row['command'][0].endswith('python3') and row['command'][1:] == [target], 'negative-test invocation')
            h.require(re.search(r'(?m)^Ran [1-9]\d* tests?\b',text) and re.search(r'(?m)^OK\s*$',text), 'negative-test actual outcome')
        if row['name'] == h.SOURCE_PREPARATION_RUN:
            h.require(row['command'][0].endswith('python3') and row['command'][1:] == ['scripts/ci/prepare_evidence_sources.py'], 'source-preparation invocation')
            h.validate_source_preparation(root,text,commit)
    baseline_command = by_name['full-native-reference-regression']['command']
    h.require(baseline_command[0].endswith('python3') and baseline_command[1] == 'scripts/run_evaluation_qualification.py' and '--native-node' in baseline_command and baseline_command[baseline_command.index('--source')+1] == commit, 'baseline command/source')
    baseline = baseline_validate(root=root,evidence=folder/'baseline')
    h.require(baseline['measured_commit'] == commit and baseline['runtime_matches'] is True and baseline['native_development_entry'] is True, 'baseline execution scope')
    build = by_name['pipeline-build']['command']
    h.require(build == ['cargo','build','--offline','--locked','--release','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--examples','--bins'], 'pipeline actual build')
    h.digest(report['pipeline_binary_sha256'])
    transfers = 0
    for pattern, profile in h.CASES:
        name = 'pipeline-'+pattern+'-'+profile
        command = by_name[name]['command']
        h.require(len(command) == 7 and Path(command[0]).name == 'continuous_pipeline' and Path(command[1]).name == name, 'pipeline invocation')
        transfers += h.validate_pipeline(root,folder/name,pattern,profile,command)
        output = json.loads(h.safe(folder,by_name[name]['log']).read_text().splitlines()[-1],object_pairs_hook=h.unique)
        summary = h.load(folder/name/'summary.json')
        h.require(output['accepted_transactions'] == output['confirmed_transactions'] == summary['accepted_transactions'] and output['public_qualified'] is False, 'pipeline execution output')
    socket = by_name[h.SOCKET_RUN]
    h.require(socket['command'] == ['cargo','test','--offline','--locked','--release','--manifest-path','trillionnium/Cargo.toml',
            '-p','trnm-pon-node','--test','protected_ingress','sustained_protected_socket_cost_campaign',
            '--','--exact','--ignored','--nocapture','--test-threads=1'], 'socket exact invocation')
    h.validate_socket_log(h.safe(folder,socket['log']).read_text())
    h.validate_attribution(root,folder/'attribution',by_name['bounded-model-attribution']['command'],commit)
    h.require(report['environment']['cargo_jobs'] == 2 and report['environment']['test_threads'] == 1 and report['environment']['gpu_used'] is False and report['environment']['vram_bytes'] is None, 'environment scope')
    return {'measured_commit':commit,'current_source_qualified_by_this_check':False,'runtime_matches':False,
            'engineering_observations_verified':True,'pipeline_cases':4,'actual_confirmed_transfers':transfers,
            **{flag:False for flag in h.FLAGS}}


if __name__ == '__main__':
    print(json.dumps(validate(Path.cwd(), Path(sys.argv[1]).absolute()), sort_keys=True))
