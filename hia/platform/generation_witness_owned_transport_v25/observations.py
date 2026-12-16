"""Read complete ordinary Unix observations; this reader makes no native calls."""
import hashlib
import json
from pathlib import Path
import sqlite3
import struct

from hia.platform.generation_witness_owned_transport_v25.binding import identity, need

CASES = ('fresh', 'unchanged', 'advanced', 'unchanged_advanced',
         'multi_advanced', 'cold', 'cold_unchanged')
ADVANCES = ('advance-1', 'advance-2', 'advance-3')
ORDER = ('fresh', 'unchanged', 'advance-1', 'advanced', 'unchanged_advanced',
         'advance-2', 'advance-3', 'multi_advanced', 'cold', 'cold_unchanged')
DIRECTORIES = {name: f'{index:02}-{name}' for index, name in enumerate(CASES)}
DIRECTORIES.update({name: name for name in ADVANCES})
CURRENT_POINTS = (0, 0, 1, 1, 3, 3, 3)
NATIVE_COUNTS = {'native_current_calls': 7, 'native_advance_calls': 3,
    'native_v16_hia_calls': 87, 'native_v23_hia_calls': 10, 'native_terminal_hia_calls': 10,
    'native_physical_callback_calls': 57, 'native_typed_transport_calls': 10,
    'native_crypto_effects': 20, 'native_effects_total': 77,
    'actual_native_owner_context_closes': 3}
TRUE_FLAGS = ('actual_mldsa65_signing_selfverify_and_verification', 'actual_unix_stream',
    'actual_durable_witness', 'actual_cold_reopen_with_authenticated_retained_point',
    'current_and_advance_original_none_only', 'matching_cas_path_executed',
    'original_binding_retained_for_independent_service_authority')
FALSE_FLAGS = ('inherited_deadline_migrated', 'late_receipt_timing_experiment', 'current_is_a_lease',
    'original_witness_client_constructor_used_in_native_client', 'full_original_constructor_retired',
    'external_independent_administration_qualified')
COMPLETE = struct.pack('<10Q', 198, 0, 0, 5, 0, 0, 3, 3554, 3481, 3481)


def exact(actual, expected, reason):
    need(json.dumps(actual, sort_keys=True, allow_nan=False) ==
         json.dumps(expected, sort_keys=True, allow_nan=False), reason)


def raw_identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read_json(path):
    identity(path)
    return json.loads(Path(path).read_bytes())


def le64(raw, offset):
    return int.from_bytes(raw[offset:offset + 8], 'little')


def durable_checkpoint(row):
    exact(sorted(row), ['binding', 'previous_root', 'previous_sequence', 'root', 'sequence', 'singleton'],
          'The complete durable SQLite row fields changed')
    need(type(row['sequence']) is int and row['sequence'] > 0 and row['singleton'] == 1
         and type(row['previous_sequence']) is int and row['previous_sequence'] >= 0,
         'The actual singleton history metadata differs')
    root, previous = bytes.fromhex(row['root']), bytes.fromhex(row['previous_root'])
    need(len(root) == len(previous) == 64 and len(bytes.fromhex(row['binding'])) == 4071,
         'The complete durable binding or checkpoint extent differs')
    return row['sequence'].to_bytes(8, 'big') + root


def actual_durable_row(directory):
    path = directory / 'witness/authority.sqlite'
    identity(path)
    database = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
    try:
        rows = database.execute('SELECT singleton,binding,sequence,root,previous_sequence,previous_root '
                                'FROM witness_v1').fetchall()
    finally:
        database.close()
    need(len(rows) == 1, 'The actual witness table no longer has one complete row')
    singleton, binding, sequence, root, previous_sequence, previous_root = rows[0]
    return {'singleton': singleton, 'binding': binding.hex(), 'sequence': sequence,
            'root': root.hex(), 'previous_sequence': previous_sequence, 'previous_root': previous_root.hex()}


def retained_audit(directory, rows):
    result = []
    for index, row in enumerate(rows):
        event = row['event']
        need(type(event) is int and event in (10, 11, 20, 21, 30, 230, 231, 250, 251),
             'An unreviewed actual native event was recorded')
        label = f'{index:02}-{event}'
        exact(row['raw_file'], label + '.raw', 'The audit input path differs from its actual event')
        exact(row['state_file'], label + '.state', 'The audit state path differs from its actual event')
        raw_path, state_path = directory / row['raw_file'], directory / row['state_file']
        exact(identity(raw_path), row['raw'], 'The actual native audit input changed')
        exact(identity(state_path), row['state'], 'The actual native audit state changed')
        raw, state = raw_path.read_bytes(), state_path.read_bytes()
        if event < 230:
            need(len(raw) <= 4096 and len(state) == 16384, 'The original native audit extent changed')
            for name, offset in (('phase', 0), ('action', 8), ('request_bytes', 16),
                    ('publication_bytes', 24), ('status', 32), ('unavailable', 40),
                    ('initialized', 48), ('has_last_verified', 56), ('until_ns', 64),
                    ('actual_clock_ns', 72), ('transport_entered', 80)):
                exact(row[name], le64(state, offset), 'The original native audit header differs: ' + name)
            exact(row['last_verified'], state[256:328].hex(), 'The actual retained native checkpoint differs')
            exact(row['candidate'], state[328:400].hex(), 'The actual native candidate checkpoint differs')
        elif event in (230, 231):
            need(96 <= len(raw) <= 3577 and len(state) == 3561, 'The typed physical audit extent differs')
            if event == 231:
                exact({key: row[key] for key in ('typed_code', 'typed_next_action', 'typed_complete_bytes')},
                      {'typed_code': le64(state, 0), 'typed_next_action': le64(state, 24),
                       'typed_complete_bytes': le64(state, 72)}, 'The typed physical audit header changed')
        else:
            need(len(raw) == 224 and len(state) == 192, 'The terminal audit extent differs')
            if event == 251:
                for name, offset in (('status', 0), ('unavailable', 8), ('requires_cas_reconciliation', 16),
                                     ('underlying_status', 24), ('fatal', 184)):
                    exact(row[name], le64(state, offset), 'The terminal native header changed: ' + name)
        result.append((event, raw, state))
    exact(read_json(directory / 'audit-problem.json'), None, 'The actual audit capture reported a problem')
    return result


def syscall_trace(rows):
    need(type(rows) is list and rows, 'Missing actual Unix syscall observations')
    sent = received = 0
    for row in rows:
        name, result = row['syscall'], row['return']
        need(type(result) is int, 'A syscall result is not an integer')
        if name == 'poll':
            need(row['timeout_ms'] == 1 and row['events'] in (1, 4), 'The actual bounded poll differs')
            continue
        need(name in ('send', 'recv'), 'An unexpected physical operation was recorded')
        if name == 'send':
            need(received == 0 and sent < 3554, 'A send occurred after receive or completion')
            exact(row['flags'], 16448, 'Per-call nonblocking/NOSIGNAL send flags differ')
            remaining = 3554 - sent
        else:
            need(sent == 3554 and received < 3481, 'A receive occurred before the complete request')
            exact(row['flags'], 64, 'Per-call nonblocking receive flags differ')
            remaining = 3481 - received
        exact(row['requested'], remaining, 'The actual Unix live span differs')
        if result < 0:
            need(row['errno'] in (4, 11), 'An ordinary Unix exchange recorded a terminal syscall error')
        else:
            need(0 < result <= remaining and row['errno'] == 0, 'An ordinary Unix progress result differs')
            if name == 'send':
                sent += result
            else:
                received += result
    exact([sent, received], [3554, 3481], 'The actual Unix byte totals differ')


def native_call(directory, value, exchange, operation):
    raw = (directory / 'input.bin').read_bytes()
    output = (directory / 'output.bin').read_bytes()
    diagnostic = (directory / 'diagnostic.bin').read_bytes()
    checkpoint = bytes.fromhex(value['checkpoint'])
    need(len(raw) == 168 and raw[:4] == b'WRQ1' and int.from_bytes(raw[4:8], 'little') == operation
         and raw[8:24] == bytes(16), 'The original request ABI or inherited-deadline selection changed')
    need(output == checkpoint + bytes([0xa5]) * 17, 'The complete native publication or guard differs')
    need(diagnostic == bytes(32) + COMPLETE + bytes([0xa5]) * 32,
         'The diagnostic did not preserve pending physical completion followed by authenticated success')
    call, returned = read_json(directory / 'call.json'), read_json(directory / 'raw-return.json')
    for row in (call, returned):
        exact({key: row[key] for key in ('code', 'unavailable', 'requires_cas_reconciliation', 'diagnostic_code')},
              {'code': 0, 'unavailable': 0, 'requires_cas_reconciliation': 0, 'diagnostic_code': 0},
              'The actual successful native return differs')
        exact(row['output'], raw_identity(output), 'The actual native output identity differs')
        exact(row['elapsed_ns'], value['elapsed_ns'], 'The actual native elapsed observation changed')
    exact(returned['diagnostic'], raw_identity(diagnostic), 'The actual diagnostic bytes changed')
    exact(returned['audit_problem'], None, 'The raw native result contains an audit error')
    for key in ('output_guard_unchanged', 'transient_erased'):
        need(call[key] is True, 'A successful call did not preserve its ownership boundary: ' + key)
    need(call['whole_output_unchanged'] is False, 'A successful call did not publish its checkpoint')
    transient = (directory / 'transient.bin').read_bytes()
    need(transient == bytes(16384 - 320), 'The complete transient owner area was not erased')
    stages = retained_audit(directory, read_json(directory / 'audit.json'))
    effects = read_json(directory / 'effects.json')
    actions = [1, 1, 2, 1, 4] + ([1] if operation == 1 else [])
    exact([row['action'] for row in effects], actions, 'The actual physical callback order differs')
    phase_rows = [(raw, state) for event, raw, state in stages if event == 11]
    phases = list(range(1, 9 if operation == 1 else 8)) + [0]
    exact([le64(state, 0) for _, state in phase_rows], phases, 'The original HIA request phases differ')
    expected_events = []
    for action in ([1, 1, 2, 3, 1, 4, 5, 1] if operation == 1 else [1, 1, 2, 3, 1, 4, 5]):
        expected_events += [10, 11, 20]
        if action == 4:
            expected_events += [230, 231]
        expected_events.append(21)
    expected_events += [10, 11, 30, 250, 251]
    exact([event for event, _, _ in stages], expected_events, 'An actual native stage is missing or reordered')
    native_crypto = [le64(state, 8) for event, _, state in stages
                     if event == 20 and le64(state, 8) in (3, 5)]
    exact(native_crypto, [3, 5], 'Actual same-image signing and verification were not both observed')
    need(all(row.get('error') is None and row['real_instant_epoch'] is True for row in effects),
         'An actual physical callback failed or changed the clock epoch')
    clocks = []
    for row in effects:
        need(type(row['start_ns']) is int and type(row['end_ns']) is int
             and 0 <= row['start_ns'] <= row['end_ns']
             and row['elapsed_ns'] == row['end_ns'] - row['start_ns'], 'Actual callback time interval differs')
        if row['action'] == 1:
            response = bytes.fromhex(row['response'])
            need(row['request'] == '' and len(response) == 8, 'The actual clock callback extent differs')
            clock = le64(response, 0)
            need(row['start_ns'] <= clock <= row['end_ns'], 'The clock is outside its observed callback interval')
            clocks.append(clock)
        elif row['action'] == 2:
            need(row['request'] == '' and len(bytes.fromhex(row['response'])) == 32
                 and bytes.fromhex(row['response']) != bytes(32), 'The actual challenge entropy extent differs')
    until = clocks[0] + 250_000_000
    need(len(clocks) == (4 if operation == 1 else 3) and all(clock < until for clock in clocks[1:]),
         'The actual original 250 ms deadline was not retained')
    exact(value['real_clock_readings'], clocks, 'Actual clocks differ from the scenario observation')
    exact(value['deadline_ns'], until, 'The scenario recorded a different deadline')
    transport = effects[4]
    request = bytes.fromhex(exchange['request'])
    reply = bytes.fromhex(exchange['reply'])
    exact(transport['request'], (until.to_bytes(8, 'little') + request).hex(),
          'The actual typed transport changed the absolute deadline or request bytes')
    exact(transport['response'], reply.hex(), 'The actual typed reply differs from the live Unix transcript')
    need(transport['typed_callback'] is True, 'The actual callback was not typed')
    exact(transport['initial_descriptor'], {'kind': 255, 'phase': 0, 'errno': 0,
          'sent_bytes': 0, 'received_bytes': 0, 'observed_ns': 0}, 'The private descriptor was not initialized')
    descriptor = transport['typed']
    exact(descriptor, exchange['typed'], 'The actual physical descriptor differs between observers')
    exact({key: descriptor[key] for key in ('kind', 'phase', 'errno', 'sent_bytes', 'received_bytes')},
          {'kind': 0, 'phase': 3, 'errno': 0, 'sent_bytes': 3554, 'received_bytes': 3481},
          'An ordinary exchange did not record complete actual Unix progress')
    need(transport['start_ns'] <= descriptor['observed_ns'] <= transport['end_ns'],
         'The physical completion timestamp is outside the actual callback')
    syscall_trace(transport['syscalls'])
    physical_input = struct.pack('<8s11Q', b'WPR23V1\0', operation, 0, 1, until,
        descriptor['observed_ns'], 0, 3, 0, 3554, 3481, 3481) + reply
    physical = [row for row in stages if row[0] in (230, 231)]
    need(physical[0][1] == physical[1][1] == physical_input
         and physical[1][2] == COMPLETE + reply, 'The actual V23 decision/bytes differ from the live descriptor')
    terminal_input = struct.pack('<8s7Q', b'WFT25V1\0', operation, 0, 0, 1, 1, 0, 0)
    terminal_input += COMPLETE + checkpoint + (198).to_bytes(8, 'little')
    terminal_output = bytes(32) + COMPLETE + checkpoint + bytes(8)
    terminal = [row for row in stages if row[0] in (250, 251)]
    need(terminal[0][1] == terminal[1][1] == terminal_input and terminal[1][2] == terminal_output,
         'The actual terminal decision did not follow the authenticated checkpoint')
    final = phase_rows[-1][1]
    need(final[256:328] == checkpoint and le64(final, 56) == 1 and le64(final, 24) == 72
         and le64(final, 32) == 0 and le64(final, 40) == 0,
         'The actual V16 state did not retain the authenticated published checkpoint')
    exact(value['hia_calls'], len(phase_rows), 'The reported HIA call count differs from raw stages')
    exact(value['physical_effects'], len(effects), 'The physical call count differs from actual callbacks')
    exact(value['native_crypto_actions'], native_crypto, 'The native crypto count differs from actual stages')
    exact(value['host_signing_or_verification_callbacks'], 0, 'A host crypto callback was admitted')
    exact(value['operation'], operation, 'The request operation differs')
    return {'v16': len(phase_rows), 'v23': 1, 'terminal': 1, 'physical': len(effects), 'crypto': 2}


def scenario(directory, value, candidate, inputs):
    directory = Path(directory)
    exact(read_json(directory / 'result.json'), value, 'The scenario receipt differs from its actual process result')
    exact(value['schema'], 'trnm.witness-owned-typed-normal.v25', 'Wrong ordinary typed transport schema')
    exact(value['status'], 'NORMAL_SCENARIO_PASS', 'The complete actual normal matrix did not pass')
    need(value['candidate'] is candidate and value['native_constructor_handles_composed'] is candidate,
         'The original/native ownership scope differs')
    for flag in TRUE_FLAGS:
        need(value[flag] is True, 'A required actual normal observation is missing: ' + flag)
    for flag in FALSE_FLAGS:
        need(value[flag] is False, 'An ordinary observation overstates its scope: ' + flag)
    exact(value['real_clock'], 'std::time::Instant with immutable epoch', 'The actual clock changed')
    exact(value['original_deadline_ns'], 250_000_000, 'The original exchange deadline changed')
    exact(value['separate_original_cold_pin_calls'], 0, 'An oracle was used to supply the native cold pin')
    for key, expected in NATIVE_COUNTS.items():
        exact(value[key], expected if candidate else 0, 'The native scenario call roster differs: ' + key)
    exact(value['original_public_current_comparison_calls'], 0 if candidate else 7,
          'The original Current call roster differs')
    exact(value['original_public_advance_comparison_calls'], 0 if candidate else 3,
          'The original Advance call roster differs')
    exact([row['case'] for row in value['cases']], list(CASES), 'A complete original Current case is missing')
    exact([row['case'] for row in value['advances']], list(ADVANCES), 'A complete original Advance case is missing')
    rows = {row['case']: row for row in value['cases'] + value['advances']}
    authority = read_json(directory / 'authority.json')
    exact(authority['context'], inputs['context'], 'The independent witness context differs')
    need(authority['public_fixture_keys'] is True and authority['independent_custody_qualified'] is False,
         'The qualification fixture key custody scope changed')
    pin = bytes.fromhex(authority['binding_pin'])
    need(len(pin) == 64 and authority['generation'] == 1, 'The independent authority binding differs')
    points = [bytes.fromhex(value) for value in inputs['points']]
    expected = {name: points[index] for name, index in zip(CASES, CURRENT_POINTS)}
    expected.update({name: points[index + 1] for index, name in enumerate(ADVANCES)})
    transcript = read_json(directory / 'actual-witness-transcript.json')
    need(len(transcript) == 10 and value['actual_service_exchanges'] == 10,
         'The actual complete Unix service exchange roster differs')
    totals = {'v16': 0, 'v23': 0, 'terminal': 0, 'physical': 0, 'crypto': 0}
    for name, exchange in zip(ORDER, transcript):
        row = rows[name]
        entry = directory / DIRECTORIES[name]
        exact(read_json(entry / 'result.json'), row, 'A complete original case row changed')
        checkpoint = bytes.fromhex(row['checkpoint'])
        need(checkpoint == expected[name] == durable_checkpoint(row['durable_after']),
             'The complete observed checkpoint differs from the actual durable row and original input')
        need(exchange['actual_unix_stream'] is True and exchange.get('error') is None,
             'An actual ordinary service exchange failed')
        request, reply = bytes.fromhex(exchange['request']), bytes.fromhex(exchange['reply'])
        operation = 2 if name in ADVANCES else 1
        need(len(request) == 3554 and request[:5] == b'PWR1' + bytes([operation])
             and request[5:69] == pin and request[213:245] != bytes(32)
             and len(reply) == 3481 and reply[:4] == b'PWS1' and reply[4:68] == pin
             and reply[68:140] == checkpoint and reply[140:172] == request[213:245],
             'The actual signed wire packet, context, challenge or complete reply differs')
        if operation == 1:
            need(request[69:213] == bytes(144) and row['durable_bytes_unchanged'] is True,
                 'An ordinary Current request changed the original semantics')
            exact(row['durable_before'], row['durable_after'], 'Current changed the complete durable row')
        else:
            need(request[69:141] == durable_checkpoint(row['durable_before'])
                 and request[141:213] == checkpoint, 'The actual CAS request differs from both physical rows')
        if candidate:
            need(type(exchange['fcntl_before']) is int and exchange['fcntl_before'] >= 0
                 and exchange['fcntl_before'] == exchange['fcntl_after'], 'Typed I/O changed shared descriptor flags')
            counts = native_call(entry, row, exchange, operation)
            for key in totals:
                totals[key] += counts[key]
        elif operation == 1:
            need((entry / 'output.bin').read_bytes() == checkpoint
                 and row['actual_original_public_current'] is True, 'The original Current result differs')
        else:
            need(row['actual_original_public_advance'] is True, 'The original public Advance method was not observed')
    exact(actual_durable_row(directory), value['final_durable_state'], 'The final actual SQLite row changed')
    exact(value['final_durable_state'], rows['cold_unchanged']['durable_after'], 'The final history differs')
    cold = read_json(directory / 'authenticated-cold-pin.json')
    exact(cold, {'source': 'actual successful checkpoint from the active client before service retirement',
                 'checkpoint': points[3].hex()}, 'The cold reopen pin was not the actual prior authenticated checkpoint')
    if candidate:
        for label, physical_calls in (('current-hot', 30), ('state-advancer', 15), ('current-cold', 12)):
            close = read_json(directory / ('owner-' + label + '.close.json'))
            exact(close, {'close_status': 0, 'physical_context_destructors': 1,
                'physical_calls': physical_calls, 'actual_native_key_and_verifier_owners': True,
                'private_owner_closed_before_physical_context': True,
                'reentrant': [{'request': 107, 'unavailable': 107, 'cas': 107, 'close': 107,
                    'last_result': 107, 'request_output_unchanged': True, 'last_output_unchanged': True,
                    'binding_empty': True, 'canonical_empty': True}]},
                'The complete actual close/reentrant ownership observation differs')
        exact(totals, {'v16': 87, 'v23': 10, 'terminal': 10, 'physical': 57, 'crypto': 20},
              'Actual native calls do not match the complete raw stage roster')
    return rows, totals


def validate_observations(gate, observed):
    gate = Path(gate)
    inputs = read_json(gate / 'inputs/inputs.json')
    exact(inputs['schema'], 'trnm.witness-current-normal-inputs.v13', 'The common input schema changed')
    need(inputs['public_fixture_key_material'] is True and inputs['actual_max_exchange_ns'] == 250_000_000,
         'The common input scope or original deadline changed')
    original, _ = scenario(gate / 'original', observed['original'], False, inputs)
    total = {'v16': 0, 'v23': 0, 'terminal': 0, 'physical': 0, 'crypto': 0}
    exact(sorted(observed['native']), ['direct', 'selfhost'], 'Both complete native backends are required')
    for backend in ('selfhost', 'direct'):
        actual, counts = scenario(gate / backend, observed['native'][backend], True, inputs)
        for name in ORDER:
            for field in ('case', 'checkpoint', 'durable_before', 'durable_after'):
                exact(actual[name][field], original[name][field],
                      'Native/original complete ordinary observation differs: ' + backend + '/' + name + '/' + field)
        exact(observed['native'][backend]['final_durable_state'], observed['original']['final_durable_state'],
              'The final complete native and original durable rows differ')
        for key in total:
            total[key] += counts[key]
    return {'actual_native_current_calls': 14, 'actual_native_advance_calls': 6,
            'actual_original_current_calls': 7, 'actual_original_advance_calls': 3,
            'actual_native_v16_calls': total['v16'], 'actual_native_v23_calls': total['v23'],
            'actual_native_terminal_calls': total['terminal'], 'actual_native_physical_callbacks': total['physical'],
            'actual_native_crypto_effects': total['crypto'], 'actual_native_owner_closes': 6,
            'actual_native_service_exchanges': 20, 'actual_original_service_exchanges': 10,
            'actual_service_exchanges': 30, 'actual_cold_reopens': 3,
            'complete_current_and_cas_output_comparisons': 20, 'new_native_calls_in_readback': 0}
