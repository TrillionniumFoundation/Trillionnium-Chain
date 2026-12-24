"""Read six real mutation failures from native audits and original observations.

No producer, native code, Rust oracle, or physical callback is invoked here.
Actual peer bytes and durable state remain distinct from native audit evidence.
"""
import json
import struct
from pathlib import Path

from hia.platform.generation_native_mutation_v29.binding import need
from hia.platform.generation_native_mutation_v29 import observations as normal

CASES = ('constructor_checkpoint_mismatch', 'current_eof', 'clock_failure_retry',
         'transaction_head_change', 'advance_before_commit', 'advance_after_commit')
CALLS = ((), ('primary', 'followup'), ('primary', 'retry'),
         ('setup', 'primary', 'followup'), ('primary', 'followup'),
         ('primary', 'followup', 'cold-replay'))
REQUESTS = (1, 2, 4, 4, 4, 5)
FINAL_COUNTS = (0, 0, 1, 2, 1, 1)
LIVE_OWNERS = (0, 1, 1, 1, 1, 2)
SUCCESS_CALLS = {'setup', 'retry', 'cold-replay'}
EOF_CODE = 2301
CONSTRUCTOR_ERROR = 'GENERATION_RECOVERY_ROLLBACK_OR_UNWITNESSED'
PRIMARY_ERRORS = (None, 'NATIVE_BUDGET_OWNER: PQ_WITNESS_EOF',
    'NATIVE_BUDGET_OWNER: EXPLICIT_MUTATION_CLOCK_FAILURE',
    'GENERATION_RECOVERY_TRANSACTION_HEAD', 'NATIVE_BUDGET_OWNER: PQ_WITNESS_EOF',
    'NATIVE_BUDGET_OWNER: PQ_WITNESS_EOF')


def exact(actual, expected, reason):
    need(json.dumps(actual, sort_keys=True, separators=(',', ':'), allow_nan=False)
         == json.dumps(expected, sort_keys=True, separators=(',', ':'), allow_nan=False), reason)


def raw(path):
    need(path.is_absolute() and path.is_file() and not path.is_symlink()
         and path.resolve(strict=True) == path, 'Missing canonical retained bytes: ' + str(path))
    return path.read_bytes()


def load(path):
    return json.loads(raw(path))


def count_words(values):
    result = {'v16': 0, 'v23': 0, 'terminal': 0, 'physical': 0, 'crypto': 0}
    for value in values:
        for key in result:
            result[key] += value[key]
    return result


def failed_eof_exchange(stages, effects, operation, retained_checkpoint):
    """Full request then EOF, with a previously verified V16 checkpoint cache."""
    wanted = []
    for action in [1, 1, 2, 3, 1, 4]:
        wanted += [10, 11, 20]
        if action == 4:
            wanted += [230, 231]
        wanted += [21]
    wanted += [10, 11, 30, 250, 251]
    exact([event for event, _, _ in stages], wanted, 'Incomplete or reordered failed native request')
    request = stages[0][1]
    need(len(request) == 168 and request[:4] == b'WRQ1'
         and int.from_bytes(request[4:8], 'little') == operation and request[8:24] == bytes(16),
         'Failed request changed its operation or original None deadline')
    phases = [state for event, _, state in stages if event == 11]
    exact([normal.le(state, 0) for state in phases], [1, 2, 3, 4, 5, 6, 0], 'Failed V16 phases differ')
    exact([normal.le(state, 8) for event, _, state in stages
           if event == 20 and normal.le(state, 8) in (3, 5)], [3],
          'EOF entered verification or omitted native signing')
    pending, observed = None, []
    for event, packet, state in stages:
        if event == 20:
            need(pending is None, 'Overlapping actual native error effects')
            pending = (normal.le(state, 8), packet, state)
        elif event == 21:
            need(pending is not None and pending[0] == normal.le(state, 8)
                 and pending[2] == state, 'Unpaired error effect or altered borrowed state')
            action, sent, _ = pending
            pending = None
            if action in (1, 2, 4):
                observed.append((action, sent, packet))
    need(pending is None and len(observed) == len(effects) == 5, 'Missing direct native error effect')
    exact([effect['action'] for effect in effects], [1, 1, 2, 1, 4], 'EOF physical order differs')
    clocks = []
    for effect, (action, sent, received) in zip(effects, observed):
        need(effect['provider'] == 'native-linux-v26' and effect['read_only_audit'] is True
             and effect['host_callback'] is False, 'A host physical callback replaced native I/O')
        need(not {'syscalls', 'start_ns', 'end_ns', 'elapsed_ns', 'real_instant_epoch'}.intersection(effect),
             'Native bytes were relabelled as invented host syscall/timing observations')
        exact([effect['action'], effect['request']], [action, sent.hex()], 'Native effect input differs')
        if action == 4:
            need(received == b'' and effect['response'] == '' and effect['v16_effect_response'] == '',
                 'EOF must retain an empty physical prefix and publish no V16 response')
        else:
            exact(effect['response'], received.hex(), 'Native local effect bytes differ')
        if action == 1:
            need(sent == b'' and len(received) == 8, 'Incomplete native clock')
            clocks.append(normal.le(received, 0))
        if action == 2:
            need(sent == b'' and len(received) == 32 and any(received), 'Incomplete native entropy')
    until = clocks[0] + 250_000_000
    need(len(clocks) == 3 and clocks == sorted(clocks) and clocks[-1] < until < 1 << 64,
         'Failed physical call changed the immutable original 250 ms budget')
    transport = effects[-1]
    descriptor = transport['typed']
    exact({k: descriptor[k] for k in ('kind', 'phase', 'errno', 'sent_bytes', 'received_bytes')},
          {'kind': 2, 'phase': 2, 'errno': 0, 'sent_bytes': 3554, 'received_bytes': 0},
          'Real EOF classification or progress differs')
    exact(sorted(descriptor), sorted(['kind', 'phase', 'errno', 'sent_bytes', 'received_bytes', 'observed_ns']),
          'Unexpected typed result fields')
    need(all(type(v) is int for v in descriptor.values()) and transport['typed_callback'] is True
         and clocks[-1] <= descriptor['observed_ns'] < until, 'Actual EOF escaped its native deadline')
    exact(transport['error'], descriptor, 'Typed error differs')
    wire = bytes.fromhex(transport['request'])
    need(len(wire) == 3562 and normal.le(wire, 0) == until and wire[8:13] == b'PWR1' + bytes([operation])
         and wire[221:253] == bytes.fromhex(effects[2]['response']),
         'Failed signed wire lost its actual deadline/challenge')
    if operation == 1:
        need(request[24:] == bytes(144) and wire[77:221] == bytes(144), 'Current contained CAS fields')
    else:
        need(wire[77:221] == request[24:] and request[24:96] == retained_checkpoint,
             'Failed Advance did not bind its authenticated predecessor')
    decision = struct.pack('<10Q', EOF_CODE, 1, operation - 1, 0, 2, 0, 2, 3554, 0, 0)
    physical_input = struct.pack('<8s11Q', b'WPR23V1\0', operation, 0, 1, until,
        descriptor['observed_ns'], 2, 2, 0, 3554, 0, 0)
    typed = [x for x in stages if x[0] in (230, 231)]
    need(len(typed) == 2 and typed[0][1] == typed[1][1] == physical_input
         and typed[0][2] == bytes(3561) and typed[1][2] == decision + bytes(3481),
         'Complete native typed error bytes differ')
    final = phases[-1]
    need(normal.le(final, 24) == 0 and normal.le(final, 32) == 114 and normal.le(final, 40) == 1
         and normal.le(final, 56) == 1 and normal.le(final, 80) == 1
         and final[256:328] == retained_checkpoint,
         'EOF published output, lost transport entry, or changed its verified cache')
    terminal_input = struct.pack('<8s7Q', b'WFT25V1\0', operation, 0, 0, 1, 1, 114, 1)
    terminal_input += decision + bytes(72) + EOF_CODE.to_bytes(8, 'little')
    terminal_output = struct.pack('<4Q', EOF_CODE, 1, operation - 1, 114) + decision + bytes(80)
    terminal = [x for x in stages if x[0] in (250, 251)]
    need(terminal[0][1] == terminal[1][1] == terminal_input and terminal[0][2] == bytes(192)
         and terminal[1][2] == terminal_output,
         'Terminal status, unavailable flag, CAS reconciliation or publication differs')
    return {'v16': 7, 'v23': 1, 'terminal': 1, 'physical': 5, 'crypto': 1}


def protocols(directory, captured, wanted, retained_checkpoint):
    runs = normal.witness_runs(captured)
    effects = load(directory / 'physical.json')
    need(len(runs) == len(wanted), 'Unexpected native Witness request count')
    cursor, counts, transports = 0, [], []
    for run, (operation, failed) in zip(runs, wanted):
        size = 5 if failed or operation == 2 else 6
        subset = effects[cursor:cursor + size]
        cursor += size
        if failed:
            counts.append(failed_eof_exchange(run, subset, operation, retained_checkpoint))
        else:
            counts.append(normal.native_exchange(run, subset, operation))
            final = [s for event, _, s in run if event == 11][-1]
            retained_checkpoint = final[256:328]
        transports.append(subset[4])
    need(cursor == len(effects), 'Unaccounted native physical effect')
    return count_words(counts), transports, retained_checkpoint


def coordinator(captured, phases, status, fenced, *, constructor=False):
    rows = [(row, packet, state) for row, packet, state in captured if row['event'] in (70, 71)]
    expected = [(phase, 1 if phase in (1, 4, 6) else 2 if phase in (2, 5) else 3, 198)
                for phase in phases] + [(0, 0, status)]
    exact([row['event'] for row, _, _ in rows], [70, 71] * len(expected), 'Coordinator pairs differ')
    exact([(row['phase'], row['action'], row['status']) for row, _, _ in rows[1::2]],
          expected, 'Actual before/Current/action/after/Advance/final order differs')
    for i in range(0, len(rows), 2):
        need(rows[i][1] == rows[i + 1][1], 'Coordinator changed its read-only input packet')
        if i:
            need(rows[i][2] == rows[i - 1][2], 'External effect altered private coordinator state')
        row, _, state = rows[i + 1]
        final = i + 2 == len(rows)
        need(normal.le(state, 40) == (fenced if final else 0)
             and row['publication_bytes'] == (72 if final and status == 0 and not constructor else 0),
             'Coordinator quarantine or success publication differs')
    return len(expected), rows[-1][2]


def rejected_descriptors(directory, status):
    value = load(directory / 'descriptors.json')
    exact(value['schema'], 'trnm.generation-native-mutation-rejected-descriptors.v29.2',
          'Rejected owner descriptor schema differs')
    need(value['readonly_procfs_fstat'] is True and value['inside_request_timing'] is False
         and value['intermediate_duplicate_count_observed'] is False and value['factory_status'] == status,
         'Return-time descriptors were replaced with an invented mid-call observation')
    for key in ('caller_fd', 'socket_device', 'socket_inode'):
        need(type(value[key]) is int and value[key] >= (0 if key == 'caller_fd' else 1),
             'Missing actual rejected socket identity')
    fd = value['caller_fd']
    expected = [{'phase': 'before_constructor', 'fds': [fd], 'count': 1},
                {'phase': 'after_constructor', 'fds': [fd], 'count': 1},
                {'phase': 'after_caller_drop', 'fds': [], 'count': 0}]
    exact(value['stages'], expected, 'Rejected adopted constructor retained a descriptor alias')
    for stage in expected:
        exact(load(directory / ('descriptors.' + stage['phase'] + '.json')), stage,
              'Rejected descriptor sidecar differs')
    need(not (directory / 'close.json').exists(), 'A null owner was falsely reported as closed')
    return value


def peer_observations(directory, index, *, candidate, transports=None):
    rows = load(directory / 'peer-transcript.json')
    transcript = load(directory / 'witness-transcript.json')
    result = load(directory / 'peer-result.json')
    exact(result, {'received': REQUESTS[index], 'recorded': REQUESTS[index],
        'worker_requests': REQUESTS[index], 'fault_still_armed': False, 'join_error': None},
        'Actual independent peer request census differs')
    need(len(rows) == len(transcript) == REQUESTS[index], 'Missing actual Unix transcript')
    ops = ((1,), (1, 1), (1, 1, 1, 2), (1, 1, 2, 1), (1, 1, 2, 1), (1, 1, 2, 1, 1))[index]
    fault_at = {1: 1, 3: 3, 4: 2, 5: 2}.get(index)
    for ordinal, (row, client, operation) in enumerate(zip(rows, transcript, ops)):
        case = directory / ('peer-' + str(ordinal).zfill(3))
        exact(load(case / 'outcome-before-send.json'), row, 'Peer outcome differs from its raw sidecar')
        request = raw(case / 'request.raw')
        fault = CASES[index] if ordinal == fault_at else None
        skipped = fault in ('current_eof', 'advance_before_commit')
        sent = fault not in ('current_eof', 'advance_before_commit', 'advance_after_commit')
        exact({key: row[key] for key in ('index', 'operation', 'request', 'request_identity', 'fault',
              'durable_service_called', 'reply_sent', 'actual_unix_stream', 'client_budget_ns',
              'peer_supervision_seconds', 'host_physical_callback_functions')},
            {'index': ordinal, 'operation': operation, 'request': request.hex(),
             'request_identity': normal.raw_identity(request), 'fault': fault,
             'durable_service_called': not skipped, 'reply_sent': sent, 'actual_unix_stream': True,
             'client_budget_ns': 250_000_000, 'peer_supervision_seconds': 5,
             'host_physical_callback_functions': 0}, 'Actual peer failure disposition differs')
        need(len(request) == 3554 and request[:5] == b'PWR1' + bytes([operation])
             and any(request[213:245]), 'The actual peer received a different signed operation')
        before, after = load(case / 'witness-before.json'), load(case / 'witness-after.json')
        exact([row['witness_before'], row['witness_after']], [before, after], 'Peer durable state differs')
        if ordinal:
            exact(before, rows[ordinal - 1]['witness_after'], 'Authority changed between fixed requests')
        prior, next_point = normal.witness_point(before), normal.witness_point(after)
        if operation == 1 or skipped:
            exact(before, after, 'Current or skipped CAS changed the durable authority')
        else:
            need(request[69:141] == prior and request[141:213] == next_point
                 and after['sequence'] == before['sequence'] + 1
                 and after['previous_sequence'] == before['sequence']
                 and after['previous_root'] == before['root'], 'Actual authority CAS predecessor/successor differs')
        if operation == 1:
            need(request[69:213] == bytes(144), 'Current carried CAS state')
        else:
            need(request[69:141] == prior
                 and int.from_bytes(request[141:149], 'big') == before['sequence'] + 1,
                 'Advance request is not the next actual durable successor')
        if skipped:
            need(row['reply'] is None and not (case / 'signed-reply.raw').exists(),
                 'Uncalled authority was assigned a fabricated signed response')
        else:
            reply = raw(case / 'signed-reply.raw')
            need(len(reply) == 3481 and reply[:4] == b'PWS1' and reply[4:68] == request[5:69]
                 and reply[68:140] == next_point and reply[140:172] == request[213:245],
                 'Actual service reply is not bound to its context, head and challenge')
            exact([row['reply'], row['reply_identity']], [reply.hex(), normal.raw_identity(reply)],
                  'The retained real signed reply differs')
        if sent:
            exact(load(case / 'send.json'), {'error': None, 'bytes': 3481}, 'Actual peer write failed')
        else:
            need(not (case / 'send.json').exists(), 'An intentional EOF was assigned a send result')
        exact([client['request'], client['client']], [request.hex(), row['client']],
              'Client and independent peer received different wire bytes')
        if candidate:
            effect = transports[ordinal]
            need(effect['request'][16:] == request.hex() and client['reply'] == effect['response']
                 and client['typed'] == effect['typed'] and client['read_only_native_audit'] is True
                 and client['host_physical_callback'] is False,
                 'Native audit/client/actual peer physical results disagree')
            need(client['caller_flags_before'] == client['caller_flags_after']
                 and type(client['caller_flags_before']) is int, 'Caller descriptor flags changed')
            if sent:
                need(client['reply'] == row['reply'] and 'error' not in client,
                     'A successful actual service reply was not fully consumed')
            else:
                need(client['reply'] == '' and client.get('error') == effect['typed'],
                     'Dropped reply was presented as accepted or lost typed EOF')
        elif sent:
            need(client['reply'] == row['reply'] and 'error' not in client,
                 'Original transport did not consume the genuine service reply')
        else:
            exact(client.get('error'), 'PQ_WITNESS_EOF', 'Original real Unix EOF differs')
        if not candidate:
            need(type(client['seconds']) in (int, float) and 0 <= client['seconds'] < .250,
                 'Original exchange exceeded its unchanged deadline')
        if fault == 'transaction_head_change':
            external = load(case / 'external-writer.json')
            exact(row['external_cancel'], external, 'External conflict actor record differs')
            need(external['public_original_cancel_as_conflict_actor'] is True
                 and external['after_authenticated_current_before_reply'] is True
                 and external['error'] is None and external['before_count'] == 1
                 and external['after_count'] == 2 and external['reason'] == bytes([61] * 32).hex(),
                 'The conflict did not use the real public cancel transition')
            first, second = raw(case / 'external-before.raw'), raw(case / 'external-after.raw')
            a, b = normal.history(first), normal.history(second)
            need(a['sequence'] == 1 and b['sequence'] == 2 and a['rows'] == b['rows'][:-1]
                 and a['context'] == b['context'] and first == raw(directory / 'primary/generation-before.raw')
                 and second == raw(directory / 'primary/generation-after.raw'),
                 'The actual second writer did not cause the retained transaction conflict')
        else:
            need(row['external_cancel'] is None, 'An unrequested external writer was admitted')
    closes = load(directory / 'peer-closes.json')
    expected_connections = 2 if index in (4, 5) else 1
    need(len(closes) == expected_connections, 'Missing actual peer connection completion')
    actual_faults = [c for c in closes if c['peer_closed_for_fault']]
    need(len(actual_faults) == int(index in (1, 4, 5)), 'Unexpected peer-initiated close count')
    for close in closes:
        need(close['peer_eof_after_owner_and_caller_close'] is not close['peer_closed_for_fault'],
             'A peer-initiated failure was relabelled as owner-release EOF')
    return rows


def constructor(directory, history, status, *, physical_calls):
    returned, call = load(directory / 'raw-return.json'), load(directory / 'call.json')
    before, after = raw(directory / 'input-before.raw'), raw(directory / 'input-after.raw')
    need(before == after and before[:4] == b'GC18' and len(before) >= 16,
         'Actual GC18 constructor input changed')
    gcn_size, gwb_size = struct.unpack('<II', before[4:12])
    need(len(before) == 16 + gcn_size + gwb_size and before[12:16] == bytes(4)
         and before[16:20] == b'GCN1' and before[20:152] == history[:132],
         'Constructor did not bind the complete actual generation context')
    flags = returned['caller_flags_before']
    need(type(flags) is int and flags >= 0 and returned['caller_flags_after'] == flags
         and returned['input_before'] == returned['input_after'] == normal.raw_identity(before)
         and returned['audit_problem'] is None and type(returned['status']) is int,
         'Constructor raw ownership/input/flags result differs')
    exact({k: returned[k] for k in ('status', 'has_owner')},
          {'status': status, 'has_owner': status == 0}, 'Constructor status/ownership differs')
    need(call['status'] == status and call['has_owner'] is (status == 0)
         and call['input_unchanged'] is True and call['native_physical_provider'] is True
         and call['host_physical_callback_functions'] == 0, 'Constructor call boundary differs')
    captured = normal.audits(directory)
    checkpoints = [p for row, p, _ in captured if row['event'] == 61]
    snapshots = [p for row, p, _ in captured if row['event'] == 60]
    need(len(checkpoints) == len(snapshots) == 1 and snapshots[0][4096:4096 + len(history)] == history,
         'Constructor omitted its real full-history checkpoint')
    tally, transports, verified = protocols(directory, captured, [(1, False)], None)
    steps, final = coordinator(captured, [1, 2], status, int(status != 0), constructor=True)
    need(final[64:136] == checkpoints[0] and normal.le(final, 312) == 0
         and (verified == checkpoints[0]) is (status == 0),
         'Constructor mismatch was not an actual authenticated remote/local disagreement')
    first = [(row, p, s) for row, p, s in captured if row['event'] == 70][0]
    need(first[1] == before[16:16 + gcn_size], 'Native coordinator received a different local constructor')
    if status:
        rejected_descriptors(directory, status)
        rejection = load(directory / 'rejection.json')
        exact(rejection['raw'], returned, 'Rejected constructor receipt differs')
    else:
        normal.descriptor_lifecycle(directory)
        close = load(directory / 'close.json')
        exact(close, {'status': 0, 'consumed': True, 'caller_flags_before': flags,
            'caller_flags_after_native_close': flags, 'physical_calls': physical_calls,
            'native_physical_provider': True, 'host_physical_callback_functions': 0,
            'read_only_descriptor_census': True, 'reentrant_release_callback_qualified': False},
            'Consuming owner close/physical census/descriptor flags differs')
    return {'protocol': tally, 'transports': transports, 'coordinator': steps,
            'private_checkpoints': 1, 'verified': verified, 'checkpoint': checkpoints[0]}


def call_spec(index, label):
    if label == 'followup':
        return 109, 1, int(index in (1, 4, 5)), [], [], [], 0
    if label in ('setup', 'retry'):
        return 0, 0, 0, [1, 2, 3], [(1, False), (2, False)], [1, 2, 3, 4, 5, 6], 1
    if label == 'cold-replay':
        return 0, 0, 0, [3], [(1, False)], [1, 2, 3, 4], 0
    if index == 1:
        return 110, 1, 1, [], [(1, True)], [1, 2], 0
    if index == 2:
        return 110, 0, 0, [1], [(1, False)], [1, 2, 3, 4], 0
    if index == 3:
        return 121, 1, 0, [], [(1, False)], [1, 2, 3, 4], 1
    return 110, 1, 1, [1, 2, 3], [(1, False), (2, True)], [1, 2, 3, 4, 5], 1


def native_call(directory, value, index, label, cached, previous_state, common, inputs):
    status, fenced, unavailable, actions, exchanges, phases, delta = call_spec(index, label)
    returned = load(directory / 'raw-return.json')
    exact(load(directory / 'result.json'), value, 'Native call differs from its retained case')
    for key, expected in [('status', status), ('abi_high_word', 0), ('fenced', fenced),
                          ('unavailable', unavailable), ('actual_node_calls', len(actions))]:
        need(type(value[key]) is int and value[key] == expected
             and (key == 'abi_high_word' or returned[key] == expected),
             'Native failure raw result differs: ' + key)
    need(returned['audit_problem'] is None and value['case'] == label and value['candidate'] is True
         and value['native_physical_provider'] is True and value['read_only_native_audit'] is True
         and value['host_physical_callback_functions'] == 0 and value['original_oracle_executed'] is False
         and value['oracle_result_supplied_to_native'] is False, 'Native failure crossed its observer boundary')
    before_raw, after_raw = raw(directory / 'generation-before.raw'), raw(directory / 'generation-after.raw')
    before, after = normal.history(before_raw), normal.history(after_raw)
    need(after['sequence'] == before['sequence'] + delta and before['context'] == after['context']
         and before['rows'] == after['rows'][:len(before['rows'])]
         and value['before_count'] == before['sequence'] and value['after_count'] == after['sequence'],
         'Actual local failure history append/prefix differs')
    exact(value['history_unchanged'], before_raw == after_raw, 'History change receipt differs')
    packet = raw(directory / 'input-before.raw')
    statement_index = 1 if index == 3 and label != 'setup' else 0
    typed = raw(inputs / ('statement-' + str(statement_index) + '.typed'))
    need(raw(directory / 'input-after.raw') == packet and packet[:8] == b'GP12\x01\0\0\0'
         and packet[8:140] == before['context'] and packet[140:144] == bytes(4)
         and packet[144:752] == typed and len(packet) == 756 + int.from_bytes(packet[752:756], 'little'),
         'Actual GP12 request does not bind the complete fixed input')
    output = raw(directory / 'output.raw')
    need(len(output) == 104 and output[72:] == bytes([0xa5]) * 32
         and returned['input_before'] == returned['input_after'] == normal.raw_identity(packet)
         and returned['output'] == normal.raw_identity(output), 'Actual input/output guard identity differs')
    if status:
        need(output == bytes([0xa5]) * 104, 'Failed mutation published a success result')
    else:
        need(normal.le(output, 32) == after['sequence'] and output[40:72] == after['root'],
             'Successful retry/Replay did not publish the actual committed head')
    need(value['input_unchanged'] is True and value['output_guard_unchanged'] is True
         and value['whole_output_unchanged'] is bool(status)
         and value['writer_reacquired_with_zero_busy_timeout'] is True and value['sqlite_descriptors_after'] == []
         and type(value['caller_flags_before']) is int and value['caller_flags_before'] >= 0
         and value['caller_flags_after'] == value['caller_flags_before'], 'Native release/guard invariant differs')
    witness_before, witness_after = load(directory / 'witness-before.json'), load(directory / 'witness-after.json')
    exact([value['witness_before'], value['witness_after']], [witness_before, witness_after],
          'Actual mutation Witness snapshots differ')
    exact(value['witness_unchanged'], witness_before == witness_after, 'Witness change receipt differs')
    advanced = label in ('setup', 'retry') or index == 5 and label == 'primary'
    if advanced:
        need(witness_after['sequence'] == witness_before['sequence'] + 1
             and witness_after['previous_sequence'] == witness_before['sequence']
             and witness_after['previous_root'] == witness_before['root'], 'Accepted CAS predecessor differs')
    else:
        exact(witness_before, witness_after, 'A noncommitting error/Replay advanced the Witness')
    captured = normal.audits(directory)
    exact(value['audit_events'], [row['event'] for row, _, _ in captured], 'Native audit roster differs')
    tally, transports, cache_after = protocols(directory, captured, exchanges, cached)
    exact(value['physical_actions'], [row['action'] for row in load(directory / 'physical.json')],
          'Actual physical census differs')
    exact(value['last_observed_authenticated_checkpoint'], cache_after.hex(), 'Authenticated cache differs')
    exact(value['authenticated_checkpoint_observed_in_this_call'], bool(exchanges), 'Invented cached observation')
    step_count, final = coordinator(captured, phases, status, fenced)
    coord_before = [item for item in captured if item[0]['event'] == 70]
    need(coord_before[0][2] == previous_state and coord_before[0][1] == packet,
         'Actual owner coordinator state/request differs from the preceding operation')
    if label != 'followup':
        need(final[64:136] == normal.witness_point(witness_before), 'Coordinator initial checkpoint differs')
        expected_action = 110 if index == 2 and label == 'primary' else 121 if index == 3 and label == 'primary' else 0
        need(normal.le(final, 304) == expected_action
             and normal.le(final, 312) == (EOF_CODE if any(f for _, f in exchanges) else 0),
             'Coordinator lost the actual transaction/callback/Witness error')
    point = bytes.fromhex(value['checkpoint'])
    need(len(point) == 72 and int.from_bytes(point[:8], 'big') == after['sequence'] + 1,
         'Public checkpoint sequence differs from full local history')
    normal.public_checkpoint(directory / 'public-checkpoint', point)
    checkpoints = [packet for row, packet, _ in captured if row['event'] == 61]
    snapshots = [packet for row, packet, _ in captured if row['event'] == 60]
    expected_histories = [] if label == 'followup' else [before_raw]
    expected_points = [] if label == 'followup' else [normal.witness_point(witness_before)]
    if len(phases) >= 4:
        expected_histories.append(after_raw)
        expected_points.append(point)
        need(final[136:208] == point, 'Coordinator did not retain its actual after-read checkpoint')
    if len(phases) == 6:
        expected_histories.append(after_raw)
        expected_points.append(point)
    exact([p.hex() for p in checkpoints], [p.hex() for p in expected_points],
          'Actual before/after/final checkpoints differ')
    need(len(snapshots) == len(expected_histories)
         and all(p[4096:4096 + len(h)] == h for p, h in zip(snapshots, expected_histories)),
         'Full native physical history observations differ')
    node = load(directory / 'node.json')
    exact([item['action'] for item in node['calls']], actions, 'Actual Node callback order differs')
    exact(value['actual_node_actions'], actions, 'Native callback census differs')
    need(len(node['observations']) == len(actions), 'Missing actual Node callback output')
    if index == 2 and label == 'primary':
        debug_error = 'Owner("EXPLICIT_MUTATION_CLOCK_FAILURE")'
        exact(node['errors'], [debug_error], 'The explicit runtime error was not actually returned')
        need(len(node['calls']) == 1 and node['calls'][0]['error'] == debug_error,
             'Actual runtime failure did not travel through the borrowed Node capability')
    else:
        need(node['errors'] == [] and all('error' not in row for row in node['calls']), 'Unexpected Node error')
    exact(value['actual_node_errors'], node['errors'], 'Callback failure receipt differs')
    if actions == [1, 2, 3]:
        event, clock = after['rows'][-1][2], bytes.fromhex(node['calls'][0]['response'])
        need(len(event) == 866 and len(clock) == 48 and event[177:217] == clock[8:]
             and event[217:786] == raw(inputs / ('statement-' + str(statement_index) + '.borsh'))
             and event[177:209].hex() == common['clock_domain']
             and common['winner_ns'] <= normal.le(event, 209) <= common['original_business_deadline_ns'],
             'Committed event lost the fixed statement or actual Node clock')
    flow = load(directory / 'flow.json')
    exact([v for v in flow if v['kind'] == 'audit'], [
        {'kind': 'audit', 'event': row['event'], 'phase': row['phase'], 'action': row['action'],
         'status': row['status']} for row, _, _ in captured], 'Interleaved native audit flow differs')
    exact([v for v in flow if v['kind'] == 'node'], [{'kind': 'node', 'action': a} for a in actions],
          'Node calls escaped the retained flow')
    exact([v for v in flow if v['kind'] == 'native_physical'], [
        {'kind': 'native_physical', 'action': a, 'source_event': 1021, 'read_only_audit': True}
        for a in value['physical_actions']], 'Physical audit flow differs')
    need(all(v['kind'] in ('audit', 'node', 'native_physical') for v in flow), 'Unknown flow entry')
    reads = [i for i, v in enumerate(flow) if v['kind'] == 'audit' and v['event'] == 61]
    terminals = [i for i, v in enumerate(flow) if v['kind'] == 'audit' and v['event'] == 1251]
    nodes = [i for i, v in enumerate(flow) if v['kind'] == 'node']
    if exchanges:
        need(reads[0] < terminals[0], 'Current preceded the actual local checkpoint')
    if nodes:
        need(terminals[0] < nodes[0] <= nodes[-1] < reads[1], 'Node ran outside Current/after-read order')
    if len(exchanges) == 2:
        need(reads[1] < terminals[1] and (len(reads) == 2 or terminals[1] < reads[2]),
             'Advance/final read escaped mutation order')
    if not status:
        need(final[384:456] == output[:72] and final[208:280] == point,
             'Published result differs from the actual native committed head')
    return {'protocol': tally, 'transports': transports, 'coordinator': step_count,
            'private_checkpoints': len(checkpoints), 'state': final, 'verified': cache_after,
            'node_calls': len(actions), 'history': after_raw}


def validate_native_errors(directory, value, expected_image, common, inputs):
    exact(value['schema'], 'trnm.generation-native-mutation-errors.v29.2', 'Native error schema differs')
    need(value['status'] == 'NATIVE_MUTATION_ERRORS_PASS' and value['candidate'] is True,
         'Actual native error process did not finish')
    exact(value['case_roster'], list(CASES), 'Native error roster differs')
    exact([row['case'] for row in value['cases']], list(CASES), 'Missing native error cases')
    for flag in ('original_oracle_executed', 'oracle_result_supplied_to_native',
                 'all_error_domains_qualified', 'production_activation', 'whole_chain_native'):
        need(value[flag] is False, 'Native errors overstate their scope: ' + flag)
    need(value['native_physical_provider'] is True and value['host_physical_callback_functions'] == 0
         and value['all_initial_inputs_unchanged'] is True, 'Native error boundary differs')
    normal.image_capture(directory, expected_image)
    tallies, coordinator_steps, private_reads, node_calls = [], 0, 0, 0
    for index, case in enumerate(value['cases']):
        path = directory / ('case-' + str(index).zfill(2))
        exact(load(path / 'result.json'), case, 'Native case envelope differs')
        exact([v['directory'] for v in case['calls']], list(CALLS[index]), 'Failure/retry call order differs')
        initial = raw(path / 'generation-initial.raw')
        need(normal.history(initial)['sequence'] == 0, 'Error case did not begin with its fixed empty history')
        call_physical = {c['directory']: len(load(path / c['directory'] / 'physical.json')) for c in case['calls']}
        hot_physical = 6 + sum(n for label, n in call_physical.items() if label != 'cold-replay')
        hot_path = path / 'constructor-hot'
        hot = constructor(hot_path, initial, 111 if index == 0 else 0, physical_calls=hot_physical)
        exact(case['constructor'], load(hot_path / ('rejection.json' if index == 0 else 'raw-return.json')),
              'Constructor envelope differs from its actual raw result')
        need(hot['checkpoint'].hex() == common['initial_checkpoint'], 'Constructor initial history changed')
        tallies.append(hot['protocol']); coordinator_steps += hot['coordinator']; private_reads += 1
        transports, cached, last_history = hot['transports'][:], hot['verified'], initial
        previous = [s for row, _, s in normal.audits(hot_path) if row['event'] == 71][-1]
        for call in case['calls']:
            label = call['directory']
            if label == 'cold-replay':
                cold_path = path / 'constructor-cold'
                cold = constructor(cold_path, last_history, 0, physical_calls=6 + call_physical[label])
                tallies.append(cold['protocol']); coordinator_steps += cold['coordinator']; private_reads += 1
                transports += cold['transports']; cached = cold['verified']
                previous = [s for row, _, s in normal.audits(cold_path) if row['event'] == 71][-1]
                exact(case['cold_constructor'], load(cold_path / 'raw-return.json'), 'Cold result differs')
            observed = native_call(path / label, call['observation'], index, label,
                                   cached, previous, common, inputs)
            need(raw(path / label / 'generation-before.raw') == last_history,
                 'Owner history changed between fixed calls')
            last_history = observed['history']; cached = observed['verified']; previous = observed['state']
            tallies.append(observed['protocol']); coordinator_steps += observed['coordinator']
            private_reads += observed['private_checkpoints']; node_calls += observed['node_calls']
            transports += observed['transports']
        if index == 4:
            cold = constructor(path / 'constructor-cold', last_history, 111, physical_calls=6)
            tallies.append(cold['protocol']); coordinator_steps += cold['coordinator']; private_reads += 1
            transports += cold['transports']
            exact(case['cold_constructor'], load(path / 'constructor-cold/rejection.json'),
                  'Cold rejected constructor result differs')
        elif index != 5:
            need(case['cold_constructor'] is None, 'An unrequested cold constructor was admitted')
        peer = peer_observations(path, index, candidate=True, transports=transports)
        expected_initial = bytearray.fromhex(common['initial_checkpoint'])
        if index == 0:
            expected_initial[8] ^= 1
        need(normal.witness_point(peer[0]['witness_before']) == bytes(expected_initial),
             'Independent authority did not use the fixed valid checkpoint input')
        final = raw(path / 'generation-final.raw')
        need(final == last_history and normal.history(final)['sequence'] == FINAL_COUNTS[index]
             and case['final_count'] == FINAL_COUNTS[index], 'Final failure history differs')
        exact(case['final_witness'], peer[-1]['witness_after'], 'Final authority changed after observed requests')
        exact(case['peer'], load(path / 'peer-result.json'), 'Native peer count differs')
        exact([case['actual_runtime_clock_calls'], case['actual_runtime_clock_failures'], case['unexpected_proof_calls']],
              [int(index >= 2), int(index == 2), 0], 'Runtime/proof-call census differs')
        need(case['external_public_cancel_actor'] is (index == 3)
             and case['cold_owner_reopened'] is (index in (4, 5)) and case['cold_service_reopened'] is False,
             'Error scope exceeds actual actor/owner transitions')
        if index in (1, 3, 4, 5):
            census = load(path / 'followup-peer-census.json')
            need(type(census['before']) is int and census['before'] == census['after'],
                 'Quarantined followup entered the actual peer')
    exact({k: value[k] for k in ('constructor_calls', 'prepare_calls', 'public_checkpoint_calls',
          'actual_witness_requests', 'fixed_client_budget_ns', 'external_public_cancel_actor_cases')},
          {'constructor_calls': 8, 'prepare_calls': 12, 'public_checkpoint_calls': 12,
           'actual_witness_requests': 20, 'fixed_client_budget_ns': 250_000_000,
           'external_public_cancel_actor_cases': 1}, 'Native aggregate scope/census differs')
    answer = count_words(tallies)
    answer.update(coordinator=coordinator_steps, private_checkpoints=private_reads,
                  public_checkpoints=12, node_calls=node_calls, live_descriptors=6, rejected_descriptors=2)
    exact(answer, {'v16': 172, 'v23': 20, 'terminal': 20, 'physical': 115, 'crypto': 37,
                  'coordinator': 72, 'private_checkpoints': 25, 'public_checkpoints': 12,
                  'node_calls': 14, 'live_descriptors': 6, 'rejected_descriptors': 2},
          'Actual six-case native audit census differs')
    return answer


def snapshot_readback(directory, value, source_sqlite, source_raw):
    exact(load(directory / 'result.json'), value, 'Original complete-history observation differs')
    need(value['complete_original_history_accepted'] is True and value['original_public_readback'] is True
         and value['source_unchanged'] is True and value['copy_history_unchanged'] is True
         and value['native_calls'] == 0, 'Read-only original history inspection crossed its boundary')
    need(value['source_sqlite'] == normal.raw_identity(raw(source_sqlite))
         and value['source_raw'] == normal.raw_identity(raw(source_raw))
         and raw(directory / 'generation.raw') == raw(source_raw),
         'Original readback is not bound to the actual retained journal bytes')
    history = normal.history(raw(source_raw))
    point = bytes.fromhex(value['checkpoint'])
    need(len(point) == 72 and int.from_bytes(point[:8], 'big') == history['sequence'] + 1,
         'Original full-history checkpoint has the wrong sequence')
    exact([v['statement_index'] for v in value['records']], [0, 1], 'Incomplete two-record public readback')
    for index, record in enumerate(value['records']):
        need(isinstance(record['id'], str) and len(bytes.fromhex(record['id'])) == 32,
             'Original record invocation identity is missing')
        if record['error'] is None:
            exact(sorted(record['fields']), sorted(normal.FIELDS), 'Incomplete nine public readback fields')
            body = b''.join(bytes.fromhex(record['fields'][key]) for key in normal.FIELDS)
            exact(record['body_file'], 'record-' + str(index) + '.body.raw', 'Readback path escaped its directory')
            need(raw(directory / record['body_file']) == body and record['body'] == body.hex()
                 and record['body_identity'] == normal.raw_identity(body), 'Nine-field public body bytes differ')
        else:
            need(type(record['error']) is str and not {'fields', 'body', 'body_file', 'body_identity'}.intersection(record),
                 'Failed original readback was assigned an invented public body')
    return history


def validate_original_errors(directory, value, common, inputs):
    need(value['schema'] == 'trnm.generation-original-mutation-errors.v29.2'
         and value['status'] == 'ORIGINAL_MUTATION_ERRORS_PASS' and value['candidate'] is False,
         'Independent original error process did not finish')
    exact(value['case_roster'], list(CASES), 'Original error roster differs')
    exact([r['case'] for r in value['cases']], list(CASES), 'Original cases are missing or reordered')
    for flag in ('candidate_artifact_or_result_supplied', 'original_implementation_modified',
                 'all_error_domains_qualified', 'production_activation', 'whole_chain_native'):
        need(value[flag] is False, 'Original error process crossed its boundary: ' + flag)
    need(value['all_initial_inputs_unchanged'] is True, 'Original fixed input changed')
    for index, case in enumerate(value['cases']):
        path = directory / ('case-' + str(index).zfill(2))
        exact(load(path / 'result.json'), case, 'Original case envelope differs')
        exact([c['directory'] for c in case['calls']], list(CALLS[index]), 'Original call order differs')
        ctor = load(path / 'constructor-hot/raw-return.json')
        exact(case['constructor'], ctor, 'Original constructor raw result differs')
        exact([ctor['success'], ctor['error']], [index != 0, CONSTRUCTOR_ERROR if index == 0 else None],
              'Original constructor checkpoint mismatch differs')
        need(ctor['original_public_owner_open'] is True, 'Original public owner was replaced')
        previous = raw(path / 'generation-initial.raw')
        need(normal.history(previous)['sequence'] == 0, 'Original error initial history differs')
        for call in case['calls']:
            label, row = call['directory'], call['observation']
            c = path / label
            exact(load(c / 'result.json'), row, 'Original call observation differs')
            observed = load(c / 'raw-return.json')
            exact(row['raw'], observed, 'Original raw error result differs')
            code, fenced, _, _, exchanges, _, delta = call_spec(index, label)
            error = None if code == 0 else 'GENERATION_RECOVERY_QUARANTINED' if label == 'followup' else PRIMARY_ERRORS[index]
            exact([row['success'], row['error'], row['quarantined'], row['actual_witness_requests']],
                  [code == 0, error, bool(fenced), len(exchanges)], 'Original failure/retry/quarantine result differs')
            exact([observed['success'], observed['error'], observed['quarantined']],
                  [code == 0, error, bool(fenced)], 'Original raw return was relabelled')
            statement = 1 if index == 3 and label != 'setup' else 0
            need(raw(c / 'input-before.raw') == raw(c / 'input-after.raw')
                 == raw(inputs / ('statement-' + str(statement) + '.borsh')),
                 'Original did not receive the same fixed statement')
            before, after = raw(c / 'generation-before.raw'), raw(c / 'generation-after.raw')
            a, b = normal.history(before), normal.history(after)
            need(before == previous and b['sequence'] == a['sequence'] + delta and a['context'] == b['context']
                 and a['rows'] == b['rows'][:len(a['rows'])]
                 and row['before_count'] == a['sequence'] and row['after_count'] == b['sequence'],
                 'Original complete local history transition differs')
            exact(row['history_unchanged'], before == after, 'Original history receipt differs')
            previous = after
            w_before, w_after = load(c / 'witness-before.json'), load(c / 'witness-after.json')
            exact([row['witness_before'], row['witness_after']], [w_before, w_after], 'Original durable Witness differs')
            exact(row['witness_unchanged'], w_before == w_after, 'Original Witness change receipt differs')
            new_prepare = label in ('setup', 'retry') or index in (4, 5) and label == 'primary'
            clocks = row['actual_runtime_clocks']
            need(len(clocks) == int(new_prepare), 'Original runtime clock invocation count differs')
            if new_prepare:
                event = b['rows'][-1][2]
                need(len(event) == 866 and event[177:217].hex() == clocks[0]
                     and event[177:209].hex() == common['clock_domain']
                     and event[217:786] == raw(inputs / ('statement-' + str(statement) + '.borsh'))
                     and common['winner_ns'] <= normal.le(event, 209) <= common['original_business_deadline_ns'],
                     'Original committed event lost the actual runtime clock or statement')
            need(row['original_public_prepare'] is True and row['original_with_recovery_fence_v3'] is True
                 and row['original_node_funding_claim_callbacks_instrumented'] is False,
                 'Original public API was replaced with an instrumented private implementation')
            snapshot_readback(c / 'readback', row['readback'], c / 'generation-after.sqlite', c / 'generation-after.raw')
        if index in (4, 5):
            cold = load(path / 'constructor-cold/raw-return.json')
            exact(case['cold_constructor'], cold, 'Original cold result differs')
            exact([cold['success'], cold['error']], [index == 5, None if index == 5 else CONSTRUCTOR_ERROR],
                  'Original cold recovery/rejection differs')
        else:
            need(case['cold_constructor'] is None, 'Extra original cold constructor')
        peer = peer_observations(path, index, candidate=False)
        initial = bytearray.fromhex(common['initial_checkpoint'])
        if index == 0:
            initial[8] ^= 1
        need(normal.witness_point(peer[0]['witness_before']) == bytes(initial), 'Original authority initial point differs')
        need(raw(path / 'generation-final.raw') == previous and normal.history(previous)['sequence'] == FINAL_COUNTS[index]
             and case['final_count'] == FINAL_COUNTS[index], 'Original final history differs')
        exact(case['final_witness'], peer[-1]['witness_after'], 'Original final authority changed')
        exact([case['actual_runtime_clock_calls'], case['actual_runtime_clock_failures'], case['unexpected_proof_calls']],
              [int(index >= 2), int(index == 2), 0], 'Original runtime/failure census differs')
        snapshot_readback(path / 'final-readback', case['readback'], path / 'generation-final.sqlite',
                          path / 'generation-final.raw')
    exact({k: value[k] for k in ('constructor_calls', 'prepare_calls', 'actual_witness_requests', 'fixed_client_budget_ns')},
          {'constructor_calls': 8, 'prepare_calls': 12, 'actual_witness_requests': 20,
           'fixed_client_budget_ns': 250_000_000}, 'Original operation census differs')
    return {'cases': 6, 'constructors': 8, 'prepares': 12, 'witness_requests': 20,
            'runtime_clock_values': 4, 'runtime_clock_failures': 1}


def compare_complete_history(candidate, original):
    left, right = normal.history(raw(candidate)), normal.history(raw(original))
    need(left['context'] == right['context'] and left['sequence'] == right['sequence']
         and len(left['rows']) == len(right['rows']), 'Candidate/original complete history shape differs')
    for a, b in zip(left['rows'], right['rows']):
        need(a[0] == b[0], 'Candidate/original event sequence differs')
        first, second = a[2], b[2]
        if len(first) == len(second) == 866:
            need(first[:209] + first[217:] == second[:209] + second[217:],
                 'Prepare event differs beyond separately observed actual clock nanoseconds')
        else:
            need(first == second, 'Complete non-Prepare event differs from original')


def compare_public_records(left, right):
    for a, b in zip(left['records'], right['records']):
        exact({k: a[k] for k in ('statement_index', 'id', 'error')},
              {k: b[k] for k in ('statement_index', 'id', 'error')},
              'Independent original record identity/error differs')
        if a['error'] is None:
            exact(a['fields'], b['fields'], 'Complete nine public fields differ from independent original')
            exact(a['body'], b['body'], 'Complete original public readback body differs')


def validate_error_inspection(directory, candidate, value, native, original_directory, original):
    need(value['schema'] == 'trnm.generation-native-mutation-error-inspection.v29.2'
         and value['status'] == 'MUTATION_ERROR_INSPECTION_PASS' and value['native_calls'] == 0
         and value['candidate_result'] == normal.raw_identity(raw(candidate / 'result.json')),
         'Missing independent original error-history inspection')
    for flag in ('candidate_execution_had_already_completed', 'candidate_evidence_unchanged', 'all_initial_inputs_unchanged'):
        need(value[flag] is True, 'Post-native inspection provenance missing: ' + flag)
    for flag in ('inspection_results_supplied_to_native', 'original_prepare_called', 'production_activation', 'whole_chain_native'):
        need(value[flag] is False, 'Error inspection crossed its boundary: ' + flag)
    exact([r['case'] for r in value['cases']], list(CASES), 'Error inspection cases differ')
    snapshots, comparisons = 0, 0
    for index, row in enumerate(value['cases']):
        name = 'case-' + str(index).zfill(2)
        path, source, old = directory / name, candidate / name, original_directory / name
        exact(load(path / 'result.json'), row, 'Inspection case envelope differs')
        need(row['candidate_case'] == normal.raw_identity(raw(source / 'result.json')) and row['native_calls'] == 0,
             'Inspection is not bound to the completed actual case')
        snapshot_readback(path / 'final-readback', row['final_readback'],
                          source / 'generation-final.sqlite', source / 'generation-final.raw')
        compare_public_records(row['final_readback'], original['cases'][index]['readback'])
        compare_complete_history(source / 'generation-final.raw', old / 'generation-final.raw')
        snapshots += 1; comparisons += 2
        exact([c['directory'] for c in row['calls']], list(CALLS[index]), 'Inspection call roster differs')
        native_calls = {c['directory']: c['observation'] for c in native['cases'][index]['calls']}
        original_calls = {c['directory']: c['observation'] for c in original['cases'][index]['calls']}
        for call in row['calls']:
            label = call['directory']; retained = source / label
            need(call['candidate_result'] == normal.raw_identity(raw(retained / 'result.json')),
                 'Inspection call is not bound to its actual outcome')
            snapshot_readback(path / label, call['readback'], retained / 'generation-after.sqlite',
                              retained / 'generation-after.raw')
            compare_public_records(call['readback'], original_calls[label]['readback'])
            compare_complete_history(retained / 'generation-after.raw', old / label / 'generation-after.raw')
            actual = native_calls[label]
            need(call['readback']['checkpoint'] == actual['checkpoint'],
                 'Native complete checkpoint differs from fresh original inspection')
            if actual['status'] == 0:
                statement = 1 if index == 3 and label != 'setup' else 0
                need(raw(retained / 'output.raw')[:32].hex() == call['readback']['records'][statement]['id'],
                     'Native success published a different fixed invocation identity')
            snapshots += 1; comparisons += 2
    need(snapshots == 18 and comparisons == 36, 'Incomplete inspection of the six-case history')
    return snapshots, comparisons


def validate_error_observations(output, result):
    output = Path(output)
    inputs = output / 'inputs'
    common = load(inputs / 'inputs.json')
    need(common['schema'] == 'trnm.generation-native-mutation-normal-inputs.v29'
         and common['status'] == 'INPUTS_READY' and common['initial_data_only'] is True
         and common['native_oracle_result'] is False and len(common['files']) == 8
         and common['original_business_deadline_ns'] - common['winner_ns'] == 600_000_000_000,
         'Fixed common input or unchanged original business deadline differs')
    for name, expected in common['files'].items():
        normal.common_input_artifact(inputs, name, expected)
    errors = result['errors']
    exact(sorted(errors), ['direct', 'original', 'selfhost'], 'Three independent error processes required')
    exact(sorted(result['error_inspections']), ['direct', 'selfhost'], 'Two post-native inspections required')
    original = errors['original']
    exact(load(output / 'original-errors/result.json'), original, 'Original error process result differs')
    original_census = validate_original_errors(output / 'original-errors', original, common, inputs)
    all_native, snapshots, comparisons = [], 0, 0
    for backend in ('selfhost', 'direct'):
        directory = output / (backend + '-errors')
        value = errors[backend]
        exact(load(directory / 'result.json'), value, 'Native error process result differs')
        all_native.append(validate_native_errors(directory, value, result['builds'][backend]['image'], common, inputs))
        inspected = result['error_inspections'][backend]
        observation = output / (backend + '-error-inspection')
        exact(load(observation / 'result.json'), inspected, 'Inspection process result differs')
        n, m = validate_error_inspection(observation, directory, inspected, value,
                                        output / 'original-errors', original)
        snapshots += n; comparisons += m
    return {'native_cases': 12, 'original_cases': original_census['cases'],
        'native_constructors': 16, 'native_prepare_calls': 24,
        'original_constructors': original_census['constructors'], 'original_prepare_calls': original_census['prepares'],
        'native_witness_requests': sum(v['terminal'] for v in all_native),
        'original_witness_requests': original_census['witness_requests'],
        'native_v16_phase_observations': sum(v['v16'] for v in all_native),
        'native_v23_decisions': sum(v['v23'] for v in all_native),
        'native_terminal_decisions': sum(v['terminal'] for v in all_native),
        'native_physical_effects': sum(v['physical'] for v in all_native),
        'native_crypto_effects': sum(v['crypto'] for v in all_native),
        'native_coordinator_steps': sum(v['coordinator'] for v in all_native),
        'native_private_checkpoint_reads': sum(v['private_checkpoints'] for v in all_native),
        'native_public_checkpoint_reads': sum(v['public_checkpoints'] for v in all_native),
        'borrowed_node_callbacks': sum(v['node_calls'] for v in all_native),
        'live_descriptor_lifecycles': sum(v['live_descriptors'] for v in all_native),
        'rejected_constructor_descriptor_lifecycles': sum(v['rejected_descriptors'] for v in all_native),
        'quarantined_no_io_followups': 8, 'retained_uncertain_cas_flags': 4,
        'retryable_clock_callback_failures': 2, 'external_cancel_conflicts': 2,
        'cold_replays_without_append': 2, 'cold_checkpoint_rejections': 2,
        'inspected_native_history_snapshots': snapshots, 'complete_public_record_comparisons': comparisons,
        'fixed_client_budget_ns': 250_000_000}
