"""Original complete journal-read observation gates for Linux AArch64."""
from pathlib import Path
import errno,json,math,struct
from hia.platform.worker_journal_read_aarch64_v1 import contract
from hia.platform.worker_journal_read.original import digest,identity,require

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

def controlled_io(report, directory, scenario):
    from hia.platform.worker_journal_read_aarch64_v1.observe import ActualControl, RACE_CASES, FAULT_CASES, mutated_bytes
    controller = report['kernel_control']
    if scenario not in (*RACE_CASES, *FAULT_CASES):
        require(controller is None, 'Unexpected controlled I/O')
        return
    require(controller['name'] == scenario and type(controller['tid']) is int and controller['tid'] > 0
            and controller['successful_io_fabricated'] is False and controller['actual_action_count'] == 1,
            'Actual bounded syscall control omitted')
    count = len(ActualControl.NUMBERS)
    rows = [(0x20, 0, 0, 0)] + [(0x15, count-i, 0, nr) for i, nr in enumerate(ActualControl.NUMBERS)] + [
        (6, 0, 0, 0x7fff0000), (6, 0, 0, 0x7fc00000)]
    require(controller['filter_hex'] == b''.join(struct.pack('<HBBI', *row) for row in rows).hex(),
            'Actual syscall filter differs')
    actions = []
    for event in controller['events']:
        identifier, tid, flags, nr, arch, ip, *args = struct.unpack('<QIIiIQ6Q', bytes.fromhex(event['request_hex']))
        reply_id, value, error, reply_flags = struct.unpack('<QqiI', bytes.fromhex(event['response_hex']))
        require(identifier > 0 and identifier == reply_id and tid == controller['tid'] and flags == 0
                and nr in ActualControl.NUMBERS and arch == 0xc00000b7 and ip > 0
                and nr == event['syscall'] and args == event['arguments']
                and value == 0 and error == -event['errno']
                and reply_flags == (0 if error else 1)
                and event['continue_actual_io'] == (error == 0),
                'Actual syscall notification/continuation bytes differ')
        if event['action'] is not None:
            actions.append(event['action'])
    require(len(actions) == 1, 'Exactly one actual controlled action is required')
    action = actions[0]
    if scenario in ('grow-after-metadata', 'shrink-after-metadata', 'grow-over-capacity'):
        before, after = (Path(directory) / 'mutation.before.raw'), (Path(directory) / 'mutation.after.raw')
        require(action == {'kind': 'actual-inode-content-mutation-before-seek',
                           'before': identity(before), 'after': identity(after)}
                and after.read_bytes() == mutated_bytes(scenario),
                'Actual retained inode content mutation differs')
    elif scenario in RACE_CASES:
        require(action['kind'] == 'actual-named-inode-change'
                and action['named_check_ordinal'] == (1 if scenario == 'raw-replace-before-name' else 2)
                and (action['after'] is None or action['before'][:2] != action['after'][:2]),
                'Actual named inode change/check ordering differs')
    else:
        number = {'eintr': errno.EINTR, 'eio': errno.EIO, 'ebadf': errno.EBADF,
                  'eagain': errno.EAGAIN, 'eacces': errno.EACCES, 'enoent': errno.ENOENT}[scenario.rsplit('-', 1)[1]]
        require(action == {'kind': 'actual-kernel-errno-once', 'errno': number},
                'Actual one-shot errno control differs')


def _result(report, directory, expected_result, controlled):
    result = report['result']
    words = list(struct.unpack('<16Q', bytes.fromhex(result['snapshot_hex'])))
    data_path = Path(directory) / 'result.data.raw'
    observed = identity(data_path)
    require(observed == result['data'] and observed == {k: expected_result[k] for k in ('bytes', 'sha256')}
            and words[0] == contract.MAGIC and words[3] == observed['bytes']
            and words[4] == expected_result['rows']
            and words[10:12] == [contract.MAX_BYTES, contract.MAX_RECORDS]
            and words[13:] == [0, 0, 0] and result['zero_capacity_at_end'] is True
            and result['invalid_offset_atomic'] is True and result['release']['status'] == 0,
            'Actual complete result data/record bounds differ')
    chunks, offset = [], 0
    with data_path.open('rb') as stream:
        while True:
            raw = stream.read(contract.READ_CHUNK_BYTES)
            if not raw:
                break
            chunks.append({'offset': offset, 'bytes': len(raw), 'sha256': digest(raw), 'canary_unchanged': True})
            offset += len(raw)
    require(result['chunks'] == chunks, 'Actual chunk spans/canaries differ')
    if report['backend'] == 'native':
        require(words[1] in (contract.RESULT_BYTES, contract.EMPTY_RESULT_BYTES)
                and words[2] == contract.DATA_AT and words[6] == words[3] and words[9] == 1
                and result['view_pointer'] == result['owner'] + contract.DATA_AT
                and result['readonly_maps'] and all(row.split()[1] == 'r--p' for row in result['readonly_maps'])
                and result['release']['native_mapping_before'] == 0
                and result['release']['native_mapping_after'] == [-1, errno.ENOMEM]
                and result['fork_probe_omitted_for_active_notifier'] == controlled,
                'Actual immutable result mapping/lifetime differs')
        protection = result['actual_write_protection']
        if controlled:
            require(protection is None, 'Active notifier must not inherit the filter in a write-probe child')
        else:
            require(protection['pid'] > 0 and protection['waited_pid'] == protection['pid']
                    and protection['signal'] == 11 and protection['wait_status'] & 127 == 11
                    and protection['core_limit_bytes'] == 0
                    and protection['attempted_pointer'] == result['view_pointer'],
                    'Actual immutable result write protection observation omitted')
        if report['call'] == 'read_raw':
            require(report['raw_native_source_closed_before_result_use'] is True,
                    'Raw read source descriptor lifetime differs')


def case(directory, scenario, executed, python, artifacts):
    from hia.platform.worker_journal_read_aarch64_v1.observe import expected, RACE_CASES, FAULT_CASES
    directory, executed = Path(directory), Path(executed)
    expected_result = expected(scenario)
    pair = {}
    controlled = scenario in (*RACE_CASES, *FAULT_CASES)
    for backend in ('original', 'native'):
        argv = [python, '-B', '-m', 'hia.platform.worker_journal_read_aarch64_v1.observe', '--backend', backend,
                '--artifact', artifacts[backend], '--scenario', scenario, '--output', executed / backend]
        _, streams = command(directory, backend, argv)
        report = json.loads((directory / backend / 'report.json').read_text())
        require(not streams['stdin'] and not streams['stdout'] and not streams['stderr'],
                'Actual isolated observer did not finish cleanly: ' + scenario)
        require(report['schema'] == 'trnm.worker-journal-read-observation.v1' and report['status'] == 'PASS'
                and report['backend'] == backend and report['scenario'] == scenario
                and type(report['uid']) is int and report['uid'] > 0
                and report['runtime_host_business_proxy'] is False and report['successful_io_fabricated'] is False
                and report['original_operation_bodies_unchanged'] == (backend == 'original'),
                'Actual read observer identity differs')
        require(report['read']['status'] == expected_result['status']
                and report['read']['utf8_detail'] == expected_result['utf8_detail']
                and report['read']['owner_output_untouched_on_failure'] is True
                and report['descriptors_before'] == report['descriptors_after']
                and report['initial_fixture'] == expected_result['initial_fixture']
                and identity(directory / backend / 'input.before.raw') == expected_result['initial_fixture'],
                'Original read precedence/output/descriptor effects differ: ' + scenario)
        if scenario == 'raw-lock-exclusive':
            require(report['read']['seconds'] >= .5, 'Fixed 500ms lock deadline weakened')
        artifact_hash = artifacts['original_sha256'] if backend == 'original' else contract.IMAGE_SHA256
        require(report['artifact_sha256'] == artifact_hash
                and report['held_artifact']['sha256'] == artifact_hash
                and report['held_artifact']['seals'] == 15,
                'Actual compared executable custody differs')
        if backend == 'native':
            mapping = report['mapping']
            require(mapping['bytes'] == contract.IMAGE_BYTES and mapping['seals'] == 15 and len(mapping['maps']) == 2
                    and mapping['maps'][0].split()[1] == 'r-xp' and mapping['maps'][1].split()[1] == 'rw-p',
                    'Actual read image mapping permissions differ')
        else:
            require(report['mapping'] is None, 'Original observer invented native memory mapping')
        if expected_result['status']:
            require(report['result'] is None, 'Refused read published a result')
        else:
            _result(report, directory / backend, expected_result['result'], controlled)
        controlled_io(report, directory / backend, scenario)
        pair[backend] = report
    for name in ('call', 'offset_before', 'offset_after', 'borrowed_fd_still_live',
                 'result_retained_after_file_release_and_unlink'):
        require(pair['original'][name] == pair['native'][name], 'Actual original/native read effect differs: ' + name)
    return {'name': scenario, 'same_original_result': True, **pair}
