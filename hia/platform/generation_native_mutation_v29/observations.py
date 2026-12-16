"""Validate retained actual native effects before comparing independent oracles."""
import hashlib
import json
import struct
from pathlib import Path

from hia.platform.generation_native_mutation_v29.binding import need
from hia.platform.generation_owned_mutation_v22.checkpoint_build import identity
from hia.platform.generation_witness_owned_transport_v25.observations import COMPLETE

CASES = ('prepare_reserved', 'replay_prepared', 'prepare_receipt', 'replay_older_record',
         'cold_replay_reserved', 'cold_replay_receipt')
DELTAS = (1, 0, 1, 0, 0, 0)
FIELDS = ('statement', 'dispatch_intent', 'job', 'verified', 'failure', 'cancellation',
          'settlement', 'historical_payment', 'resource_charge')


def load(path):
    need(path.is_file() and not path.is_symlink(), 'Ordinary retained observation required: ' + str(path))
    return json.loads(path.read_bytes())


def artifact(directory, name, expected):
    need(isinstance(name, str) and Path(name).name == name and name not in ('.', '..'),
         'Observed artifact escaped its case directory')
    path = directory / name
    need(path.is_file() and not path.is_symlink(), "Actual retained regular artifact required")
    need(identity(path) == expected, 'Retained actual observation identity differs: ' + name)
    return path.read_bytes()


def common_input_artifact(directory, name, expected):
    """Bind a canonical relative input, including the real Node subdirectory."""
    need(isinstance(name, str), 'Common input path must be a string')
    relative = Path(name)
    need(relative.parts and not relative.is_absolute() and '..' not in relative.parts
         and relative.as_posix() == name,
         'Common input path is not canonical and relative')
    need(directory.is_absolute() and directory.is_dir()
         and directory.resolve(strict=True) == directory,
         'Canonical common input directory required')
    path = directory / relative
    need(path.is_file() and not path.is_symlink()
         and path.resolve(strict=True) == path,
         'Canonical retained common input required')
    need(identity(path) == expected, 'Retained common input identity differs: ' + name)
    return path.read_bytes()


def le(raw, offset):
    need(0 <= offset <= len(raw) - 8, 'Incomplete observed state word')
    return int.from_bytes(raw[offset:offset + 8], 'little')


def history(raw):
    need(len(raw) >= 172, 'Incomplete real generation snapshot')
    sequence, root = le(raw, 132), raw[140:172]
    rows, at = [], 172
    while at < len(raw):
        need(at + 48 <= len(raw), 'Incomplete actual event metadata')
        number, size = le(raw, at), le(raw, at + 40)
        need(number == len(rows) + 1 and 0 < size <= 16384 and at + 48 + size <= len(raw),
             'Actual generation history framing differs')
        rows.append((number, raw[at + 8:at + 40], raw[at + 48:at + 48 + size]))
        at += 48 + size
    need(at == len(raw) and len(rows) == sequence and root == (rows[-1][1] if rows else bytes(32)),
         'Actual complete history does not match its retained head')
    return {'sequence': sequence, 'root': root, 'rows': rows, 'context': raw[:132]}


V16_EVENTS = (1010, 1011, 1020, 1021, 1030)


def raw_identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def audits(directory):
    rows, captured = load(directory / 'audit.json'), []
    need(load(directory / 'audit-problem.json') == {'problem': None},
         'The retained actual audit reported an invalid borrow')
    names = []
    for index, row in enumerate(rows):
        event = row['event']
        need(type(event) is int, 'Actual audit event must be an integer')
        stem = 'audit-' + str(index).zfill(3) + '-' + str(event)
        need(row['raw_file'] == stem + '.raw' and row['state_file'] == stem + '.state.raw',
             'The complete ordered native audit file roster differs')
        names.extend((row['raw_file'], row['state_file']))
        raw = artifact(directory, row['raw_file'], row['raw'])
        state = artifact(directory, row['state_file'], row['state'])
        if event in V16_EVENTS:
            extent = 16384
            need(len(raw) <= 4096, 'Actual V16 request/response extent differs')
        elif event in (1230, 1231):
            extent = 3561
            need(96 <= len(raw) <= 3577 and len(raw) == 96 + le(raw, 88)
                 and le(raw, 80) == le(raw, 88), 'Actual typed prefix extent differs')
        elif event in (1250, 1251):
            extent = 192
            need(len(raw) == 224, 'Actual V25 terminal input extent differs')
        else:
            need(event < 1000, 'Unknown native witness audit event')
            extent = 8192 if event in (70, 71) else 65536
            need(len(raw) <= 1048576, 'Actual mutation audit extent differs')
        need(len(state) == extent and row['phase'] == le(state, 0)
             and row['action'] == le(state, 8) and row['publication_bytes'] == le(state, 24)
             and row['status'] == le(state, 32), 'Actual audit state identity or fields differ')
        if event == 60:
            need(len(raw) == 1048576, 'Actual physical snapshot audit extent differs')
        if event == 61:
            need(len(raw) == 72 and row['checkpoint'] == raw.hex(), 'Actual checkpoint audit differs')
        if event in V16_EVENTS:
            need(row['last_verified'] == state[256:328].hex()
                 and row['has_last_verified'] == le(state, 56), 'Actual authenticated Witness state differs')
        captured.append((row, raw, state))
    need(sorted(names) == sorted(path.name for path in directory.glob('audit-*.raw')),
         'Unindexed or missing raw audit bytes')
    return captured


def witness_runs(captured):
    runs, pending = [], []
    for row, raw, state in captured:
        if row['event'] < 1000:
            continue
        pending.append((row['event'] - 1000, raw, state))
        if row['event'] == 1251:
            runs.append(pending)
            pending = []
    need(not pending, 'A native witness request lacks its final terminal audit')
    return runs


def native_exchange(stages, effects, operation):
    """Read the exact V16/V23/V25 sequence; no native or oracle call occurs."""
    actions = [1, 1, 2, 1, 4] + ([1] if operation == 1 else [])
    need([row['action'] for row in effects] == actions, 'Native physical action order differs')
    expected_events = []
    for action in ([1, 1, 2, 3, 1, 4, 5, 1] if operation == 1 else [1, 1, 2, 3, 1, 4, 5]):
        expected_events += [10, 11, 20]
        if action == 4:
            expected_events += [230, 231]
        expected_events.append(21)
    expected_events += [10, 11, 30, 250, 251]
    need([event for event, _, _ in stages] == expected_events,
         'An actual native stage is missing, duplicated or reordered')
    request = stages[0][1]
    need(len(request) == 168 and request[:4] == b'WRQ1'
         and int.from_bytes(request[4:8], 'little') == operation and request[8:24] == bytes(16),
         'The exact inherited-deadline V16 request changed')
    phase_rows = [(raw, state) for event, raw, state in stages if event == 11]
    phases = list(range(1, 9 if operation == 1 else 8)) + [0]
    need([le(state, 0) for _, state in phase_rows] == phases, 'Original HIA request phases differ')
    native_crypto = [le(state, 8) for event, _, state in stages
                     if event == 20 and le(state, 8) in (3, 5)]
    need(native_crypto == [3, 5], 'Actual same-image signing and verification audit differs')
    need(all(row.get('error') is None and row['provider'] == 'native-linux-v26'
             and row['read_only_audit'] is True and row['host_callback'] is False for row in effects),
         'An observed physical effect lacks the fixed native provider boundary')
    actual_effects, pending = [], None
    for event, raw, state in stages:
        if event == 20:
            need(pending is None, 'A native effect overlaps another effect')
            pending = (le(state, 8), raw, state)
        elif event == 21:
            need(pending is not None and pending[0] == le(state, 8)
                 and pending[2] == state, 'An effect return changed or lost its borrowed HIA state')
            action, packet, _ = pending
            pending = None
            if action in (1, 2, 4):
                actual_effects.append((action, packet, raw))
    need(pending is None and len(actual_effects) == len(effects), 'An actual physical effect is missing')
    clocks = []
    for row, (action, packet, response) in zip(effects, actual_effects):
        need(row['action'] == action and row['request'] == packet.hex()
             and row['response'] == response.hex(), 'Physical observation differs from actual native ABI bytes')
        need(not {'syscalls', 'start_ns', 'end_ns', 'elapsed_ns', 'real_instant_epoch'}.intersection(row),
             'Direct native bytes were relabelled as a host physical measurement')
        if action == 1:
            need(packet == b'' and len(response) == 8, 'Actual native clock extent differs')
            clocks.append(le(response, 0))
        elif action == 2:
            need(packet == b'' and len(response) == 32 and response != bytes(32),
                 'Actual native kernel entropy extent differs')
    need(all(a <= b for a, b in zip(clocks, clocks[1:])), 'Native monotonic clocks moved backwards')
    until = clocks[0] + 250_000_000
    need(until < 1 << 64 and len(clocks) == (4 if operation == 1 else 3)
         and all(clock < until for clock in clocks[1:]), 'The original 250 ms deadline was not retained')
    transport = effects[4]
    wire, reply = bytes.fromhex(transport['request']), bytes.fromhex(transport['response'])
    need(len(wire) == 3562 and le(wire, 0) == until and len(reply) == 3481,
         'The actual original deadline or complete native wire extent differs')
    wire = wire[8:]
    checkpoint = phase_rows[-1][1][256:328]
    need(wire[:5] == b'PWR1' + bytes([operation]) and reply[:4] == b'PWS1'
         and wire[5:69] == reply[4:68] and wire[213:245] != bytes(32)
         and reply[140:172] == wire[213:245] and reply[68:140] == checkpoint,
         'The actual signed wire, binding, entropy challenge or reply checkpoint differs')
    need(wire[213:245] == bytes.fromhex(effects[2]['response']),
         'The actual native entropy was not the transmitted challenge')
    if operation == 1:
        need(request[24:] == bytes(144) and wire[69:213] == bytes(144),
             'Current no longer uses the original empty predecessor/successor fields')
    else:
        need(wire[69:213] == request[24:] and wire[141:213] == checkpoint,
             'The actual CAS wire differs from the V16 predecessor/successor request')
    need(transport['typed_callback'] is True and transport['v16_effect_response'] == reply.hex(),
         'Successful typed transport did not publish the full reply into V16')
    descriptor = transport['typed']
    need(set(descriptor) == {'kind', 'phase', 'errno', 'sent_bytes', 'received_bytes', 'observed_ns'}
         and all(type(value) is int for value in descriptor.values())
         and {key: descriptor[key] for key in ('kind', 'phase', 'errno', 'sent_bytes', 'received_bytes')}
             == {'kind': 0, 'phase': 3, 'errno': 0, 'sent_bytes': 3554, 'received_bytes': 3481}
         and clocks[2] <= descriptor['observed_ns'] < until,
         'Actual native complete transport disposition or completion time differs')
    if operation == 1:
        need(descriptor['observed_ns'] <= clocks[3], 'Native completion follows final Current clock')
    physical_input = struct.pack('<8s11Q', b'WPR23V1\0', operation, 0, 1, until,
        descriptor['observed_ns'], 0, 3, 0, 3554, 3481, 3481) + reply
    physical = [row for row in stages if row[0] in (230, 231)]
    need(physical[0][1] == physical[1][1] == physical_input
         and physical[1][2] == COMPLETE + reply, 'Actual V23 output differs from the native descriptor')
    terminal_input = struct.pack('<8s7Q', b'WFT25V1\0', operation, 0, 0, 1, 1, 0, 0)
    terminal_input += COMPLETE + checkpoint + (198).to_bytes(8, 'little')
    terminal_output = bytes(32) + COMPLETE + checkpoint + bytes(8)
    terminal = [row for row in stages if row[0] in (250, 251)]
    need(terminal[0][1] == terminal[1][1] == terminal_input and terminal[1][2] == terminal_output,
         'Actual terminal reconciliation differs from the authenticated result')
    final = phase_rows[-1][1]
    need(le(final, 56) == 1 and le(final, 24) == 72 and le(final, 32) == 0 and le(final, 40) == 0,
         'Actual V16 did not preserve its authenticated published checkpoint')
    return {'v16': len(phase_rows), 'v23': 1, 'terminal': 1, 'physical': len(effects), 'crypto': 2}


def protocol(directory, captured, expected_exchanges, advanced):
    rows = load(directory / 'physical.json')
    actions = [row['action'] for row in rows]
    expected = [1, 1, 2, 1, 4, 1] + ([1, 1, 2, 1, 4] if advanced else [])
    need(actions == expected, 'Actual direct native physical sequence differs')
    runs = witness_runs(captured)
    need(len(runs) == expected_exchanges == 1 + int(advanced), 'Actual native exchange roster differs')
    native_exchange(runs[0], rows[:6], 1)
    if advanced:
        native_exchange(runs[1], rows[6:], 2)
    crypto = [row['action'] for row, _, _ in captured if row['event'] == 1020 and row['action'] in (3, 5)]
    return {'exchanges': expected_exchanges, 'native_crypto_actions': crypto,
            'physical_actions': actions, 'clock_reads': actions.count(1),
            'transport_calls': actions.count(4), 'host_crypto_calls': 0}


def descriptor_lifecycle(directory, *, factory=False):
    value = load(directory / 'descriptors.json')
    expected_schema = ('trnm.generation-native-mutation-factory-descriptors.v29' if factory else
                       'trnm.generation-native-mutation-descriptor-lifecycle.v29')
    need(value['schema'] == expected_schema and value['status'] == 'PASS'
         and value['readonly_procfs_fstat'] is True and value['inside_request_timing'] is False,
         'The real socket descriptor lifecycle was not independently observed')
    fd = value['caller_fd']
    need(type(fd) is int and fd >= 0 and type(value['socket_device']) is int and value['socket_device'] > 0
         and type(value['socket_inode']) is int and value['socket_inode'] > 0,
         'Missing actual socket device/inode identity')
    phases = ['before_constructor', 'after_constructor']
    counts = [1, 1] if factory else [1, 2]
    if not factory:
        phases.append('after_native_close')
        counts.append(1)
    phases.append('after_caller_drop')
    counts.append(0)
    stages = value['stages']
    need(len(stages) == len(phases), 'The actual descriptor lifecycle is incomplete')
    for stage, phase, count in zip(stages, phases, counts):
        need(stage == load(directory / ('descriptors.' + phase + '.json'))
             and stage['phase'] == phase and type(stage['count']) is int and stage['count'] == count
             and len(stage['fds']) == count and all(type(item) is int and item >= 0 for item in stage['fds'])
             and sorted(set(stage['fds'])) == stage['fds']
             and (fd in stage['fds'] if count else not stage['fds']), 'Actual live descriptor aliases differ')
    if not factory:
        need(stages[0]['fds'] == stages[2]['fds'] == [fd]
             and len(set(stages[1]['fds']) - {fd}) == 1, 'The native duplicate was not independently released')
    else:
        need(stages[0]['fds'] == stages[1]['fds'] == [fd]
             and value['peer_read_bytes_after_caller_drop'] == 0 and value['peer_error'] is None,
             'A rejected factory retained a duplicate or failed actual peer EOF')
    return value


def image_capture(directory, expected):
    need(load(directory / 'native-image.json') == {'image': expected, 'sealed_memfd': True,
         'direct_native_physical_factory': True, 'host_physical_callback_functions': 0},
         'The actual sealed native image was not bound before execution')


def native_transcript(directory):
    actual = load(directory / 'witness-transcript.json')
    wanted, counts = [], {'v16': 0, 'v23': 0, 'terminal': 0}
    order = [('constructor-hot', 'native-hot')]
    order += [('case-' + str(i).zfill(2), 'native-hot') for i in range(4)]
    order += [('constructor-cold', 'native-cold')]
    order += [('case-' + str(i).zfill(2), 'native-cold') for i in range(4, 6)]
    for name, label in order:
        case = directory / name
        call, returned = load(case / 'call.json'), load(case / 'raw-return.json')
        before, after = (case / 'input-before.raw').read_bytes(), (case / 'input-after.raw').read_bytes()
        need(call['status'] == returned['status'] == 0 and before == after
             and returned['input_before'] == raw_identity(before)
             and returned['input_after'] == raw_identity(after) and returned['audit_problem'] is None,
             'Raw native return lost its complete request or audit identity')
        flags = call['caller_flags_before']
        need(type(flags) is int and flags >= 0 and call['caller_flags_after'] == flags
             and call['native_physical_provider'] is True and call['host_physical_callback_functions'] == 0,
             'Native I/O changed the caller flags or crossed the physical boundary')
        if name.startswith('case-'):
            raw = (case / 'output.raw').read_bytes()
            need(returned['output'] == raw_identity(raw) and returned['fenced'] == returned['unavailable'] == 0
                 and returned['elapsed_ns'] == call['elapsed_ns']
                 and returned['actual_node_calls'] == call['actual_node_calls'],
                 'Raw native return differs from the retained public result')
        else:
            need(returned['has_owner'] is True and returned['caller_flags_before'] == flags
                 and returned['caller_flags_after'] == flags, 'Raw constructor return differs')
        captured = audits(case)
        counts['v16'] += sum(row['event'] == 1011 for row, _, _ in captured)
        counts['v23'] += sum(row['event'] == 1231 for row, _, _ in captured)
        counts['terminal'] += sum(row['event'] == 1251 for row, _, _ in captured)
        for row in load(case / 'physical.json'):
            if row['action'] != 4:
                continue
            wire = bytes.fromhex(row['request'])
            wanted.append({'client': label, 'request': wire[8:].hex(), 'reply': row['response'],
                'typed': row['typed'], 'actual_unix_stream': True, 'read_only_native_audit': True,
                'host_physical_callback': False, 'caller_flags_before': flags, 'caller_flags_after': flags})
    need(actual == wanted and len(actual) == 10, 'Complete native transcript differs from retained ABI observations')
    need(load(directory / 'native-peer-closes.json') == [
        {'client': 'native-hot', 'actual_service_exchanges': 7, 'peer_eof_after_owner_and_caller_close': True},
        {'client': 'native-cold', 'actual_service_exchanges': 3, 'peer_eof_after_owner_and_caller_close': True}],
        'The actual service exchanges or independently observed peer EOF differs')
    need(counts == {'v16': 88, 'v23': 10, 'terminal': 10}, 'Actual complete native audit census differs')
    return counts


def steps(captured, *, constructor, advanced=False):
    effects = [(1, 1, 198), (2, 2, 198)]
    if not constructor:
        effects += [(3, 3, 198), (4, 1, 198)]
        if advanced:
            effects += [(5, 2, 198), (6, 1, 198)]
    effects += [(0, 0, 0)]
    rows = [(row, raw, state) for row, raw, state in captured if row['event'] in (70, 71)]
    need([row['event'] for row, _, _ in rows] == [70, 71] * len(effects),
         'Actual coordinator before/after audit census differs')
    need([(row['phase'], row['action'], row['status']) for row, _, _ in rows[1::2]] == effects,
         'Actual HIA checkpoint/Current/action/after/Advance/final decision order differs')
    for index in range(2, len(rows), 2):
        need(rows[index][2] == rows[index - 1][2],
             'An external effect modified the private HIA coordinator state')
    for row, _, state in rows[1::2]:
        need(le(state, 40) == 0 and row['publication_bytes'] ==
             (72 if row['status'] == 0 and not constructor else 0),
             'Normal coordinator quarantine/publication state differs')
    return len(effects)


def validate_constructor(directory, point, physical_history):
    row, close = load(directory / 'result.json'), load(directory / 'close.json')
    need(row['status'] == 'CONSTRUCTOR_PASS' and row['native_calls'] == 1
         and row['local_equals_authenticated_current'] is True and row['input_unchanged'] is True
         and row['owned_signing_seed_consumed'] is True and row['caller_flags_unchanged'] is True
         and row['native_physical_provider'] is True and row['host_physical_callback_functions'] == 0
         and row['writer_reacquired_with_zero_busy_timeout'] is True and row['sqlite_descriptors_after'] == [],
         'Actual operational constructor ownership or local/Current observation differs')
    need(directory.name in ('constructor-hot', 'constructor-cold'), 'Unknown native owner profile')
    flags = close['caller_flags_before']
    need(type(flags) is int and flags >= 0 and close == {'status': 0, 'consumed': True,
         'caller_flags_before': flags, 'caller_flags_after_native_close': flags,
         'physical_calls': 40 if directory.name == 'constructor-hot' else 18,
         'native_physical_provider': True, 'host_physical_callback_functions': 0,
         'read_only_descriptor_census': True, 'reentrant_release_callback_qualified': False},
         'Actual consuming native close or retained caller descriptor differs')
    descriptor_lifecycle(directory)
    before, after = (directory / 'input-before.raw').read_bytes(), (directory / 'input-after.raw').read_bytes()
    need(before == after and before[:4] == b'GC18', 'Actual constructor modified its input')
    captured = audits(directory)
    checkpoints = [raw for audit, raw, _ in captured if audit['event'] == 61]
    snapshots = [raw for audit, raw, _ in captured if audit['event'] == 60]
    need(checkpoints == [point] and row['authenticated_checkpoint'] == point.hex()
         and len(snapshots) == 1 and snapshots[0][4096:4096 + len(physical_history)] == physical_history,
         'Constructor did not read its actual complete physical journal before Current')
    need(row['protocol'] == protocol(directory, captured, 1, False), 'Constructor protocol summary differs')
    terminals = [state[256:328] for audit, _, state in captured
                 if audit['event'] == 1011 and audit['phase'] == 0 and audit['status'] == 0]
    need(terminals == [point], 'Constructor point was not authenticated by actual native ClientFinal')
    return steps(captured, constructor=True)


def witness_point(row):
    root = bytes.fromhex(row['root'])
    need(type(row['sequence']) is int and 0 < row['sequence'] < (1 << 64)
         and len(root) == 64 and any(root), 'Actual durable Witness checkpoint shape differs')
    return row['sequence'].to_bytes(8, 'big') + root


def public_checkpoint(directory, expected):
    call = load(directory / 'call.json')
    raw = (directory / 'output.raw').read_bytes()
    need(call['status'] == 0 and call['input_unchanged'] is True and call['output_suffix_unchanged'] is True
         and raw == expected + bytes([0xa5]) * 32, 'Actual independent public HIA checkpoint differs')
    captured = audits(directory)
    need([row['event'] for row, _, _ in captured] == [60, 61] and captured[1][1] == expected,
         'Public checkpoint did not retain its actual physical/full-history audit')


def native_case(directory, row, index):
    name, delta = CASES[index], DELTAS[index]
    need(all(type(row[key]) is int for key in ('status', 'journal_delta', 'native_owner_calls',
             'public_checkpoint_calls', 'private_checkpoint_calls', 'before_count', 'after_count', 'actual_node_calls')),
         'Actual native case has a non-integer status or census')
    need(row['case'] == name and row['status'] == 0 and row['candidate'] is True
         and row['journal_delta'] == delta and row['native_owner_calls'] == 1
         and row['public_checkpoint_calls'] == 1 and row['private_checkpoint_calls'] == 2 + delta,
         'Actual native case/mode/call census differs')
    for flag in ('whole_input_unchanged', 'output_guard_unchanged', 'writer_reacquired_with_zero_busy_timeout',
                 'actual_public_checkpoint_matches', 'caller_flags_unchanged', 'native_physical_provider'):
        need(row[flag] is True, 'Actual native case claim missing: ' + flag)
    need(row['host_physical_callback_functions'] == 0, 'A host physical callback was admitted')
    need(row['sqlite_descriptors_after'] == [] and row['quarantined'] is False
         and row['witness_unavailable'] is False and row['actual_final_reread_after_advance'] is bool(delta),
         'Actual native state/release/final-read result differs')
    before_raw = (directory / 'generation-before.raw').read_bytes()
    after_raw = (directory / 'generation-after.raw').read_bytes()
    before, after = history(before_raw), history(after_raw)
    need(row['before_count'] == before['sequence'] and row['after_count'] == after['sequence']
         and after['sequence'] == before['sequence'] + delta and before['context'] == after['context']
         and row['after_event_root'] == after['root'].hex(), 'Actual local append head or context differs')
    input_before = (directory / 'input-before.raw').read_bytes()
    input_after = (directory / 'input-after.raw').read_bytes()
    output = (directory / 'output.raw').read_bytes()
    need(input_before == input_after and input_before[:4] == b'GP12'
         and input_before[8:140] == after['context'] and len(output) == 104
         and output[:32].hex() == row['id'] and le(output, 32) == after['sequence']
         and output[40:72] == after['root'] and output[72:] == bytes([0xa5]) * 32,
         'Actual native public input/result/canary differs')
    witness_before, witness_after = witness_point(row['actual_witness_before']), witness_point(row['actual_witness_after'])
    point = bytes.fromhex(row['authenticated_checkpoint'])
    need(point == witness_after and int.from_bytes(point[:8], 'big') == after['sequence'] + 1,
         'Actual accepted Witness head differs from complete local history')
    if delta:
        need(before['rows'] == after['rows'][:-1]
             and row['actual_witness_after']['previous_sequence'] == row['actual_witness_before']['sequence']
             and row['actual_witness_after']['previous_root'] == row['actual_witness_before']['root'],
             'Actual append/CAS changed its real predecessor')
        need((directory / 'new-event.raw').read_bytes() == after['rows'][-1][2]
             and row['event'] == after['rows'][-1][2].hex(), 'New durable event observation differs')
    else:
        need(before_raw == after_raw and row['actual_witness_before'] == row['actual_witness_after']
             and row['event'] is None and not (directory / 'new-event.raw').exists(),
             'Actual normal Replay appended or advanced durable state')
    captured = audits(directory)
    checkpoints = [raw for audit, raw, _ in captured if audit['event'] == 61]
    snapshots = [raw for audit, raw, _ in captured if audit['event'] == 60]
    expected_points = [witness_before, point] + ([point] if delta else [])
    expected_histories = [before_raw, after_raw] + ([after_raw] if delta else [])
    need(checkpoints == expected_points and len(snapshots) == len(expected_histories)
         and all(raw[4096:4096 + len(expected)] == expected for raw, expected in zip(snapshots, expected_histories)),
         'Actual before/after/final physical snapshots and complete checkpoints differ')
    need(row['protocol'] == protocol(directory, captured, 1 + delta, bool(delta)),
         'Actual native protocol summary differs')
    node = load(directory / 'node.json')
    actions = [1, 2, 3] if delta else [3]
    need(row['actual_node_actions'] == actions and row['actual_node_calls'] == len(actions)
         and [call['action'] for call in node['calls']] == actions and node['errors'] == []
         and len(node['observations']) == len(actions)
         and row['actual_node_observations'] == node['calls']
         and all('error' not in call for call in node['calls']), 'Actual Node callback outcomes/order differ')
    if delta:
        event, clock = after['rows'][-1][2], bytes.fromhex(node['calls'][0]['response'])
        need(len(event) == 866 and len(clock) == 48 and event[177:217] == clock[8:],
             'Committed native event does not bind the actual observed Node clock')
    flow = load(directory / 'flow.json')
    need(all(item['kind'] in ('audit', 'native_physical', 'node') for item in flow), 'Unknown actual mutation flow event')
    observed_audits = [item for item in flow if item['kind'] == 'audit']
    wanted_audits = [{'kind': 'audit', 'event': audit['event'], 'phase': audit['phase'],
                      'action': audit['action'], 'status': audit['status']} for audit, _, _ in captured]
    need(observed_audits == wanted_audits
         and [item['action'] for item in flow if item['kind'] == 'node'] == actions
         and [item['action'] for item in flow if item['kind'] == 'native_physical'] == row['protocol']['physical_actions']
         and all(item == {'kind': 'native_physical', 'action': item['action'],
                          'source_event': 1021, 'read_only_audit': True}
                 for item in flow if item['kind'] == 'native_physical'),
         'Actual interleaved mutation flow does not match retained observations')
    reads = [i for i, item in enumerate(flow) if item['kind'] == 'audit' and item['event'] == 61]
    terminals = [i for i, item in enumerate(flow) if item['kind'] == 'audit'
                 and item['event'] == 1011 and item['phase'] == 0 and item['status'] == 0]
    nodes = [i for i, item in enumerate(flow) if item['kind'] == 'node']
    need(reads[0] < terminals[0] < nodes[0] <= nodes[-1] < reads[1]
         and (not delta or reads[1] < terminals[1] < reads[2]),
         'Physical before/after/final observations escaped actual Current/Node/Advance ordering')
    authenticated = [state[256:328] for audit, _, state in captured
                     if audit['event'] == 1011 and audit['phase'] == 0 and audit['status'] == 0]
    need(authenticated == [witness_before] + ([point] if delta else []),
         'Actual Current/Advance native authentication does not match observed checkpoints')
    public_checkpoint(directory / 'public-checkpoint', point)
    return steps(captured, constructor=False, advanced=bool(delta))


def validate_native(directory, value, expected_image):
    need(value['schema'] == 'trnm.generation-native-mutation-native-observation.v29'
         and value['status'] == 'NATIVE_NORMAL_PASS' and value['candidate'] is True
         and value['image'] == expected_image, 'Actual native observation schema/status/image differs')
    for key in ('cold_service_reopened', 'all_initial_inputs_unchanged', 'body_observation_deferred'):
        need(value[key] is True, 'Actual normal mutation evidence missing: ' + key)
    for key in ('original_oracle_executed', 'host_business_decision_proxy', 'oracle_result_supplied_to_native',
                'all_fault_or_race_domains_qualified', 'historical_cold_cas_retry_qualified',
                'production_activation', 'whole_chain_native'):
        need(value[key] is False, 'Actual observation overstates its qualified scope: ' + key)
    need(value['retained_cold_checkpoint_source'] == 'native authenticated audit',
         'Cold service was not reopened from the candidate-authenticated point')
    image_capture(directory, expected_image)
    need(value['native_physical_provider'] is True and value['native_cached_signing'] is True
         and value['close_reentrant_release_callback_qualified'] is False,
         'Native mutation physical/signing or callback scope differs')
    wanted = {'native_constructor_calls': 2, 'native_prepare_calls': 6, 'native_close_calls': 2,
              'public_checkpoint_calls': 6, 'private_checkpoint_calls': 16,
              'new_durable_successors': 2, 'replays': 4, 'actual_node_calls': 10,
              'actual_witness_exchanges': 10, 'actual_witness_service_exchanges': 10,
              'native_crypto_calls': 20, 'physical_calls': 58, 'physical_clock_reads': 38,
              'host_crypto_calls': 0, 'host_physical_callback_functions': 0,
              'actual_descriptor_lifecycles': 2, 'native_peer_eof_closes': 2}
    for key, expected in wanted.items():
        need(type(value[key]) is int and value[key] == expected, 'Actual native census differs: ' + key)
    cases = value['cases']
    need(len(cases) == 6 and tuple(row['case'] for row in cases) == CASES,
         'Actual native normal case roster differs')
    native_steps = 0
    for index, row in enumerate(cases):
        case = directory / ('case-' + str(index).zfill(2))
        need(load(case / 'result.json') == row, 'Case observation differs from its retained original result')
        native_steps += native_case(case, row, index)
    initial = witness_point(cases[0]['actual_witness_before'])
    cold = witness_point(cases[4]['actual_witness_before'])
    native_steps += validate_constructor(directory / 'constructor-hot', initial,
        (directory / 'case-00/generation-before.raw').read_bytes())
    native_steps += validate_constructor(directory / 'constructor-cold', cold,
        (directory / 'case-03/generation-after.raw').read_bytes())
    need(cold.hex() == cases[3]['authenticated_checkpoint']
         and native_steps == 40 and value['final_checkpoint'] == cases[-1]['authenticated_checkpoint']
         and witness_point(value['final_witness']).hex() == value['final_checkpoint'],
         'Actual retained cold point or final owner/Witness state differs')
    need([row['before_count'] for row in cases] == [0, 1, 1, 2, 2, 2]
         and [row['after_count'] for row in cases] == [1, 1, 2, 2, 2, 2]
         and len({row['id'] for row in cases}) == 2
         and cases[0]['id'] == cases[1]['id'] == cases[3]['id'] == cases[4]['id']
         and cases[2]['id'] == cases[5]['id'], 'Actual old-record hot/cold Replay semantics differ')
    transcript = load(directory / 'witness-transcript.json')
    need(len(transcript) == 10 and all('error' not in row for row in transcript),
         'Actual independent Unix Witness transcript differs')
    counts = native_transcript(directory)
    return {**wanted, 'actual_coordinator_steps': native_steps,
            'native_v16_calls': counts['v16'], 'native_v23_calls': counts['v23'],
            'native_terminal_calls': counts['terminal'],
            'native_provider_duplicates_released': 2, 'original_candidate_history_inspections': 6}


def body_fields(directory, row):
    fields = row['fields']
    need(set(fields) == set(FIELDS), 'Incomplete original public readback fields')
    body = b''.join(bytes.fromhex(fields[name]) for name in FIELDS)
    need(row['body'] == body.hex() and (directory / 'body.raw').read_bytes() == body
         and identity(directory / 'body.raw') == row['body_identity'],
         'Retained complete original public readback body differs from its nine fields')
    return fields


def validate_original(directory, value):
    need(value['schema'] == 'trnm.generation-native-mutation-original-observation.v29'
         and value['status'] == 'ORIGINAL_NORMAL_PASS' and value['candidate'] is False,
         'Separate original V3 observation did not pass')
    wanted = {'original_v3_constructor_calls': 2, 'original_v3_prepare_calls': 6,
              'new_durable_successors': 2, 'replays': 4, 'actual_runtime_clock_calls': 2,
              'actual_witness_exchanges': 11, 'actual_witness_service_exchanges': 11,
              'owner_witness_exchanges': 10, 'independent_pre_stop_current_exchanges': 1}
    for key, expected in wanted.items():
        need(type(value[key]) is int and value[key] == expected, 'Actual original V3 census differs: ' + key)
    need(value['cold_service_reopened'] is True and value['all_initial_inputs_unchanged'] is True
         and value['retained_cold_checkpoint_source'] == 'separate original authenticated Current',
         'Actual original cold reopen evidence differs')
    for key in ('candidate_artifact_or_result_supplied', 'all_fault_or_race_domains_qualified',
                'production_activation', 'whole_chain_native'):
        need(value[key] is False, 'Original observation overstates its boundary: ' + key)
    cases = value['cases']
    need(tuple(row['case'] for row in cases) == CASES, 'Original public operation roster differs')
    for index, row in enumerate(cases):
        case, delta = directory / ('case-' + str(index).zfill(2)), DELTAS[index]
        need(all(type(row[key]) is int for key in ('status', 'journal_delta', 'before_count', 'after_count',
                 'actual_witness_exchanges')), 'Actual original case has a non-integer status or census')
        need(load(case / 'result.json') == row and row['status'] == 0 and row['candidate'] is False
             and row['journal_delta'] == delta and row['actual_witness_exchanges'] == 1 + delta
             and len(row['actual_runtime_clocks']) == delta and row['quarantined'] is False,
             'Actual original V3 operation result differs')
        for flag in ('original_public_prepare', 'original_with_recovery_fence_v3',
                     'original_public_historical_readback', 'writer_reacquired_with_zero_busy_timeout'):
            need(row[flag] is True, 'Original API evidence missing: ' + flag)
        need(row['original_node_funding_claim_callbacks_instrumented'] is False,
             'Unmodified original Node callbacks were incorrectly reported as instrumented')
        body_fields(case, row)
        before_raw, after_raw = (case / 'generation-before.raw').read_bytes(), (case / 'generation-after.raw').read_bytes()
        before, after = history(before_raw), history(after_raw)
        need(row['before_count'] == before['sequence'] and row['after_count'] == after['sequence']
             and after['sequence'] == before['sequence'] + delta and after['root'].hex() == row['after_event_root']
             and before['context'] == after['context'], 'Actual original generation head differs')
        need(row['checkpoint'] == witness_point(row['actual_witness_after']).hex()
             and int.from_bytes(bytes.fromhex(row['checkpoint'])[:8], 'big') == after['sequence'] + 1,
             'Actual original recovery checkpoint differs from its durable Witness')
        if delta:
            event = (case / 'new-event.raw').read_bytes()
            need(len(event) == 866 and event == after['rows'][-1][2] and event.hex() == row['event']
                 and event[177:217].hex() == row['actual_runtime_clocks'][0]
                 and before['rows'] == after['rows'][:-1], 'Original event does not bind its actual runtime clock')
        else:
            need(before_raw == after_raw and row['actual_witness_before'] == row['actual_witness_after']
                 and row['event'] is None, 'Original Replay changed durable state')
    transcript = load(directory / 'witness-transcript.json')
    need(len(transcript) == 11 and all('error' not in row for row in transcript)
         and value['final_checkpoint'] == cases[-1]['checkpoint']
         and witness_point(value['final_witness']).hex() == value['final_checkpoint'],
         'Original final state or independent Unix service transcript differs')
    return wanted


def validate_inspection(directory, candidate, value, native, original, common):
    need(value['schema'] == 'trnm.generation-native-mutation-candidate-inspection.v29'
         and value['status'] == 'CANDIDATE_INSPECTION_PASS' and value['native_calls'] == 0
         and value['candidate_result'] == identity(candidate / 'result.json'),
         'Separate original candidate inspection did not pass')
    for flag in ('candidate_evidence_unchanged', 'all_initial_inputs_unchanged',
                 'original_complete_history_and_public_readback', 'candidate_execution_had_already_completed'):
        need(value[flag] is True, 'Post-candidate inspection evidence missing: ' + flag)
    for flag in ('inspection_results_supplied_to_native', 'original_prepare_called',
                 'production_activation', 'whole_chain_native'):
        need(value[flag] is False, 'Post-candidate inspection crossed its observation boundary')
    need(tuple(row['case'] for row in value['cases']) == CASES, 'Candidate inspection case roster differs')
    domain = bytes.fromhex(common['clock_domain'])
    for index, (row, actual, expected) in enumerate(zip(value['cases'], native['cases'], original['cases'])):
        observed = directory / ('case-' + str(index).zfill(2))
        source = candidate / ('case-' + str(index).zfill(2))
        need(load(observed / 'result.json') == row and row['status'] == 0 and row['native_calls'] == 0
             and row['candidate_sqlite'] == identity(source / 'generation-after.sqlite')
             and row['candidate_result'] == identity(source / 'result.json'),
             'Post-candidate original observation is not bound to the actual retained database/result')
        for flag in ('complete_original_history_accepted', 'native_committed_head_matches',
                     'actual_public_checkpoint_matches', 'candidate_evidence_unchanged'):
            need(row[flag] is True, 'Actual candidate complete-history verification missing: ' + flag)
        need(row['checkpoint'] == actual['authenticated_checkpoint']
             and row['id'] == actual['id'] == expected['id']
             and row['journal_delta'] == actual['journal_delta'] == expected['journal_delta'],
             'Candidate native checkpoint, invocation identity or Prepare/Replay differs from original')
        need(body_fields(observed, row) == expected['fields'] and row['body'] == expected['body'],
             'The complete nine public readback fields differ from independent original V3')
        need(actual['before_count'] == expected['before_count']
             and actual['after_count'] == expected['after_count'], 'Candidate/original invocation heads differ')
        if DELTAS[index]:
            left, right = bytes.fromhex(actual['event']), bytes.fromhex(expected['event'])
            need(len(left) == len(right) == 866 and left[177:209] == right[177:209] == domain
                 and left[:209] + left[217:] == right[:209] + right[217:],
                 'Complete Prepare event differs beyond its separately observed actual clock nanoseconds')
            for event in (left, right):
                need(common['winner_ns'] <= le(event, 209) <= common['original_business_deadline_ns'],
                     'Actual committed clock escaped the unchanged original statement deadline')
        else:
            need(actual['event'] is None and expected['event'] is None,
                 'Candidate/original Replay emitted a new event')


def validate_observations(output, result):
    output = Path(output)
    need(set(result['native']) == set(result['candidate_inspections']) == set(result['builds']) == {'selfhost', 'direct'},
         'Complete actual backend roster required')
    common = load(output / 'inputs/inputs.json')
    need(common['schema'] == 'trnm.generation-native-mutation-normal-inputs.v29'
         and common['status'] == 'INPUTS_READY' and common['initial_data_only'] is True
         and common['native_oracle_result'] is False, 'Common inputs are not independent initial fixtures')
    need(type(common['files']) is dict and set(common['files']) == {
        'configuration.borsh', 'statement-0.borsh', 'statement-1.borsh',
        'statement-0.typed', 'statement-1.typed', 'initial-generation.sqlite',
        'initial-node.sqlite/native.sqlite', 'initial-node.sqlite/owner.lock'},
        'The complete common initial fixture file roster differs')
    for name, expected in common['files'].items():
        common_input_artifact(output / 'inputs', name, expected)
    original = result['original']
    need(load(output / 'original/result.json') == original, 'Separate original result changed')
    original_counts = validate_original(output / 'original', original)
    native_counts = []
    for backend in ('selfhost', 'direct'):
        native, inspected = result['native'][backend], result['candidate_inspections'][backend]
        need(load(output / backend / 'result.json') == native
             and load(output / (backend + '-inspection/result.json')) == inspected,
             'Retained actual native/inspection result differs')
        native_counts.append(validate_native(output / backend, native, result['builds'][backend]['image']))
        need(witness_point(native['cases'][0]['actual_witness_before']).hex() == common['initial_checkpoint'],
             'Candidate bootstrap differs from the independent initial fixture')
        validate_inspection(output / (backend + '-inspection'), output / backend,
                            inspected, native, original, common)
    sums = {key: sum(row[key] for row in native_counts) for key in native_counts[0]}
    return {'actual_native_constructor_calls': sums['native_constructor_calls'],
        'actual_native_prepare_calls': sums['native_prepare_calls'],
        'actual_native_close_calls': sums['native_close_calls'],
        'actual_native_public_checkpoint_calls': sums['public_checkpoint_calls'],
        'actual_native_private_checkpoint_calls': sums['private_checkpoint_calls'],
        'actual_native_physical_checkpoint_reads': sums['public_checkpoint_calls'] + sums['private_checkpoint_calls'],
        'actual_native_new_durable_successors': sums['new_durable_successors'],
        'actual_native_replays': sums['replays'], 'actual_native_node_callbacks': sums['actual_node_calls'],
        'actual_native_witness_exchanges': sums['actual_witness_exchanges'],
        'actual_native_crypto_calls': sums['native_crypto_calls'], 'actual_native_physical_calls': sums['physical_calls'],
        'actual_native_physical_clock_reads': sums['physical_clock_reads'],
        'actual_native_coordinator_steps': sums['actual_coordinator_steps'],
        'actual_native_descriptor_lifecycles': sums['actual_descriptor_lifecycles'],
        'actual_native_provider_duplicates_released': sums['native_provider_duplicates_released'],
        'actual_native_peer_eof_closes': sums['native_peer_eof_closes'],
        'actual_native_v16_calls': sums['native_v16_calls'],
        'actual_native_v23_calls': sums['native_v23_calls'],
        'actual_native_terminal_calls': sums['native_terminal_calls'],
        'host_physical_callback_functions': 0,
        'actual_original_v3_constructor_calls': original_counts['original_v3_constructor_calls'],
        'actual_original_v3_prepare_calls': original_counts['original_v3_prepare_calls'],
        'actual_original_new_durable_successors': original_counts['new_durable_successors'],
        'actual_original_replays': original_counts['replays'],
        'actual_original_runtime_clock_calls': original_counts['actual_runtime_clock_calls'],
        'actual_original_witness_exchanges': original_counts['actual_witness_exchanges'],
        'actual_original_pre_stop_current_exchanges': original_counts['independent_pre_stop_current_exchanges'],
        'actual_original_candidate_history_inspections': sums['original_candidate_history_inspections'],
        'complete_original_public_fields_compared': sums['native_prepare_calls'] * len(FIELDS),
        'complete_normal_event_payload_comparisons': sums['new_durable_successors']}


def validate_factory_ownership(output, result):
    output = Path(output)
    need(set(result['factory_ownership']) == set(result['builds']) == {'selfhost', 'direct'},
         'Both actual native factory ownership profiles are required')
    roster = [('reserved_nonzero', 199, True, 1),
              ('invalid_fd', (1 << 32) | 22, True, 0),
              ('closed_fd', (1 << 32) | 9, True, 0),
              ('malformed_gc18', 100, False, 0)]
    for backend in ('selfhost', 'direct'):
        directory = output / (backend + '-factory-ownership')
        value = result['factory_ownership'][backend]
        need(load(directory / 'result.json') == value
             and value['schema'] == 'trnm.generation-native-mutation-factory-ownership.v29'
             and value['status'] == 'FACTORY_OWNERSHIP_PASS'
             and value['image'] == result['builds'][backend]['image'],
             'Actual independent factory ownership result differs')
        image_capture(directory, result['builds'][backend]['image'])
        for field, count in (('native_constructor_calls', 4), ('retained_signer_cases', 3),
                             ('consumed_signer_cases', 1), ('host_physical_callback_functions', 0)):
            need(type(value[field]) is int and value[field] == count, 'Factory ownership census differs: ' + field)
        need(value['native_physical_provider'] is True and value['all_initial_inputs_unchanged'] is True,
             'The actual factory boundary or independent fixture identity differs')
        for flag in ('original_oracle_executed', 'all_factory_error_domains_qualified',
                     'complete_normal_profile_included', 'normal_profile_census_changed',
                     'production_activation', 'whole_chain_native'):
            need(value[flag] is False, 'Factory ownership profile overstates scope: ' + flag)
        need(len(value['cases']) == 4, 'Actual factory ownership roster differs')
        for index, (name, status, retained, reserved) in enumerate(roster):
            case = directory / ('case-' + str(index).zfill(2))
            row = value['cases'][index]
            need(load(case / 'result.json') == row and row['case'] == name
                 and type(row['status']) is int and row['status'] == row['expected_status'] == status
                 and row['has_owner'] is False and row['pass'] is True
                 and row['native_calls'] == 1 and row['host_physical_callback_functions'] == 0,
                 'Actual bounded factory rejection status or result changed')
            need(row['caller_flags_unchanged'] is True and row['caller_retains_signer'] is retained
                 and row['consumed_key_accessed_after'] is False
                 and row['signer_allocated_by_same_image'] is True
                 and row['constructor_consumption_contract'] is (not retained)
                 and row['fd_alias_counts'] == [1, 1, 0]
                 and row['peer_eof_after_caller_drop'] is True and row['input_unchanged'] is True
                 and row['native_audit_empty'] is True,
                 'Actual signer/caller descriptor ownership differs')
            need(row['retained_kind'] == (2 if retained else None)
                 and row['caller_signer_drop_status'] == (0 if retained else None),
                 'The fixture did not exclusively query/drop a retained live native signer')
            descriptor = descriptor_lifecycle(case, factory=True)
            returned = load(case / 'raw-return.json')
            expected_fd = -1 if name == 'invalid_fd' else descriptor['caller_fd']
            if name == 'closed_fd':
                probe = returned['closed_fd_probe']
                need(isinstance(probe, dict) and type(probe['fd']) is int and probe['fd'] >= 256,
                     'Missing actual closed positive descriptor probe')
                expected_fd = probe['fd']
                need(probe == {'fd': expected_fd, 'dup_cloexec_minimum': 256,
                    'fixture_duplicate_close_status': 0, 'f_getfd_after_close': -1,
                    'errno_after_close': 9, 'created_and_closed_before_native_call': True},
                    'The actual EBADF input was not closed and independently checked before the call')
            else:
                need(returned['closed_fd_probe'] is None, 'Unexpected descriptor probe for another refusal')
            before = (case / 'input-before.raw').read_bytes()
            after = (case / 'input-after.raw').read_bytes()
            need(before == after == b'GC18' and returned['case'] == name
                 and returned['status'] == status and returned['has_owner'] is False
                 and returned['input_before'] == raw_identity(before)
                 and returned['input_after'] == raw_identity(after) and returned['audit_problem'] is None
                 and returned['caller_fd'] == descriptor['caller_fd']
                 and returned['fd_argument'] == expected_fd
                 and returned['reserved_argument'] == reserved
                 and type(returned['caller_flags_before']) is int and returned['caller_flags_before'] >= 0
                 and returned['caller_flags_before'] == returned['caller_flags_after'],
                 'Raw factory inputs, returns or independently retained caller flags differ')
            need(load(case / 'signer-disposition.json') == {
                'caller_retains_signer': retained, 'retained_kind': 2 if retained else None,
                'caller_signer_drop_status': 0 if retained else None,
                'consumed_key_accessed_after': False, 'constructor_consumption_contract': not retained,
                'signer_allocated_by_same_image': True, 'unexpected_owner_close': None,
                'owner_still_live': False}, 'Actual native key lifetime evidence differs')
            need(audits(case) == [] and load(case / 'flow.json') == [],
                 'A rejected factory performed unreported business or Witness work')
    return {'actual_native_factory_constructor_calls': 8,
            'actual_retained_signer_rejections': 6, 'actual_consumed_signer_rejections': 2,
            'actual_factory_descriptor_lifecycles': 8, 'actual_factory_peer_eof_closes': 8,
            'host_physical_callback_functions': 0, 'normal_profile_census_changed': False,
            'all_factory_error_domains_qualified': False}
