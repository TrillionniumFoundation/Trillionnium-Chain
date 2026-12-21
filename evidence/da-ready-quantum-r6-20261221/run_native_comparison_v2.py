import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from itertools import islice

TOP = Path('/home/qq/chain-storage-r6-service-quantum-4dcd2e25')
ROOT = TOP / 'repo'
EV = TOP / 'evidence/ext4-ready-quantum-abba-v2'
BUILD = TOP / 'evidence/native-gates-v1'
PREREG = json.loads((EV / 'preregistration.json').read_text())
RECEIPT = json.loads((BUILD / 'receipt.json').read_text())
MANIFEST = json.loads((BUILD / 'source-before-gates.json').read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def guard():
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PREREG['base_commit']
    assert not subprocess.check_output(['git', 'diff', '--cached', '--name-only'], cwd=ROOT)
    changed = set(subprocess.check_output(['git', 'diff', '--name-only'], cwd=ROOT, text=True).splitlines())
    added = set(subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard'], cwd=ROOT, text=True).splitlines())
    assert changed == set(PREREG['changed_tracked_paths'])
    assert added == set(PREREG['added_paths'])
    for row in MANIFEST['records']:
        p = ROOT / row['path']
        data = os.readlink(p).encode() if p.is_symlink() else p.read_bytes()
        assert len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256'], row['path']
    assert digest(ROOT / 'trillionnium/Cargo.lock') == RECEIPT['lock_sha256']
    for name in ['default_binary', 'feature_binary']:
        binary = RECEIPT[name]
        assert digest(Path(binary['path'])) == binary['sha256']
    return {'base_commit': PREREG['base_commit'], 'source_manifest_sha256': digest(BUILD / 'source-before-gates.json'),
            'materialized_entries_checked': len(MANIFEST['records']),
            'omitted_sparse_entries_not_verified': MANIFEST['sparse_absent_entries'],
            'default_binary': RECEIPT['default_binary'], 'feature_binary': RECEIPT['feature_binary'],
            'lock_sha256': RECEIPT['lock_sha256']}


def environment():
    return {'unix_ns': time.time_ns(), 'cpu_count': os.cpu_count(), 'loadavg': os.getloadavg(),
            'machine': platform.machine(), 'kernel': platform.release(),
            'proc_stat': Path('/proc/stat').read_text(),
            'proc_cpuinfo_sha256': digest(Path('/proc/cpuinfo'))}


def wait_for_registration(child, output, entry, native_start_mono):
    trigger = {'condition': 'first complete existing preregistered_limits stdout line',
               'wait_started_unix_ns': time.time_ns(), 'observed': False,
               'prefix_limit_bytes': 65536, 'maximum_prefix_reads': 8,
               'maximum_total_prefix_bytes': 524288,
               'prefix_reads': 0, 'prefix_bytes_read': 0, 'polls': 0,
               'poll_interval_seconds': 0.1, 'errors': [],
               'reads_existing_stdout_metadata': True, 'delays_native_child': False,
               'native_outer_timeout_unchanged': True,
               'observed_timestamp_is_not_native_emit_timestamp': True}
    wait_status = usage = None
    timed_out = False
    previous_size = -1
    while wait_status is None and not trigger['observed']:
        pid, status, sample = os.wait4(child.pid, os.WNOHANG)
        if pid:
            wait_status, usage = status, sample
            break
        if time.monotonic_ns() - native_start_mono >= entry['outer_timeout_seconds'] * 1_000_000_000:
            timed_out = True
            child.kill()
            _, wait_status, usage = os.wait4(child.pid, 0)
            break
        trigger['polls'] += 1
        try:
            size = output.stat().st_size
            if size and size != previous_size:
                remaining = trigger['maximum_total_prefix_bytes'] - trigger['prefix_bytes_read']
                if trigger['prefix_reads'] == trigger['maximum_prefix_reads'] or remaining <= 0:
                    trigger['errors'].append('bounded stdout-prefix read allowance exhausted')
                    break
                previous_size = size
                with output.open('rb', buffering=0) as stream:
                    prefix = stream.read(min(trigger['prefix_limit_bytes'], remaining))
                trigger['prefix_reads'] += 1
                trigger['prefix_bytes_read'] += len(prefix)
                if b'\n' in prefix:
                    line = prefix.split(b'\n', 1)[0]
                    record = json.loads(line)
                    if not isinstance(record, dict) or record.get('event') != 'preregistered_limits' or record.get('payload_bytes') != 8388608:
                        trigger['errors'].append('first complete line is not the original first payload registration')
                        break
                    trigger.update({'observed': True, 'observed_unix_ns': time.time_ns(),
                                    'first_line_bytes': len(line),
                                    'first_line_sha256': hashlib.sha256(line).hexdigest(),
                                    'schema': record.get('schema'),
                                    'payload_bytes': record['payload_bytes'],
                                    'fixture_preparation_ns': record.get('fixture_preparation_ns')})
                elif len(prefix) == trigger['prefix_limit_bytes']:
                    trigger['errors'].append('first registration exceeds bounded stdout prefix')
                    break
        except (OSError, ValueError, TypeError) as problem:
            trigger['errors'].append(str(problem))
            break
        if not trigger['observed']:
            time.sleep(0.1)
    trigger['wait_ended_unix_ns'] = time.time_ns()
    return trigger, wait_status, usage, timed_out


def run_native(entry):
    outdir = EV / entry['id']
    outdir.mkdir(exist_ok=False)
    before = guard()
    save(outdir / 'identity-before.json', before)
    temp = Path(entry['TMPDIR'])
    assert temp.is_dir() and not list(temp.iterdir())
    assert temp.stat().st_dev == PREREG['filesystem']['st_dev']
    native_env = dict(os.environ)
    native_env['TMPDIR'] = str(temp)
    save(outdir / 'environment-before.json', environment())
    save(outdir / 'execution-input.json', entry)
    output, error = outdir / 'native.stdout', outdir / 'native.stderr'
    start_wall, start_mono = time.time_ns(), time.monotonic_ns()
    timed_out = False
    wait_status = usage = None
    print(json.dumps({'event': 'native_start', 'id': entry['id'], 'arm': entry['arm'],
                      'argv': entry['argv'], 'planned_observations': entry['planned_observations'],
                      'preregistration_sha256': digest(EV / 'preregistration.json')}), flush=True)
    with output.open('wb') as out, error.open('wb') as err:
        child = subprocess.Popen(entry['argv'], cwd=ROOT, env=native_env, stdout=out, stderr=err)
        trigger, wait_status, usage, timed_out = wait_for_registration(child, output, entry, start_mono)
        probe = {'native_pid': child.pid, 'start_unix_ns': time.time_ns(), 'metadata_only': True,
                 'read_file_contents': False, 'captures': [], 'errors': [], 'polls': 0,
                 'file_content_scope': 'SQLite fd probe; trigger separately reads existing bounded stdout metadata',
                 'trigger': trigger, 'source_observed': False, 'destination_observed': False,
                 'interval_seconds': 0.1, 'maximum_probe_seconds': 3.0,
                 'sampling_deadline_begins_after_registration_trigger': True}
        seen = set()
        probe_stop = time.monotonic() + 3.0
        while wait_status is None and trigger['observed'] and time.monotonic() < probe_stop and probe['polls'] < 31:
            pid, status, sample = os.wait4(child.pid, os.WNOHANG)
            if pid:
                wait_status, usage = status, sample
                break
            if time.monotonic_ns() - start_mono >= entry['outer_timeout_seconds'] * 1_000_000_000:
                timed_out = True
                child.kill()
                _, wait_status, usage = os.wait4(child.pid, 0)
                break
            probe['polls'] += 1
            try:
                descriptors = list(islice(Path('/proc/' + str(child.pid) + '/fd').iterdir(), 128))
            except OSError as problem:
                probe['errors'].append(str(problem))
                descriptors = []
            for descriptor in descriptors:
                try:
                    target = os.readlink(descriptor)
                    if not target.startswith(str(temp) + '/') or '.sqlite' not in target or target in seen:
                        continue
                    st = descriptor.stat()
                    seen.add(target)
                    probe['captures'].append({'fd': descriptor.name, 'observed_unix_ns': time.time_ns(),
                        'actual_open_path': target, 'st_dev': st.st_dev,
                        'device_major': os.major(st.st_dev), 'device_minor': os.minor(st.st_dev),
                        'device_matches_preregistered_ext4': st.st_dev == PREREG['filesystem']['st_dev']})
                    if Path(target.removesuffix(' (deleted)')).name == 'destination.sqlite':
                        probe['destination_observed'] = True
                    if Path(target.removesuffix(' (deleted)')).name == 'source.sqlite':
                        probe['source_observed'] = True
                except (FileNotFoundError, ProcessLookupError):
                    pass
                except OSError as problem:
                    probe['errors'].append(str(problem))
            if probe['destination_observed'] and probe['source_observed']:
                break
            time.sleep(0.1)
        probe['end_unix_ns'] = time.time_ns()
        names = {Path(c['actual_open_path'].removesuffix(' (deleted)')).name for c in probe['captures']}
        probe['complete'] = (trigger['observed'] and not trigger['errors'] and
                             probe['destination_observed'] and 'source.sqlite' in names and
                             not probe['errors'] and all(c['device_matches_preregistered_ext4'] for c in probe['captures']))
        save(outdir / 'actual-tempfile-paths.json', probe)
        while wait_status is None:
            pid, status, sample = os.wait4(child.pid, os.WNOHANG)
            if pid:
                wait_status, usage = status, sample
                break
            if time.monotonic_ns() - start_mono >= entry['outer_timeout_seconds'] * 1_000_000_000:
                timed_out = True
                child.kill()
                _, wait_status, usage = os.wait4(child.pid, 0)
                break
            time.sleep(0.05)
        child.returncode = os.waitstatus_to_exitcode(wait_status)
    end_wall, end_mono = time.time_ns(), time.monotonic_ns()
    resource_fields = ['ru_utime', 'ru_stime', 'ru_maxrss', 'ru_ixrss', 'ru_idrss', 'ru_isrss',
                       'ru_minflt', 'ru_majflt', 'ru_nswap', 'ru_inblock', 'ru_oublock',
                       'ru_msgsnd', 'ru_msgrcv', 'ru_nsignals', 'ru_nvcsw', 'ru_nivcsw']
    resources = {'native_pid': child.pid, 'owned_wait4_status': wait_status,
                 'rusage_raw': {name: getattr(usage, name) for name in resource_fields},
                 'scope': 'one exclusively waited native child including its threads; raw Linux wait4 resource fields',
                 'io_fields_are_not_per_transfer_bytes_or_durable_completion': True,
                 'no_addition_to_original_owner_accounting': True,
                 'per_row_process_io_unavailable': True}
    save(outdir / 'native-wait4-resources.json', resources)
    save(outdir / 'environment-after.json', environment())
    save(outdir / 'tmpdir-after.json', {'path': str(temp), 'st_dev': temp.stat().st_dev,
                                       'entries': [p.name for p in temp.iterdir()]})
    after = guard()
    save(outdir / 'identity-after.json', after)
    assert before == after
    rows, parse_errors = [], []
    for number, line in enumerate(output.read_text(errors='replace').splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except Exception as problem:
            parse_errors.append({'line': number, 'error': str(problem)})
    observations = [row['observation'] for row in rows if row.get('event') == 'observation']
    owner_rows = [row for row in rows if row.get('event') == 'source_final']
    passed = (child.returncode == 0 and not timed_out and not parse_errors and probe['complete'] and
              len(rows) == entry['planned_rows'] and len(observations) == entry['planned_observations'] and
              all(row['status'] == 'PASS_LOCAL_OBSERVATION' for row in observations) and
              all(row.get('error') is None and row.get('state') is not None for row in owner_rows))
    result = {'id': entry['id'], 'arm': entry['arm'], 'status': 'PASS_NATIVE_COHORT' if passed else 'FAILED_NATIVE_COHORT_PRESERVED',
              'native_exit_code': child.returncode, 'timed_out': timed_out,
              'native_start_unix_ns': start_wall, 'native_end_unix_ns': end_wall,
              'native_monotonic_wall_ns': end_mono - start_mono,
              'rows': len(rows), 'observations': len(observations),
              'pass_observations': sum(o['status'] == 'PASS_LOCAL_OBSERVATION' for o in observations),
              'source_final_records': len(owner_rows), 'parse_errors': parse_errors,
              'actual_ext4_path_evidence_complete': probe['complete'],
              'raw_stdout_sha256': digest(output), 'raw_stderr_sha256': digest(error),
              'rusage_raw': resources['rusage_raw'], 'independent_full_recomputation_pending': True,
              'whole_chain_qualification': False, 'power_loss_durability_qualification': False}
    save(outdir / 'summary.json', result)
    print(json.dumps(result), flush=True)
    return result


try:
    stage = sys.argv[1]
    assert stage in ['compat', 'abba']
    pre = subprocess.run(['bash', 'scripts/project-preflight.sh'], cwd=ROOT, capture_output=True, timeout=120)
    (EV / (stage + '-preflight.stdout')).write_bytes(pre.stdout)
    (EV / (stage + '-preflight.stderr')).write_bytes(pre.stderr)
    assert pre.returncode == 0
    if stage == 'compat':
        result = run_native(PREREG['legacy_phase_compatibility'])
        if result['status'] != 'PASS_NATIVE_COHORT':
            raise RuntimeError('legacy phase compatibility cohort failed; ABBA is not started')
    else:
        compat = json.loads((EV / 'phase-compat/summary.json').read_text())
        assert compat['status'] == 'PASS_NATIVE_COHORT'
        results = [run_native(entry) for entry in PREREG['invocations']]
        passed = all(row['status'] == 'PASS_NATIVE_COHORT' for row in results)
        save(EV / 'all-native-summary.json', {'status': 'PASS_ALL_FOUR_NATIVE_MATRICES' if passed else 'FAILED_MATRICES_PRESERVED',
              'planned_order': PREREG['order'], 'results': results,
              'independent_recomputation_pending': True, 'performance_claim': None,
              'native_observations': sum(row['observations'] for row in results),
              'all_outcomes_retained': True, 'automatic_retry': False})
        if not passed:
            raise RuntimeError('one or more preregistered matrices failed; all four outcomes retained')
except Exception as problem:
    save(EV / ('driver-failure-' + (sys.argv[1] if len(sys.argv) > 1 else 'missing') + '.json'),
         {'error': str(problem), 'automatic_retry': False, 'failed_outcomes_preserved': True})
    raise
