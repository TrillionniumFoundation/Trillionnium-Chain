import hashlib
import json
import os
import pathlib
import platform
import subprocess
import time

ROOT = pathlib.Path('/home/qian-qi/chain-strong-matched-20261209-a04f')
OUT = pathlib.Path('/home/qian-qi/chain-strong-matched-results-20261209-a04f')
TARGET = pathlib.Path('/home/qian-qi/chain-audit-target-20261209-a04f')
WORKSPACE = ROOT / 'trillionnium'
CARGO = '/home/qian-qi/.cargo/bin/cargo'
RUSTFMT = '/home/qian-qi/.cargo/bin/rustfmt'
EXAMPLE = 'strong_parallel_throughput_observer'
PREFIX = 'trillionnium/crates/trnm-data-availability/examples/'
EXPERIMENT_FILES = [PREFIX + EXAMPLE + '.rs', PREFIX + EXAMPLE + '/fixture.rs', PREFIX + EXAMPLE + '/sources.rs']
EXPECTED = json.loads((OUT / 'inputs/expected-production-manifest.json').read_text())
ENV = dict(os.environ, CARGO_TARGET_DIR=str(TARGET), CARGO_BUILD_JOBS='2', CARGO_NET_OFFLINE='true')


def snapshot(name):
    mismatches = []
    for path, meta in EXPECTED['files'].items():
        p = ROOT / path
        if p.stat().st_size != meta['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest() != meta['sha256']:
            mismatches.append(path)
    source = {path: {'sha256': hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), 'bytes': (ROOT / path).stat().st_size} for path in EXPERIMENT_FILES}
    record = {'reference_commit': EXPECTED['reference_commit'], 'production_files_checked': len(EXPECTED['files']), 'production_mismatches': mismatches, 'observer_files': source,
              'cargo_lock_sha256': hashlib.sha256((WORKSPACE / 'Cargo.lock').read_bytes()).hexdigest()}
    (OUT / (name + '.source.json')).write_text(json.dumps(record, indent=2) + '\n')
    assert not mismatches, mismatches
    return record


def run(name, args, cwd, timeout=600):
    snapshot(name + '-before')
    start = time.monotonic_ns()
    p = subprocess.run(args, cwd=cwd, env=ENV, capture_output=True, timeout=timeout)
    (OUT / (name + '.stdout')).write_bytes(p.stdout)
    (OUT / (name + '.stderr')).write_bytes(p.stderr)
    receipt = {'argv': args, 'cwd': str(cwd), 'elapsed_ns': time.monotonic_ns() - start, 'returncode': p.returncode,
               'environment': {k: ENV[k] for k in ['CARGO_TARGET_DIR', 'CARGO_BUILD_JOBS', 'CARGO_NET_OFFLINE']}}
    (OUT / (name + '.receipt.json')).write_text(json.dumps(receipt, indent=2) + '\n')
    snapshot(name + '-after')
    print(json.dumps({'step': name, **receipt}), flush=True)
    if p.returncode:
        raise RuntimeError(name + ' failed; original logs retained')
    return p.stdout


print((OUT / '11b-materialize-retained-test-support.stderr').read_text(), flush=True)
run('11d-preflight-before-support', ['bash','scripts/project-preflight.sh'], ROOT)
run('11e-materialize-retained-test-support', ['/usr/bin/git','sparse-checkout','add','/tests/'], ROOT)
run('11f-fmt-check-complete-inputs', [CARGO, '+1.95.0', 'fmt', '--all', '--check'], WORKSPACE)
run('12-strict-observer-clippy', [CARGO, '+1.95.0', 'clippy', '--locked', '--offline', '-p', 'trnm-data-availability', '--example', EXAMPLE, '--', '-D', 'warnings'], WORKSPACE)
run('13-release-observer-build', [CARGO, '+1.95.0', 'build', '--locked', '--offline', '--release', '-p', 'trnm-data-availability', '--example', EXAMPLE], WORKSPACE)
metadata = json.loads(run('14-locked-metadata', [CARGO, '+1.95.0', 'metadata', '--locked', '--offline', '--format-version', '1'], WORKSPACE))
executable = TARGET / 'release/examples' / EXAMPLE
identity = {'source': snapshot('15-built-final'), 'executable': str(executable), 'executable_sha256': hashlib.sha256(executable.read_bytes()).hexdigest(),
            'workspace_members': len(metadata['workspace_members']), 'resolved_nodes': len(metadata['resolve']['nodes']),
            'platform': platform.platform(), 'hostname': platform.node(), 'qualifies': 'LOCAL_OBSERVER_ONLY', 'experiment_executed': False}
(OUT / '15-built-identity.json').write_text(json.dumps(identity, indent=2) + '\n')
for relative in EXPERIMENT_FILES:
    target = OUT / 'formatted-observer' / pathlib.Path(relative).relative_to(PREFIX)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((ROOT / relative).read_bytes())
print(json.dumps({'result': 'BUILT_NOT_EXECUTED', **identity}), flush=True)

