"""Bounded isolated-host validation; payload arrives on stdin, no shell eval."""
import base64
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time

ROOT = Path('/home/qq/work/chain-retained-panel-b611')
SOURCE = ROOT / 'source'
OUT = ROOT / 'validation-v2'
OUT.mkdir(mode=0o700)
ENV = dict(os.environ, PATH='/home/qq/.cargo/bin:' + os.environ['PATH'],
           CARGO_HOME='/home/qq/hepta-chain-join-5ff3/cargo',
           CARGO_TARGET_DIR=str(ROOT / 'target'), PYTHONPATH='scripts/ci')
results = []


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run(label, argv, timeout=600):
    start = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = subprocess.run(argv, cwd=SOURCE, env=ENV, capture_output=True, timeout=timeout)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    (OUT / (label + '.stdout')).write_bytes(result.stdout)
    (OUT / (label + '.stderr')).write_bytes(result.stderr)
    receipt = dict(label=label, argv=argv, returncode=result.returncode,
                   wall_seconds=time.monotonic()-start,
                   waited_child_user_seconds=after.ru_utime-before.ru_utime,
                   waited_child_system_seconds=after.ru_stime-before.ru_stime,
                   stdout_sha256=sha(result.stdout), stderr_sha256=sha(result.stderr))
    (OUT / (label + '.json')).write_text(json.dumps(receipt, sort_keys=True))
    results.append(receipt)
    print(json.dumps(receipt), flush=True)
    if result.returncode:
        print(result.stderr.decode(errors='replace')[-6000:], flush=True)
    return result.returncode == 0


assert (ROOT / 'campaign-v3/RESULTS.json').is_file(), 'full original campaign is not complete'
assert run('00-preflight', ['bash', 'scripts/project-preflight.sh'])
payload = json.loads(gzip.decompress(base64.b64decode(sys.stdin.read())))
old = json.loads((ROOT / 'campaign-v3/INTENT.json').read_bytes())
freeze = OUT / 'campaign-v3-source'
freeze.mkdir()
example = SOURCE / 'trillionnium/crates/trnm-pon-node/examples'
for name, expected in old['source_sha256'].items():
    raw = (example / name).read_bytes()
    assert sha(raw) == expected, ('tested source changed', name)
    destination = freeze / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(raw)
(freeze / 'qualify_hepta_retained_panel.py').write_bytes((SOURCE / 'scripts/qualify_hepta_retained_panel.py').read_bytes())
for row in payload:
    path = SOURCE / row['path']
    assert path.is_relative_to(SOURCE) and '..' not in path.parts
    raw = base64.b64decode(row['data'])
    assert sha(raw) == row['sha256']
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
rust = ['trillionnium/crates/trnm-pon-node/examples/' + name for name in old['source_sha256']]
source_paths = sorted(set(rust + [row['path'] for row in payload]))
assert run('01-format', ['/home/qq/.cargo/bin/rustfmt', '--edition', '2021', '--config', 'skip_children=true', *rust])
assert run('02-preflight-final', ['bash', 'scripts/project-preflight.sh'])
cargo = ['/home/qq/.cargo/bin/cargo']
common = ['--manifest-path', 'trillionnium/Cargo.toml', '--locked', '--offline']
assert run('03-build', cargo + ['build', *common, '-j', '4', '-p', 'trnm-pon-node', '--example', 'hepta_head_owned_target'])
binary = ROOT / 'hepta_head_owned_target-v3'
assert not binary.exists()
shutil.copyfile(ROOT / 'target/debug/examples/hepta_head_owned_target', binary)
binary.chmod(0o755)
assert binary.stat().st_nlink == 1
assert run('04-metadata', cargo + ['metadata', *common, '--format-version', '1'])
run('05-original-example-tests', cargo + ['test', *common, '-j', '4', '-p', 'trnm-pon-node', '--example', 'hepta_head_owned_target'])
run('06-strict-clippy', cargo + ['clippy', *common, '-j', '4', '-p', 'trnm-pon-node', '--example', 'hepta_head_owned_target', '--', '-D', 'warnings'])
run('07-format-check', ['/home/qq/.cargo/bin/rustfmt', '--check', '--edition', '2021', '--config', 'skip_children=true', *rust])
run('08-negative-source-integrity', ['python3', '-m', 'unittest', '-v', 'test_ci_source_integrity'])
run('09-repository-source-and-links', ['python3', 'scripts/ci/check_repository.py'])
run('10-diff-check', ['git', 'diff', '--check'])

spec = importlib.util.spec_from_file_location('panel', SOURCE / 'scripts/qualify_hepta_retained_panel.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
c = module.Campaign(SOURCE, binary, OUT / 'final-wire')
positive = c.prepare('positive')
observation = c.call('panel-run', positive, 'finish')
assert observation['observation']['outcome'] == 'declared_counts'
assert observation['observation']['counts']['future_success_count_delta'] == 1
assert not observation['evaluation_source_permission'] and observation['m12_unsettled']
c.call('panel-run', positive, 'finish', expected=None, error='HEAD_PANEL_ALREADY_CONSUMED_OR_UNCERTAIN')
assert c.attempts(positive) == 1
c.check('final_positive_wire_one_attempt', process_outcome='declared_counts')
inputs = c.output / 'numerical-refusal-inputs'
module.numerical_refusal_inputs(SOURCE, inputs)
negative = c.prepare('numerical-refusal', inputs)
observation = c.call('panel-run', negative, 'finish')
assert observation['observation']['outcome'] == 'process_refusal'
assert 'counts' not in observation['observation']
logs = list((negative / 'target/process-owner/attempts').glob('*/owned/owned/collector/stderr.log'))
assert len(logs) == 1 and b'HEAD_OUTPUT_RANGE' in logs[0].read_bytes()
c.call('panel-run', negative, 'finish', expected=None, error='HEAD_PANEL_ALREADY_CONSUMED_OR_UNCERTAIN')
assert c.attempts(negative) == 1
c.check('final_refusal_wire_one_attempt', process_outcome='process_refusal',
        original_stderr_sha256=sha(logs[0].read_bytes()))
(OUT / 'final-wire/RESULTS.json').write_text(json.dumps(dict(checks=c.checks, commands=c.sequence,
    evaluation_source_permission=False, full_physical_cost_coverage=False, settlement=False)))
identity = dict(binary=str(binary), binary_sha256=sha(binary.read_bytes()), binary_bytes=binary.stat().st_size,
    source_base=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=SOURCE, text=True).strip(),
    source_sha256={path:sha((SOURCE / path).read_bytes()) for path in source_paths},
    cargo_lock_sha256=sha((SOURCE/'trillionnium/Cargo.lock').read_bytes()),
    command_results=results, original_campaign_source=old,
    variant_name_delta='NumericalRefusal -> ProcessRefusal; final actual normal/refusal wire re-executed',
    campaign_v3_all_tests_rerun_on_final_variant_name=False)
(OUT/'FINAL_SOURCE_AND_VALIDATION.json').write_text(json.dumps(identity, sort_keys=True))
print(json.dumps(dict(final_binary_sha256=identity['binary_sha256'], final_source_sha256=identity['source_sha256'],
    validation_commands=len(results), failed_commands=[r['label'] for r in results if r['returncode']],
    final_wire_checks=c.checks)), flush=True)
assert all(r['returncode']==0 for r in results), 'one or more original source gates failed'
