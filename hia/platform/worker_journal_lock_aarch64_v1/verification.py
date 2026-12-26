"""Original callable journal-lock observation checks for the AArch64 image."""
from pathlib import Path
import errno,json,math,os,stat,struct
from hia.platform.worker_journal_lock_aarch64_v1 import contract
from hia.platform.worker_journal_lock.original import digest,identity,require
from hia.platform.worker_journal_lock_aarch64_v1.observe import SCENARIOS,SENTINEL,MAX64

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

def expected_status(scenario):
    kind, name = scenario.split('-', 1)
    if name in ('nul-leaf', 'nul-parent'):
        return 3 << 32 | 6
    if name == 'nul-before-dotdot':
        return 3 << 32 | (6 if kind == 'try' else 11)
    if name in ('empty', 'dot', 'dotdot'):
        return (3 << 32 | 11) if kind == 'snapshot' else (1 << 32 | (
            errno.ENOENT if name == 'empty' else errno.EISDIR))
    if kind == 'try' and name in ('trailing-slash', 'trailing-dot'):
        return 1 << 32 | (errno.EISDIR if name == 'trailing-slash' else errno.ENOENT)
    errors = {'parent-file': errno.EEXIST, 'parent-file-intermediate': errno.ENOTDIR,
              'parent-symlink-file': errno.EEXIST, 'parent-dangling': errno.EEXIST,
              'parent-loop': errno.EEXIST, 'leaf-directory': errno.EISDIR,
              'leaf-symlink': errno.ELOOP, 'overlong-leaf': errno.ENAMETOOLONG}
    if name in errors:
        return 1 << 32 | errors[name]
    if name in ('leaf-hardlink', 'leaf-writable'):
        return 3 << 32 | 2
    return 0

def projected(report):
    rows = []
    for step in report['operations']:
        if step['action'] == 'release':
            rows.append({k: step[k] for k in ('action', 'status', 'actual_fd_closed')})
            continue
        row = {key: step[key] for key in ('action', 'path_hex', 'status', 'acquired',
                                         'owner_present', 'input_unchanged')}
        if 'observation' in step:
            observed, words = step['observation'], step['observation']['words']
            row['observation'] = {
                'magic': words[0], 'path_length': words[2], 'mode': words[5],
                'nlink': words[6], 'uid': words[7], 'size': words[8],
                'writable_create_lock_mode': words[9:], 'flags': observed['flags'],
                'fd_flags': observed['fd_flags'],
                'resolved_private_path_hex': observed['resolved_private_path_hex'],
            }
        rows.append(row)
    return {'scenario': report['scenario'], 'operations': rows,
            'before': report['before'], 'after': report['after'],
            'stable_inode_on_reacquisition': report.get('stable_inode_on_reacquisition')}

def check_tree(report, scenario):
    kind, name = scenario.split('-', 1)
    before = {bytes.fromhex(row['path_hex']): row for row in report['before']}
    after = {bytes.fromhex(row['path_hex']): row for row in report['after']}
    require(len(before) == len(report['before']) and len(after) == len(report['after'])
            and list(before) == sorted(before) and list(after) == sorted(after),
            'Actual private filesystem roster is ambiguous')
    for raw_path, row in after.items():
        require(raw_path and not raw_path.startswith(b'/') and b'..' not in raw_path.split(b'/')
                and row['kind'] in ('file', 'directory', 'symlink')
                and type(row['uid']) is int and 0 <= row['uid'] < 1 << 32
                and type(row['mode']) is int and 0 <= row['mode'] <= 0o7777
                and type(row['nlink']) is int and row['nlink'] > 0,
                'Invalid actual private filesystem metadata')
        if row['kind'] == 'file':
            require(row['bytes'] == len(bytes.fromhex(row['data_hex'])) <= 4096,
                    'Actual retained file contents differ')
        if raw_path in before:
            # Creating a nested directory legitimately changes its parent nlink.
            old = before[raw_path]
            require({k: v for k, v in row.items() if k != 'nlink'} ==
                    {k: v for k, v in old.items() if k != 'nlink'}
                    and (row['nlink'] == old['nlink'] or row['kind'] == 'directory'),
                    'Existing lock, destination or parent bytes/mode changed')
    require(set(before) <= set(after), 'Constructor removed an existing private fixture')
    leaf = b'lock' if kind == 'try' else b'.state.snapshot.lock'
    new = {}
    success = expected_status(scenario) == 0
    if success and name not in ('existing',):
        target = leaf
        if name in ('nested', 'umask-077', 'umask-002'):
            new.update({b'new': 'directory', b'new/deep': 'directory'})
            target = b'new/deep/' + leaf
        elif name == 'raw-bytes':
            new[b'dir-\xff'] = 'directory'
            target = b'dir-\xff/' + (b'lock-\xfe' if kind == 'try' else b'.state-\xfe.snapshot.lock')
        elif name == 'dot-relative':
            new[b'parent'] = 'directory'; target = b'parent/' + leaf
        elif name == 'repeat-separator':
            new.update({b'a': 'directory', b'a/b': 'directory'}); target = b'a/b/' + leaf
        elif name == 'parent-dotdot':
            new[b'made'] = 'directory'
        elif name in ('parent-symlink-directory', 'parent-symlink-nested'):
            target = b'actual/' + leaf
            if name.endswith('nested'):
                new[b'actual/deeper'] = 'directory'; target = b'actual/deeper/' + leaf
        elif name == 'parent-mode':
            target = b'shared-parent/' + leaf
        new[target] = 'file'
        if name == 'independent-owners':
            new[b'another-lock' if kind == 'try' else b'.another-state.snapshot.lock'] = 'file'
    elif name == 'nul-leaf':
        new[b'new'] = 'directory'
    elif name == 'overlong-leaf':
        new[b'created'] = 'directory'
    require(set(after) - set(before) == set(new), 'Directory/file side effects differ from complete original contract')
    mask = 0o077 if name == 'umask-077' else 0o002 if name == 'umask-002' else 0o022
    require(report['umask'] == mask, 'Actual constructor umask differs')
    for path, expected_kind in new.items():
        row = after[path]
        require(row['kind'] == expected_kind and row['mode'] ==
                ((0o777 if expected_kind == 'directory' else 0o600) & ~mask),
                'Actual created mode does not preserve mkdir/open and umask')
        if expected_kind == 'file':
            require(row['nlink'] == 1 and row['bytes'] == 0 and row['data_hex'] == '',
                    'Constructor truncated or invented lock bytes')

def case(directory, scenario, executed, python, artifacts):
    directory, executed = Path(directory), Path(executed)
    require(scenario in SCENARIOS, 'Unknown full lock scenario')
    kind, name = scenario.split('-', 1)
    pair = {}
    for backend in ('original', 'native'):
        expected = [python, '-B', '-m', 'hia.platform.worker_journal_lock_aarch64_v1.observe',
                    '--backend', backend, '--artifact', artifacts[backend], '--scenario', scenario,
                    '--output', str(executed / backend)]
        _, streams = command(directory, backend, expected)
        report = json.loads((directory / backend / 'observation.json').read_text())
        require(report['schema'] == 'trnm.worker-journal-lock-observation.v1'
                and report['status'] == 'PASS' and report['backend'] == backend
                and report['scenario'] == scenario and report['owners_remaining'] == 0
                and report['artifact'] == artifacts[backend + '_identity']
                and all(report[field] is False for field in
                        ('runtime_host_business_proxy', 'fault_injection', 'memory_write_fault_probe'))
                and not streams['stdin'] and not streams['stderr'], 'Actual ordinary-kernel lock observation differs')
        operations = report['operations']
        expected_statuses = [expected_status(scenario)]
        if name == 'contention':
            actions = [kind, kind, 'release', kind, 'release']
            expected_statuses = [0, 0 if kind == 'try' else 3 << 32 | 5, 0]
        elif name == 'independent-owners':
            actions = [kind, kind, 'release', 'release']; expected_statuses = [0, 0]
        else:
            actions = [kind] + (['release'] if expected_statuses[0] == 0 else [])
        require([row['action'] for row in operations] == actions,
                'Complete constructor/cleanup operation roster differs')
        constructors = [row for row in operations if row['action'] == kind]
        require([row['status'] for row in constructors] == expected_statuses,
                'Original/native errno or semantic priority differs')
        live = set()
        for row in operations:
            if row['action'] == 'release':
                require(row['status'] == 0 and row['actual_fd_closed'] is True and row['owner'] in live,
                        'Actual original descriptor release omitted')
                live.remove(row['owner'])
                if backend == 'native':
                    require(len(row['native_owner_maps_before']) == 1
                            and row['native_owner_maps_before'][0].split()[1] == 'rw-p'
                            and row['native_owner_maps_after'] == [], 'Native owner allocation remained live')
                else:
                    require(row['native_owner_maps_before'] is None and row['native_owner_maps_after'] is None,
                            'Original owner must not claim native arena observations')
                continue
            require(row['input_unchanged'] is True and type(row['elapsed_ns']) is int
                    and row['elapsed_ns'] >= 0 and row['output_sentinel'] == SENTINEL,
                    'Actual input/output/lifetime observation omitted')
            busy = name == 'contention' and row is constructors[1]
            published = row['status'] == 0 and not busy
            require(row['owner_present'] is published and row['acquired'] ==
                    (1 if published and kind == 'try' else 0 if busy and kind == 'try' else MAX64),
                    'Busy/error publication is not the original Option/File boundary')
            if not published:
                require(row['owner_output'] == SENTINEL and 'observation' not in row,
                        'Refused construction changed output slots')
                if busy and kind == 'snapshot':
                    require(row['elapsed_ns'] >= 450_000_000, 'Original bounded lock returned before its deadline')
                continue
            require(row['owner_output'] not in (0, None, SENTINEL) and row['owner_output'] not in live,
                    'Published owner is absent or aliases another owner')
            live.add(row['owner_output'])
            obs, words = row['observation'], row['observation']['words']
            require(len(words) == 12 and all(type(value) is int and 0 <= value <= MAX64 for value in words)
                    and words[0] == contract.MAGIC and words[3:9] == obs['actual_fd_metadata']
                    and stat.S_ISREG(words[5]) and words[6] == 1 and words[9:] == [1, 1, 2]
                    and (words[5] & 0o022) == 0 and obs['fd_flags'] == 1
                    and obs['flags'] & os.O_ACCMODE == os.O_RDWR
                    and obs['flags'] & os.O_NONBLOCK and obs['flags'] & os.O_NOFOLLOW,
                    'Real metadata, descriptor flags or exclusive owner state differs')
            require(bytes.fromhex(obs['resolved_private_path_hex']) in
                    {bytes.fromhex(item['path_hex']) for item in report['after']},
                    'Owned descriptor was not a retained private inode')
        require(not live, 'Published owner cleanup roster incomplete')
        if name == 'contention':
            require(report['stable_inode_on_reacquisition'] is True and
                    constructors[0]['observation']['words'][3:5] == constructors[2]['observation']['words'][3:5],
                    'Persistent sidecar was replaced during reacquisition')
        if backend == 'native':
            maps = report['native_maps']
            require(len(maps) == 2 and [line.split()[1] for line in maps] == ['r-xp', 'rw-p']
                    and report['native_statx_state'] in (0, 1, 2), 'Native image/cache observation omitted')
        else:
            require(report['native_maps'] == [] and report['native_statx_state'] is None,
                    'Original fixture invented native state')
        check_tree(report, scenario)
        require(report['normalized'] == projected(report) and
                json.loads(streams['stdout']) == {'status': 'PASS', 'scenario': scenario,
                                                 'normalized': projected(report)},
                'Retained actual observer output differs from independently reconstructed result')
        pair[backend] = report
    require(projected(pair['original']) == projected(pair['native']), 'Complete original/native effects differ')
    return {'name': scenario, 'same_original_result': True, **pair}
