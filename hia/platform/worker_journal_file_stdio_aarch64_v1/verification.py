"""Compare complete original/native callable operations on Linux AArch64."""
from pathlib import Path
import errno,json,math,struct
from hia.platform.worker_journal_file_stdio_aarch64_v1 import contract
from hia.platform.worker_journal_file.original import digest,require
from hia.platform.worker_journal_file_stdio_aarch64_v1.observe import (
    OPEN_CASES,NAMED_CASES,NAMED_AT_CASES,LOCK_CASES,FAULT_CASES,SCENARIOS,SENTINEL,
)


def command(directory, stem, expected_argv=None, expected_code=0):
    directory = Path(directory)
    row = json.loads((directory / (stem + '.command.json')).read_text())
    require(isinstance(row['argv'], list) and row['argv'] and row['exit_code'] == expected_code
            and row['timed_out'] is False and type(row['timeout_seconds']) in (int, float)
            and 0 < row['timeout_seconds'] <= 60 and type(row['seconds']) in (int, float)
            and math.isfinite(row['seconds']) and row['seconds'] >= 0,
            'Actual bounded command did not complete as declared: ' + stem)
    if expected_argv is not None:
        require(row['argv'] == list(map(str, expected_argv)), 'Exact command differs: ' + stem)
    streams = {}
    for name in ('stdin', 'stdout', 'stderr'):
        raw = (directory / (stem + '.' + name + '.raw')).read_bytes()
        require(digest(raw) == row[name + '_sha256'], 'Raw command stream differs: ' + stem + ':' + name)
        streams[name] = raw
    return row, streams



def project(step):
    result = {k: value for k, value in step.items()
              if k not in ('seconds', 'snapshot_hex', 'actual_metadata', 'owner', 'native_mapping_before',
                           'native_mapping_after', 'rows')}
    if 'snapshot_hex' in step:
        words = list(struct.unpack('<16Q', bytes.fromhex(step['snapshot_hex'])))
        # Native arena extent, FD number, inode, path length and internal retry
        # count are owner-specific observations; the complete original body is
        # never instrumented to fake an equivalent retry counter.
        result['snapshot_semantics'] = [words[i] for i in (0, 4, 5, 6, 9, 10, 11, 12, 14, 15)]
    if 'rows' in step:
        result['rows'] = [{key: project(value) for key, value in row.items()} for row in step['rows']]
    return result



def expected_open(scenario):
    errors = {
        'open-readonly-create': (3, 7), 'open-nul': (3, 6), 'open-nul-readonly-create': (3, 6),
        'open-empty': (1, errno.ENOENT), 'open-missing': (1, errno.ENOENT),
        'open-symlink': (1, errno.ELOOP), 'open-hardlink': (3, 2), 'open-directory': (3, 1),
        'open-directory-write': (1, errno.EISDIR), 'open-fifo': (3, 1), 'open-fifo-write': (3, 1),
        'open-mode660': (3, 2), 'open-mode602': (3, 2), 'open-mode000': (1, errno.EACCES),
        'open-foreign-owner': (3, 2), 'open-trailing-slash': (1, errno.ENOTDIR),
        'open-overlong-component': (1, errno.ENAMETOOLONG), 'fault-open-eacces': (1, errno.EACCES),
        'fault-open-eio': (1, errno.EIO), 'fault-warm-statx-eintr': (1, errno.EINTR),
        'fault-warm-statx-eio': (1, errno.EIO),
    }
    kind, detail = errors.get(scenario, (0, 0))
    return kind << 32 | detail



def case(directory, scenario, executed, python, artifacts):
    directory, executed = Path(directory), Path(executed)
    pair = {}
    for backend in ('original', 'native'):
        expected = [python, '-B', '-m', 'hia.platform.worker_journal_file_stdio_aarch64_v1.observe', '--backend', backend,
                    '--artifact', artifacts[backend], '--scenario', scenario, '--output', executed / backend]
        _, streams = command(directory, backend, expected)
        report = json.loads((directory / backend / 'report.json').read_text())
        require(not streams['stdin'] and not streams['stderr']
                and json.loads(streams['stdout']) == {'status': 'PASS', 'scenario': scenario, 'steps': len(report['steps'])},
                'Actual observer output differs: ' + scenario)
        require(report['status'] == 'PASS' and report['scenario'] == scenario and report['backend'] == backend
                and type(report['uid']) is int and report['uid'] > 0
                and report['runtime_host_business_proxy'] is False, 'Actual observation owner differs')
        openings = [r for r in report['steps'] if r['call'] == 'open' and not r.get('warmup')]
        require(len(openings) == 1 and openings[0]['status'] == expected_open(scenario),
                'Actual original open outcome differs from named case: ' + scenario)
        for step in report['steps']:
            require(step.get('output_untouched_on_failure', True) is True, 'Refusal overwrote caller output')
            if step['call'] == 'open' and step['status'] == 0:
                words = struct.unpack('<16Q', bytes.fromhex(step['snapshot_hex']))
                require(words[0] == contract.MAGIC and list(words[7:13]) == step['actual_metadata']
                        and step['descriptor_flags'] & 1 and step['status_flags'] & 0o4000,
                        'Opened descriptor/snapshot/flags evidence differs')
            if step['call'] == 'release':
                require(step['status'] == 0 and step['fd_closed'] == (scenario != 'fault-close-eio'),
                        'Owned descriptor release differs')
                if backend == 'native':
                    require(step['native_mapping_before'] == 0 and step['native_mapping_after'] == [-1, errno.ENOMEM],
                            'Actual native owner lifetime omitted')
        if backend == 'native':
            mapping = report['mapping']
            require(mapping['bytes'] == contract.IMAGE_BYTES and mapping['seals'] == 15 and len(mapping['maps']) == 2
                    and mapping['maps'][0].split()[1] == 'r-xp' and mapping['maps'][1].split()[1] == 'rw-p',
                    'Actual native mapping custody omitted')
        else:
            require(report['mapping'] is None, 'Original observer invented a native mapping')
        if scenario == 'lock-deadline':
            lock = next(r for r in report['steps'] if r['call'] == 'lock_for_io')
            require(lock['status'] == (3 << 32 | 5) and lock['seconds'] >= .5, 'Original fixed lock deadline weakened')
        if scenario == 'lock-delayed-release':
            lock = next(r for r in report['steps'] if r['call'] == 'lock_for_io')
            require(lock['status'] == 0 and lock['seconds'] >= .02, 'Actual delayed lock release omitted')
        checks = [r for r in report['steps'] if r['call'] in ('check_named', 'check_named_at')]
        if scenario in (*NAMED_CASES, *NAMED_AT_CASES) or scenario.startswith('fault-named'):
            errors = {'named-replaced-inode': 3 << 32 | 4, 'named-unlinked': 1 << 32 | errno.ENOENT,
                      'named-symlink': 3 << 32 | 3, 'named-directory': 3 << 32 | 3,
                      'named-at-wrong-inode': 3 << 32 | 4, 'named-at-missing': 1 << 32 | errno.ENOENT,
                      'named-at-nul': 3 << 32 | 6, 'named-at-empty': 1 << 32 | errno.ENOENT,
                      'fault-named-statx-eio': 1 << 32 | errno.EIO,
                      'fault-named-directory-opened-eio': 1 << 32 | errno.EIO,
                      'fault-named-missing-opened-eio': 1 << 32 | errno.ENOENT}
            require(len(checks) == 1 and checks[0]['status'] == errors.get(scenario, 0),
                    'Original named metadata/refusal ordering differs')
        attempts = [r for r in report['steps'] if r['call'] == 'try_lock']
        if scenario in LOCK_CASES or scenario.startswith('fault-flock'):
            failed = {'fault-flock-eintr': errno.EINTR, 'fault-flock-ebadf': errno.EBADF,
                      'fault-flock-eio': errno.EIO}
            for index, attempt in enumerate(attempts):
                code = (2 << 32 | failed[scenario]) if scenario in failed else 0
                acquired = SENTINEL if code else int(scenario not in (
                    'lock-exclusive-conflict', 'lock-shared-conflict', 'fault-flock-again')
                    and not (scenario == 'lock-conversion-conflict' and index == 1))
                require((attempt['status'], attempt['acquired']) == (code, acquired),
                        'Actual original flock result differs')
        if scenario == 'independent-owners':
            rows = next(r['rows'] for r in report['steps'] if r['call'] == 'independent_owners')
            require(len(rows) == 8 and len({r['open']['owner'] for r in rows}) == 8
                    and all(r['open']['status'] == r['release']['status'] == 0 for r in rows),
                    'Independent native/Rust owners omitted')
        pair[backend] = report
    require([project(row) for row in pair['original']['steps']] == [project(row) for row in pair['native']['steps']],
            'Complete original/native operation/effect comparison differs: ' + scenario)
    require(pair['original']['artifact_sha256'] == artifacts['original_sha256']
            and pair['native']['artifact_sha256'] == contract.IMAGE_SHA256, 'Actual compared artifact identity differs')
    return {'name': scenario, 'same_original_result': True, **pair}
