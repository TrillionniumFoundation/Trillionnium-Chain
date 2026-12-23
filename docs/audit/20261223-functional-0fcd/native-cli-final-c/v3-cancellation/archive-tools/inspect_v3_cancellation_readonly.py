#!/usr/bin/env python3
"""Read only the named cancelled job, its unit/cgroup and exact-path process matches."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import stat
import subprocess
import time

JOB = '1a2a34f2276-d253-139e2'
UNIT = 'hepta-runtime-job-' + JOB
JOBDIR = Path('/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs') / JOB
EVIDENCE = Path('/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223')
TARGET = Path('/home/qian-qi/chain-audit-0fcd639f67e3-cli-native-384220a-v3-target')
OUT = EVIDENCE / 'final-cli-native-384220a-v3'
CONTROL = EVIDENCE / 'final-cli-native-controller-384220a-v3'
DEST = EVIDENCE / 'final-cli-native-384220a-v3-cancellation-inspection-v1'
ORIGINAL_PID = 3997155
MARKERS = (str(TARGET), str(OUT), str(CONTROL), JOB)


def ident(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)


def save_json(path, value):
    save(path, (json.dumps(value, indent=2, sort_keys=True) + '\n').encode())


def read_small(path, limit=65536):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
        raise ValueError('Not a bounded regular file: ' + str(path))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    stable = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if stable(before) != stable(after) or stable(after) != stable(path.lstat()) or len(raw) != before.st_size:
        raise ValueError('File changed during read: ' + str(path))
    return raw, {'path': str(path), **ident(raw), 'mode': stat.S_IMODE(before.st_mode),
                 'dev': before.st_dev, 'ino': before.st_ino, 'nlink': before.st_nlink,
                 'mtime_ns': before.st_mtime_ns, 'ctime_ns': before.st_ctime_ns}


def command(label, argv):
    env = dict(os.environ)
    env.update(LC_ALL='C', LANG='C', SYSTEMD_PAGER='', SYSTEMD_COLORS='0')
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=30, env=env, check=False)
    save(DEST / (label + '.stdout'), result.stdout)
    save(DEST / (label + '.stderr'), result.stderr)
    row = {'argv': argv, 'returncode': result.returncode,
           'stdout': ident(result.stdout), 'stderr': ident(result.stderr)}
    save_json(DEST / (label + '.command.json'), row)
    return result, row


def related_fields(value, prefix=''):
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            path = prefix + '.' + key if prefix else key
            if any(word in key.lower() for word in ('cancel', 'actor', 'reason', 'requester', 'cause')):
                found.append({'field': path, 'value': item})
            found.extend(related_fields(item, path))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            found.extend(related_fields(item, prefix + '[' + str(i) + ']'))
    return found


assert EVIDENCE.is_dir() and EVIDENCE.resolve() == EVIDENCE
assert not DEST.exists() and not DEST.is_symlink()
DEST.mkdir(mode=0o700)
started = time.time()
report = {'schema': 'named-native-job-cancellation-readonly-observation-v1',
          'job_id': JOB, 'original_pid': ORIGINAL_PID, 'unit': UNIT,
          'job_directory': str(JOBDIR), 'started_unix_ms': int(started * 1000),
          'project_code_executed': False, 'tests_executed': 0,
          'cancel_or_signal_command_sent': False, 'old_job_files_modified': False,
          'repository_or_target_modified': False}
entries, retained, fields = [], {}, []
for path in sorted(JOBDIR.iterdir()):
    info = path.lstat()
    row = {'name': path.name, 'mode': stat.S_IMODE(info.st_mode),
           'bytes': info.st_size, 'type': 'regular' if stat.S_ISREG(info.st_mode)
           else 'directory' if stat.S_ISDIR(info.st_mode) else 'other'}
    entries.append(row)
    if stat.S_ISREG(info.st_mode) and path.suffix == '.json':
        raw, pin = read_small(path)
        save(DEST / 'original-job-metadata' / path.name, raw)
        retained[path.name] = pin
        try:
            fields.extend({'file': path.name, **field} for field in related_fields(json.loads(raw)))
        except (UnicodeDecodeError, json.JSONDecodeError):
            row['json_parse_failed'] = True
report['job_directory_entries'] = entries
report['original_metadata_files'] = retained
report['actual_cancel_related_fields'] = fields
properties = ('LoadState', 'ActiveState', 'SubState', 'Result', 'MainPID', 'ExecMainPID',
              'ExecMainCode', 'ExecMainStatus', 'ControlGroup', 'InvocationID',
              'RuntimeMaxUSec', 'TimeoutStopUSec', 'KillMode', 'CPUQuotaPerSecUSec', 'MemoryMax')
argv = ['/usr/bin/systemctl', '--user', '--no-pager', 'show', UNIT]
for name in properties:
    argv += ['-p', name]
result, row = command('systemd-unit', argv)
unit = dict(line.split('=', 1) for line in result.stdout.decode(errors='replace').splitlines() if '=' in line)
report['systemd'] = {'command': row, 'observed_properties': unit,
                     'original_runtime_limit_established': unit.get('LoadState') == 'loaded'}
result, row = command('systemd-journal', ['/usr/bin/journalctl', '--user', '--no-pager',
                    '--output=short-iso-precise', '--unit=' + UNIT,
                    '--since=2026-12-23 14:29:00 UTC', '--until=2026-12-23 14:53:00 UTC', '-n', '200'])
report['journal'] = row
cgroups = {}
cg = unit.get('ControlGroup')
if cg:
    assert cg.startswith('/') and '..' not in Path(cg).parts
    base = Path('/sys/fs/cgroup') / cg.lstrip('/')
    if base.exists():
        visited = 0
        for root, dirs, _ in os.walk(base, followlinks=False):
            visited += 1
            if visited > 128:
                cgroups['observation_limit_reached'] = True
                break
            for name in ('cgroup.procs', 'cgroup.events', 'pids.current', 'memory.events', 'cpu.stat'):
                p = Path(root) / name
                try:
                    cgroups[str(p)] = {'text': p.read_text()[:16384]}
                except OSError as error:
                    cgroups[str(p)] = {'error_type': type(error).__name__, 'errno': error.errno}
    else:
        cgroups[str(base)] = {'state': 'absent_at_observation'}
else:
    cgroups['scope'] = 'No current ControlGroup path returned; no guessed cgroup path scanned'
report['cgroup_observation'] = cgroups
uid, matches, errors, scanned = os.getuid(), [], 0, 0
for proc in Path('/proc').iterdir():
    if not proc.name.isdigit() or int(proc.name) == os.getpid():
        continue
    try:
        if proc.stat().st_uid != uid:
            continue
        scanned += 1
        raw = (proc / 'cmdline').read_bytes()
        argv = raw.split(b'\0')
        marker_matches = sorted({marker for marker in MARKERS if marker.encode() in raw})
        comm = (proc / 'comm').read_text().strip()
        matched_env_keys = []
        if comm in ('cargo', 'rustc', 'cc', 'gcc', 'clang', 'ld', 'ld.lld', 'python3', 'python'):
            environ = (proc / 'environ').read_bytes()
            for entry in environ.split(b'\0'):
                key, sep, value = entry.partition(b'=')
                if sep and key in (b'CARGO_TARGET_DIR', b'TMPDIR') and any(
                        value.startswith(marker.encode()) for marker in MARKERS[:3]):
                    matched_env_keys.append(key.decode())
        if not marker_matches and not matched_env_keys and int(proc.name) != ORIGINAL_PID:
            continue
        stat_text = (proc / 'stat').read_text()
        tail = stat_text[stat_text.rfind(')') + 2:].split()
        matches.append({'pid': int(proc.name), 'comm': comm, 'ppid': int(tail[1]),
                        'process_group': int(tail[2]), 'session': int(tail[3]),
                        'start_ticks': int(tail[19]), 'cmdline_identity': ident(raw),
                        'matching_exact_markers': marker_matches,
                        'matching_environment_keys': sorted(set(matched_env_keys)),
                        'cgroup': (proc / 'cgroup').read_text(),
                        'original_pid_number_matches': int(proc.name) == ORIGINAL_PID})
    except (OSError, ValueError, IndexError):
        errors += 1
report['process_observation'] = {'inspector_pid_excluded': os.getpid(), 'uid': uid,
    'user_processes_examined': scanned, 'races_or_unreadable': errors, 'matches': matches,
    'no_arbitrary_process_arguments_or_environment_values_exported': True,
    'scope_limit': 'Only exact original target/output/controller/job markers, selected environment keys and original PID number; no universal orphan-absence claim'}
usage = shutil.disk_usage(TARGET.parent)
report['disk_space'] = {'path': str(TARGET.parent), 'total': usage.total, 'used': usage.used, 'free': usage.free}
target_files = target_bytes = target_blocks = 0
target_errors, stopped = [], False
scan_started = time.monotonic()
if TARGET.exists():
    for directory, dirs, names in os.walk(TARGET, followlinks=False):
        for name in names:
            try:
                info = (Path(directory) / name).lstat()
                if stat.S_ISREG(info.st_mode):
                    target_files += 1
                    target_bytes += info.st_size
                    target_blocks += info.st_blocks * 512
            except OSError as error:
                target_errors.append(type(error).__name__)
        if target_files > 200000 or time.monotonic() - scan_started > 30:
            stopped = True
            break
report['original_target_observation'] = {'path': str(TARGET), 'exists': TARGET.exists(),
    'regular_files': target_files, 'apparent_bytes': target_bytes, 'allocated_bytes': target_blocks,
    'scope_complete': not stopped and not target_errors, 'errors': target_errors,
    'hard_links_counted_per_path': True, 'modified_or_removed': False}
for name, expected in retained.items():
    _, actual = read_small(JOBDIR / name)
    assert actual == expected, 'Original job metadata changed: ' + name
report['original_job_metadata_unchanged'] = True
report['finished_unix_ms'] = int(time.time() * 1000)
report['cancel_actor_or_reason_inference_performed'] = False
save_json(DEST / 'observation.json', report)
raw = (DEST / 'observation.json').read_bytes()
print(json.dumps({'observation': str(DEST / 'observation.json'), **ident(raw),
    'retained_metadata': list(retained), 'actual_cancel_related_fields': fields,
    'systemd': unit, 'process_matches': matches, 'disk_free_bytes': usage.free,
    'original_metadata_unchanged': True, 'tests_executed': 0}, sort_keys=True), flush=True)
