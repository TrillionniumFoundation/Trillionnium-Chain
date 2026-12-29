"""Run the unchanged extended qualifier and a separate complete combined Worker suite."""
from pathlib import Path
import fcntl
import hashlib
import json
import os
import stat
import subprocess
import sys
import time
import traceback

ROOT = Path('/home/qian-qi/chain-proc-children-consumer-source-849732b02e3e-r2')
EVIDENCE = Path('/home/qian-qi/chain-proc-children-extended-input-evidence-849732b02e3e-r1')
OUT = Path('/home/qian-qi/chain-proc-children-consumer-extended-849732b02e3e-r2')
TARGET = Path('/home/qian-qi/chain-proc-children-consumer-build-849732b02e3e-r1')
FEATURES = (
    ('worker-proc-children-candidate', 'TRNM_WORKER_PROC_CHILDREN_PROFILE'),
    ('worker-proc-identity-candidate', 'TRNM_WORKER_PROC_IDENTITY_PROFILE'),
    ('worker-collector-candidate', 'TRNM_WORKER_COLLECTOR_PROFILE'),
    ('worker-pipe-drain-candidate', 'TRNM_WORKER_PIPE_DRAIN_PROFILE'),
    ('worker-pidfd-candidate', 'TRNM_WORKER_PIDFD_PROFILE'),
    ('worker-waitid-candidate', 'TRNM_WORKER_WAITID_PROFILE'),
    ('worker-group-signal-candidate', 'TRNM_WORKER_GROUP_SIGNAL_PROFILE'),
)
sys.path.insert(0, str(ROOT))
from hia.platform.worker_proc_children_consumer_v1 import qualify as q
from hia.platform.worker_proc_identity_consumer_v1 import publish as proc


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)
    path.chmod(0o644)
    assert q.publish.read_file(path, limit=32 << 20) == raw


def main():
    assert q.ROOT == proc.ROOT == ROOT
    assert OUT.resolve() == OUT and TARGET.resolve() == TARGET and not OUT.exists()
    admission = json.loads(q.publish.read_file(EVIDENCE / 'admission.json'))
    discovery = json.loads(q.publish.read_file(EVIDENCE / 'cargo-discovery-admission.json'))
    assert discovery['status'] == 'PASS_EXACT_CARGO_DISCOVERY_INPUT_HYDRATION'
    expected = dict(admission['after_overlay'])
    for name, pin in discovery['files'].items():
        assert name not in expected
        expected[name] = {key: pin[key] for key in ('bytes', 'sha256', 'mode')}
    def snapshot():
        return {name: identity(q.publish.read_file(ROOT / name)) |
                {'mode': stat.S_IMODE((ROOT / name).stat().st_mode)} for name in expected}
    assert snapshot() == expected
    assert q.publish.verify_existing() == admission['children']
    assert proc.verify_existing() == admission['proc_identity']
    OUT.mkdir(parents=True)
    write(OUT / 'orchestrator.py', Path(__file__).read_bytes())
    report = {'schema': 'trnm.worker-proc-children-extended-session.v1', 'status': 'FAIL',
              'source_root': str(ROOT), 'git_head': admission['head'], 'source_before': snapshot(),
              'source_input_count': admission['input_count'], 'publication_count': admission['publication_count'],
              'cargo_discovery_inputs': discovery,
              'admission_report': identity(q.publish.read_file(EVIDENCE / 'admission.json')),
              'prior_full_qualification_sha256': '5366647449aff04546acb3e9840e803d09da6970c55d60f8b92e34f57d0ec706',
              'standalone_scope': 'The identical 32-input source passed all nine native callable tests on pocket4; this rog continuation uses --skip-standalone.',
              'whole_worker_qualified': False, 'physical_arm64_qualified': False, 'production_activation': False}
    started = time.monotonic()
    host_lock = Path('/run/trnmponpublic-ci-owner.lock')
    lock_path = Path.home() / '.local/state' / ('trnm-worker-physical-uid-' + str(os.getuid()) + '.lock')
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        assert stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert not host_lock.exists(), 'Existing Node host lock requires a separately coordinated interval'
        report['physical_interval'] = {'uid': os.getuid(), 'worker_lock': str(lock_path),
                                       'node_host_lock_absent_before': True, 'team_reserved_host': 'rog'}
        env = q.environment(OUT, TARGET)
        official = OUT / 'official-extended'
        argv = [sys.executable, '-B', '-m', 'hia.platform.worker_proc_children_consumer_v1.qualify',
                '--output', str(official), '--target-dir', str(TARGET), '--extended', '--skip-standalone']
        print('START_ORIGINAL_EXTENDED_QUALIFIER', flush=True)
        result = subprocess.run(argv, cwd=ROOT, env=env, capture_output=True, timeout=2400)
        row = {'argv': argv, 'cwd': str(ROOT), 'returncode': result.returncode}
        for channel in ('stdout', 'stderr'):
            raw = getattr(result, channel); write(OUT / ('qualifier.' + channel + '.raw'), raw)
            row[channel] = identity(raw)
        report['original_qualifier'] = row
        assert result.returncode == 0, 'Original extended qualifier refused; retained raw output'
        original_raw = q.publish.read_file(official / 'report.json')
        original = json.loads(original_raw)
        assert original['status'] == 'PASS_ORDINARY_WORKER_PROC_CHILDREN_NATIVE'
        assert original['extended_composition_qualified'] and not original['standalone_original_native_requalified']
        assert original['extended_profiles']['cases'] == 7
        report['original_qualifier_report'] = identity(original_raw)
        assert snapshot() == expected
        combined = {'source_before': snapshot(), 'tools_before': {
            name: q.artifact_identity(Path(pin['path'])) for name, pin in original['tools_after'].items()},
            'anyhow_before': q.anyhow_inputs(env['CARGO_HOME'])}
        assert combined['tools_before'] == original['tools_after']
        assert combined['anyhow_before'] == original['anyhow_after']
        env['LD_LIBRARY_PATH'] = original['compiler_library_path']
        env.update({profile: 'selfhost' for _, profile in FEATURES})
        argv = [original['tools_after']['cargo']['path'], 'test', '--locked', '--offline', '-p',
                'trnm-worker-agent', '--all-targets', '--features', ','.join(name for name, _ in FEATURES)]
        combined.update(argv=argv, cwd=str(ROOT / 'trillionnium'),
                        environment={key: value for key, value in sorted(env.items())
                                     if key.startswith(('TRNM_', 'CARGO_', 'RUST')) or key in ('PATH', 'LD_LIBRARY_PATH')})
        report['complete_combined_all_targets'] = combined
        print('START_COMPLETE_COMBINED_ALL_TARGETS', flush=True)
        then = time.monotonic()
        result = subprocess.run(argv, cwd=ROOT / 'trillionnium', env=env, capture_output=True, timeout=900)
        combined.update(returncode=result.returncode, elapsed_seconds=time.monotonic() - then)
        for channel in ('stdout', 'stderr'):
            raw = getattr(result, channel); path = OUT / ('complete-combined-all-targets.' + channel + '.raw')
            write(path, raw); combined[channel] = {'path': path.name, **identity(raw)}
        assert result.returncode == 0, 'Complete combined all-targets run refused; retained raw output'
        totals, names, passed = q.rust_observations(result.stdout)
        combined.update(tests=totals, test_names=names, passed_test_names=passed)
        assert totals['passed'] >= 448 and totals['failed'] == totals['ignored'] == totals['filtered'] == 0
        assert set((*q.ADAPTER_TESTS, q.CONVERSION_TEST)) <= set(passed)
        combined['source_after'] = snapshot()
        combined['tools_after'] = {name: q.artifact_identity(Path(pin['path']))
                                   for name, pin in combined['tools_before'].items()}
        combined['anyhow_after'] = q.anyhow_inputs(env['CARGO_HOME'])
        assert combined['source_after'] == combined['source_before'] == expected
        assert combined['tools_after'] == combined['tools_before']
        assert combined['anyhow_after'] == combined['anyhow_before']
        assert q.publish.verify_existing() == admission['children']
        assert proc.verify_existing() == admission['proc_identity']
        assert not host_lock.exists()
        report['physical_interval']['node_host_lock_absent_after'] = True
        report['source_after'] = snapshot()
        report['status'] = 'PASS_EXTENDED_AND_COMPLETE_COMBINED_WORKER_PROC_CHILDREN'
        print(json.dumps({'status': report['status'], 'official_commands': len(original['commands']),
                          'combined_all_targets_tests': totals}), flush=True)
    except BaseException:
        report['error'] = traceback.format_exc()
        report['source_after_failure'] = snapshot()
        raise
    finally:
        report['elapsed_seconds'] = time.monotonic() - started
        write(OUT / 'session-report.json', q.publish.encoded(report))
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


if __name__ == '__main__':
    main()
