"""One exact frozen combined-source native gate, explicitly approved by root."""
import gzip
import hashlib
import json
import os
import pathlib
import re
import subprocess
import tarfile
import time

ROOT = pathlib.Path('/home/qian-qi/chain-complete-strong-v3-20261209-a04f')
PARENT = pathlib.Path('/home/qian-qi/chain-complete-strong-v3-results-20261209-a04f')
OUT = PARENT / 'combined-native'
PATCH = pathlib.Path('/home/qian-qi/chain-complete-v3-root-final-extra-d31edc74-20261209-a04f.patch')
SOURCE = pathlib.Path('/home/qian-qi/chain-complete-v3-root-final-source-a8ca734d-20261209-a04f.json.gz')
ARCHIVE = pathlib.Path('/home/qian-qi/chain-complete-v3-combined-native-20261209-a04f.tar.gz')
CARGO = '/home/qian-qi/.cargo/bin/cargo'
HEAD = 'bf8121942397043195a1f82e295786f668668b0b'
ENV = dict(os.environ, CARGO_TARGET_DIR='/home/qian-qi/chain-audit-target-20261209-a04f',
           CARGO_BUILD_JOBS='2', CARGO_NET_OFFLINE='true')
OUT.mkdir(exist_ok=False)


def run(name, argv, cwd=ROOT, expected_tests=None):
    start = time.monotonic_ns()
    print(json.dumps({'event': 'STEP_START', 'step': name, 'argv': argv, 'cwd': str(cwd)}), flush=True)
    out_path, err_path = OUT / (name + '.stdout'), OUT / (name + '.stderr')
    with out_path.open('wb') as stdout, err_path.open('wb') as stderr:
        try:
            result = subprocess.run(argv, cwd=cwd, env=ENV, stdout=stdout, stderr=stderr, timeout=600)
            code, timed_out = result.returncode, False
        except subprocess.TimeoutExpired:
            code, timed_out = None, True
    output, errors = out_path.read_bytes(), err_path.read_bytes()
    summaries = [dict(zip(['status', 'passed', 'failed', 'ignored'], [m[0], *map(int, m[1:])]))
                 for m in re.findall(r'test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;', output.decode(errors='replace'))] if expected_tests is not None else []
    count_ok = expected_tests is None or (sum(x['passed'] for x in summaries) == expected_tests
        and all(x['failed'] == 0 and x['ignored'] == 0 for x in summaries))
    receipt = {'argv': argv, 'cwd': str(cwd), 'returncode': code, 'timeout': timed_out,
               'elapsed_ns': time.monotonic_ns() - start, 'test_summaries': summaries,
               'expected_tests': expected_tests, 'test_count_gate': count_ok,
               'stdout_sha256': hashlib.sha256(output).hexdigest(), 'stderr_sha256': hashlib.sha256(errors).hexdigest()}
    (OUT / (name + '.receipt.json')).write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'event': 'STEP_END', 'step': name, **receipt}), flush=True)
    assert code == 0 and count_ok, name + ' failed; original complete observations retained'
    return output


def verify_sources(name):
    errors = []
    for path, meta in EXPECTED.items():
        relative = pathlib.PurePosixPath(path)
        assert not relative.is_absolute() and '..' not in relative.parts
        file = ROOT / path
        if not file.is_file() or file.is_symlink():
            errors.append({'path': path, 'reason': 'missing or not regular'})
            continue
        raw = file.read_bytes()
        if len(raw) != meta['bytes'] or hashlib.sha256(raw).hexdigest() != meta['sha256']:
            errors.append({'path': path, 'reason': 'source identity mismatch',
                           'actual_sha256': hashlib.sha256(raw).hexdigest(), 'actual_bytes': len(raw)})
    changed = set(subprocess.check_output(['/usr/bin/git', 'diff', '--name-only', 'HEAD'], cwd=ROOT, text=True).splitlines())
    untracked = subprocess.check_output(['/usr/bin/git', 'ls-files', '--others', '--exclude-standard'], cwd=ROOT, text=True).splitlines()
    result = {'source_manifest_sha256': SOURCE_SHA, 'files_checked': len(EXPECTED),
              'mismatches': errors, 'unexpected_changes': sorted(changed - ALLOWED),
              'missing_expected_changes': sorted(ALLOWED - changed), 'unexpected_untracked': untracked}
    (OUT / (name + '.source.json')).write_text(json.dumps(result, indent=2) + '\n')
    assert not errors and changed == ALLOWED and not untracked, name + ' source check failed'
    return result


try:
    compressed = SOURCE.read_bytes()
    assert hashlib.sha256(compressed).hexdigest() == '4c6565e1f62a496e3ab96db0e2176806d501cdd3ae5e2c664107db6b333c6678'
    raw = gzip.decompress(compressed)
    SOURCE_SHA = hashlib.sha256(raw).hexdigest()
    assert SOURCE_SHA == 'a8ca734df19bbc3ffe67824e363a246d6703c30a1f5a4e1f19e3887e0f3dfb57'
    manifest = json.loads(raw)
    assert manifest['base_commit'] == HEAD and manifest['files'] == 1886
    assert manifest['previous_remote_combined_patch_sha256'] == '482c32ad05bd8083c45c5c8de260614edb8269ec217c476049368260d8539881'
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == manifest['extra_patch_sha256'] == 'd31edc74c1de62905bbd17680098410ecfd9a374faea69c33fd68e9e9de248ed'
    (OUT / 'root-final-combined-source.json').write_bytes(raw)
    (OUT / 'root-final-extra-source.patch').write_bytes(PATCH.read_bytes())
    old = json.loads((PARENT / 'combined-format/after.source.json').read_text())
    current = set(subprocess.check_output(['/usr/bin/git', 'diff', '--name-only', 'HEAD'], cwd=ROOT, text=True).splitlines())
    assert current == set(old)
    for path, meta in old.items():
        data = (ROOT / path).read_bytes()
        assert len(data) == meta['bytes'] and hashlib.sha256(data).hexdigest() == meta['sha256']
    assert subprocess.check_output(['/usr/bin/git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == HEAD
    EXPECTED = manifest['all_current_workspace_and_config_files']
    ALLOWED = set(old) | set(manifest['extra_paths'])
    run('00-preflight-before-final-inputs', ['bash', 'scripts/project-preflight.sh'])
    for path in manifest['extra_paths']:
        file = ROOT / path
        if not file.exists():
            assert path == 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'
            data = run('01-materialize-sole-plan-original', ['/usr/bin/git', 'show', HEAD + ':' + path])
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open('xb') as output:
                output.write(data)
            run('02-track-only-materialized-plan', ['/usr/bin/git', 'update-index', '--no-skip-worktree', '--', path])
    run('03-final-increment-check', ['/usr/bin/git', 'apply', '--check', str(PATCH)])
    run('04-apply-final-increment', ['/usr/bin/git', 'apply', str(PATCH)])
    verify_sources('05-exact-frozen-source-before-gates')
    run('06-preflight-before-native', ['bash', 'scripts/project-preflight.sh'])
    run('10-da-alltargets', [CARGO, '+1.95.0', 'test', '--locked', '--offline', '-p', 'trnm-data-availability',
        '--all-targets', '--', '--test-threads=1'], ROOT / 'trillionnium', expected_tests=1093)
    verify_sources('10-after-da-alltargets')
    run('11-da-doctests', [CARGO, '+1.95.0', 'test', '--locked', '--offline', '-p', 'trnm-data-availability', '--doc'],
        ROOT / 'trillionnium', expected_tests=17)
    verify_sources('11-after-da-doctests')
    run('12-da-strict-clippy', [CARGO, '+1.95.0', 'clippy', '--locked', '--offline', '-p', 'trnm-data-availability',
        '--all-targets', '--', '-D', 'warnings'], ROOT / 'trillionnium')
    verify_sources('12-after-clippy')
    run('13-workspace-format-check', [CARGO, '+1.95.0', 'fmt', '--all', '--check'], ROOT / 'trillionnium')
    graph = json.loads(run('14-locked-offline-graph', [CARGO, '+1.95.0', 'metadata', '--locked', '--offline',
        '--format-version', '1'], ROOT / 'trillionnium'))
    assert len(graph['workspace_members']) == 26 and len(graph['resolve']['nodes']) == 183
    verify_sources('14-after-graph')
    run('15-generated-inventory-check', ['/usr/bin/python3', 'scripts/refresh_distributed_source_inventory.py', '--check'])
    verify_sources('15-after-inventory')
    run('16-generated-consumer-examples-check', [CARGO, '+1.95.0', 'check', '--locked', '--offline',
        '-p', 'trnm-pon-node', '--examples'], ROOT / 'trillionnium')
    final_source = verify_sources('16-final-exact-frozen-source')
    result = {'result': 'EXACT_COMBINED_NATIVE_PASS', 'baseline_commit': HEAD,
              'source_manifest_sha256': SOURCE_SHA, 'files_checked': 1886,
              'da_all_targets_passed': 1093, 'da_doctests_passed': 17,
              'strict_da_clippy': 'PASS', 'workspace_format': 'PASS',
              'workspace_members': 26, 'resolved_nodes': 183,
              'generated_inventory_check': 'PASS', 'node_examples_check': 'PASS',
              'new_performance_experiments': False, 'qualification': False}
    (OUT / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result), flush=True)
finally:
    with tarfile.open(ARCHIVE, 'w:gz') as archive:
        for source in sorted(OUT.rglob('*')):
            if source.is_file(): archive.add(source, arcname=str(source.relative_to(OUT)), recursive=False)
    print(json.dumps({'archive': str(ARCHIVE), 'bytes': ARCHIVE.stat().st_size,
                      'sha256': hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()}), flush=True)
