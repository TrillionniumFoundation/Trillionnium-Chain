"""Read the fixed real Unix error corpus without executing candidate code."""
from pathlib import Path
import struct

from hia.platform.generation_witness_owned_transport_v25.binding import identity, need
from hia.platform.generation_witness_owned_transport_v25.observations import (
    COMPLETE, actual_durable_row, durable_checkpoint, exact, le64, raw_identity,
    read_json, retained_audit)

MODES = {
    'eof': (2301, 2, 2, 0, 3554, 0),
    'partial_eof': (2301, 2, 2, 0, 3554, 7),
    'epipe': (2303, 4, 1, 32, 0, 0),
    'deadline': (119, 1, 2, 0, 3554, 0),
    'partial_deadline': (119, 1, 2, 0, 3554, 7),
    'context': (115, 0, 3, 0, 3554, 3481),
    'signature': (116, 0, 3, 0, 3554, 3481),
}
ROSTER = [(operation, mode) for operation in (1, 2) for mode in MODES]
EMPTY_DECISION = struct.pack('<10Q', 0, 0, 0, 0, 255, 0, 0, 0, 0, 0)
REENTRY = {'request': 107, 'unavailable': 107, 'cas': 107, 'close': 107,
    'last_result': 107, 'request_output_unchanged': True, 'last_output_unchanged': True,
    'binding_empty': True, 'canonical_empty': True}


def raw_file(path):
    identity(path)
    return path.read_bytes()


def original_error(mode):
    display = {'eof': 'PQ_WITNESS_EOF', 'partial_eof': 'PQ_WITNESS_EOF',
        'epipe': 'IO: Broken pipe (os error 32)', 'deadline': 'PQ_WITNESS_DEADLINE',
        'partial_deadline': 'PQ_WITNESS_DEADLINE', 'context': 'PQ_WITNESS_REPLY_CONTEXT',
        'signature': 'PQ_WITNESS_CRYPTO:SignatureRejected'}[mode]
    return {'display': display, 'code': None,
            'kind': 'Transport' if mode == 'epipe' else 'Unclassified',
            'os_errno': 32 if mode == 'epipe' else None}


def syscall_trace(rows, mode):
    """Count real spans and terminal calls, allowing only original retry paths."""
    need(type(rows) is list and rows, 'Missing real error-domain Unix syscalls')
    sent = received = 0
    terminal = None
    previous = None
    for row in rows:
        name, result, errno = row['syscall'], row['return'], row['errno']
        need(type(result) is int and type(errno) is int and terminal is None,
             'Invalid syscall value or a call after the terminal result')
        if name == 'poll':
            need(previous is not None and previous['return'] < 0 and previous['errno'] == 11,
                 'A readiness wait did not follow actual EAGAIN')
            need(row['timeout_ms'] == 1 and row['events'] == (4 if sent < 3554 else 1)
                 and result in (-1, 0, 1) and (errno == 4 if result < 0 else errno == 0),
                 'An unreviewed bounded readiness wait occurred')
            need(type(row['revents']) is int and row['revents'] >= 0,
                 'Invalid actual readiness flags')
            previous = row
            continue
        need(name in ('send', 'recv'), 'An unexpected Unix operation was recorded')
        if name == 'send':
            need(received == 0 and sent < 3554, 'Send after complete request or receive')
            exact(row['flags'], 16448, 'Send must use per-call DONTWAIT and NOSIGNAL')
            remaining = 3554 - sent
        else:
            need(sent == 3554 and received < 3481, 'Receive before a complete signed request')
            exact(row['flags'], 64, 'Receive must use per-call DONTWAIT')
            remaining = 3481 - received
        exact(row['requested'], remaining, 'The actual remaining Unix span changed')
        if result > 0:
            need(result <= remaining and errno == 0, 'Invalid observed Unix progress')
            if name == 'send':
                sent += result
            else:
                received += result
                if received == 3481:
                    terminal = 'complete'
        elif result == 0:
            need(name == 'recv' and errno == 0, 'Unqualified write-zero or invalid EOF')
            terminal = 'eof'
        else:
            need(result == -1 and errno in (4, 11, 32), 'An unreviewed terminal Unix errno occurred')
            if errno == 32:
                need(name == 'send', 'The EPIPE fixture did not fail its actual send')
                terminal = 'epipe'
        previous = row
    _, kind, _, _, expected_sent, expected_received = MODES[mode]
    exact([sent, received], [expected_sent, expected_received], 'Actual error-domain byte totals changed')
    exact(terminal, {0: 'complete', 1: None, 2: 'eof', 4: 'epipe'}[kind],
          'Actual syscall termination differs from the typed result')
    if kind == 1:
        need(previous['syscall'] in ('recv', 'poll'), 'The deadline did not follow incomplete read progress')


def followups(directory, operation, next_point, primary_physical):
    """Check both raw refusals and their complete native decision stages."""
    cas = operation - 1
    invalid = b'WRQ1' + (2).to_bytes(4, 'little') + bytes(88) + next_point
    current = b'WRQ1' + (1).to_bytes(4, 'little') + bytes(160)
    exact(raw_file(directory / 'invalid-input.bin').hex(), invalid.hex(), 'Invalid-checkpoint request changed')
    exact(raw_file(directory / 'current-input.bin').hex(), current.hex(), 'Unavailable Current request changed')
    for name in ('local-output.bin', 'unavailable-output.bin'):
        need(raw_file(directory / name) == bytes([0xa5]) * 104, 'A refused request changed caller output')
    need(raw_file(directory / 'transient.bin') == bytes(16384 - 320), 'Refused requests retained transient bytes')
    exact(read_json(directory / 'raw-return.json'), {
        'local_code': 117, 'unavailable_code': 109,
        'cas_before': cas, 'cas_after_local': cas, 'cas_after_unavailable': cas,
        'physical_before': primary_physical, 'physical_after_local': primary_physical,
        'physical_after_unavailable': primary_physical},
        'Local validation/availability precedence, no-I/O or monotonic CAS latch changed')
    stages = retained_audit(directory, read_json(directory / 'audit.json'))
    exact([event for event, _, _ in stages], [10, 11, 30, 250, 251] * 2,
          'A followup invoked extra effects or lost a native decision')
    for index, (op, code) in enumerate(((2, 117), (1, 109))):
        group = stages[index * 5:(index + 1) * 5]
        final = group[1][2]
        need(le64(final, 0) == 0 and le64(final, 8) == 0 and le64(final, 24) == 0
             and le64(final, 32) == code and le64(final, 40) == 1
             and le64(final, 80) == 1 and final[256:328] == bytes(72),
             'The frozen request owner did not refuse locally before transport')
        terminal_input = struct.pack('<8s7Q', b'WFT25V1\0', op, 1, cas, 0, 0, code, 1) + bytes(160)
        terminal_output = struct.pack('<4Q', code, 1, cas, code) + EMPTY_DECISION + bytes(80)
        need(group[3][1] == group[4][1] == terminal_input
             and group[4][2] == terminal_output,
             'The actual followup terminal decision cleared state or substituted a result')
    return 2


def native_case(directory, value, exchange, operation, mode, points):
    code, kind, phase, errno, sent, received = MODES[mode]
    cas = operation - 1
    call = read_json(directory / 'result.json')
    exact({key: value[key] for key in call}, call, 'Primary error receipt differs from the outer case')
    request = b'WRQ1' + operation.to_bytes(4, 'little') + bytes(16)
    request += bytes(144) if operation == 1 else points[0] + points[1]
    need(raw_file(directory / 'input.bin') == request, 'The failure request or None deadline ABI changed')
    output = raw_file(directory / 'output.bin')
    need(output == bytes([0xa5]) * 104, 'A failed native request published output')
    need(raw_file(directory / 'transient.bin') == bytes(16384 - 320), 'A failed request retained transient bytes')
    underlying = code if kind == 0 else 114
    decision = COMPLETE if kind == 0 else struct.pack('<10Q', code, 1, cas, 0, kind, errno, phase, sent, received, 0)
    diagnostic = raw_file(directory / 'diagnostic.bin')
    need(diagnostic == struct.pack('<4Q', code, 1, cas, underlying) + decision + bytes([0xa5]) * 32,
         'The diagnostic changed terminal priority, typed errno, progress or guard')
    returned = read_json(directory / 'raw-return.json')
    exact({key: returned[key] for key in ('code', 'unavailable', 'requires_cas_reconciliation', 'diagnostic_code')},
          {'code': code, 'unavailable': 1, 'requires_cas_reconciliation': cas, 'diagnostic_code': 0},
          'The actual native error return differs')
    exact(returned['output'], raw_identity(output), 'The failure output identity changed')
    exact(returned['diagnostic'], raw_identity(diagnostic), 'The failure diagnostic identity changed')
    exact(returned['audit_problem'], None, 'Native failure capture reported a problem')
    exact(returned['elapsed_ns'], value['elapsed_ns'], 'Native failure timing receipt changed')
    need(type(value['elapsed_ns']) is int and value['elapsed_ns'] > 0, 'Missing actual request duration')
    required = {'candidate': True, 'operation': operation, 'code': code, 'unavailable': 1,
        'requires_cas_reconciliation': cas, 'underlying_code': underlying,
        'typed_decision_code': 198 if kind == 0 else code, 'typed_next_action': 5 if kind == 0 else 0,
        'typed_kind': kind, 'typed_errno': errno, 'typed_phase': phase, 'sent_bytes': sent,
        'received_bytes': received, 'diagnostic_code': 0, 'diagnostic_guard_unchanged': True,
        'whole_output_unchanged': True, 'input_unchanged': True, 'transient_erased': True,
        'physical_calls': 5, 'typed_calls': 1, 'local_followup_code': 117,
        'unavailable_followup_code': 109, 'unavailable_followup_skipped': False,
        'followup_outputs_unchanged': True, 'followups_no_physical': True,
        'followup_cas_flag': cas, 'host_signing_or_verification_callbacks': 0}
    exact({key: value[key] for key in required}, required, 'The complete error/followup observation differs')
    effects = read_json(directory / 'effects.json')
    exact([row['action'] for row in effects], [1, 1, 2, 1, 4], 'The error-domain callback order changed')
    clocks = []
    for row in effects:
        need(row['real_instant_epoch'] is True and type(row['start_ns']) is int
             and type(row['end_ns']) is int and 0 <= row['start_ns'] <= row['end_ns']
             and row['elapsed_ns'] == row['end_ns'] - row['start_ns'],
             'A callback changed the actual immutable clock epoch')
        if row['action'] == 1:
            data = bytes.fromhex(row['response'])
            need(row['request'] == '' and len(data) == 8 and row.get('error') is None,
                 'The actual clock callback failed or changed extent')
            now = le64(data, 0)
            need(row['start_ns'] <= now <= row['end_ns'], 'The native clock lies outside its callback')
            clocks.append(now)
        elif row['action'] == 2:
            data = bytes.fromhex(row['response'])
            need(row['request'] == '' and len(data) == 32 and data != bytes(32)
                 and row.get('error') is None, 'The actual challenge entropy was substituted')
    until = clocks[0] + 250_000_000
    need(len(clocks) == 3 and all(now < until for now in clocks[1:]), 'The unchanged 250 ms request budget differs')
    transport = effects[4]
    exact(value['physical'], [transport], 'The typed call differs between retained observations')
    exact(transport['initial_descriptor'], {'kind': 255, 'phase': 0, 'errno': 0,
        'sent_bytes': 0, 'received_bytes': 0, 'observed_ns': 0}, 'The typed descriptor was not privately initialized')
    descriptor = transport['typed']
    exact(descriptor, exchange['typed'], 'The live Unix descriptor differs between observers')
    exact({key: descriptor[key] for key in ('kind', 'phase', 'errno', 'sent_bytes', 'received_bytes')},
          {'kind': kind, 'phase': phase, 'errno': errno, 'sent_bytes': sent, 'received_bytes': received},
          'Actual Unix classification or partial progress changed')
    need(transport['typed_callback'] is True and transport['start_ns'] <= descriptor['observed_ns'] <= transport['end_ns'],
         'Typed completion time is outside the actual transport callback')
    if kind == 1:
        need(descriptor['observed_ns'] >= until, 'The deadline was reported before the original absolute deadline')
    exact(transport.get('error'), descriptor if kind else None, 'The typed callback failure record changed')
    exact(exchange.get('error'), descriptor if kind else None, 'The Unix exchange failure record changed')
    wire, reply = bytes.fromhex(exchange['request']), bytes.fromhex(exchange['reply'])
    need(transport['request'] == (until.to_bytes(8, 'little') + wire).hex()
         and transport['response'] == reply.hex() and len(reply) == received,
         'The live reply/request or original absolute deadline changed at the callback')
    need(wire[213:245] == bytes.fromhex(effects[2]['response']), 'The wire challenge differs from actual entropy')
    syscall_trace(transport['syscalls'], mode)
    stages = retained_audit(directory, read_json(directory / 'audit.json'))
    actions = [1, 1, 2, 3, 1, 4] + ([5] if mode == 'signature' else [])
    expected_events = []
    for action in actions:
        expected_events += [10, 11, 20]
        if action == 4:
            expected_events += [230, 231]
        expected_events.append(21)
    expected_events += [10, 11, 30, 250, 251]
    exact([event for event, _, _ in stages], expected_events, 'A real error-domain native stage is missing or reordered')
    phases = [state for event, _, state in stages if event == 11]
    exact([le64(state, 0) for state in phases], list(range(1, len(actions) + 1)) + [0],
          'The frozen native failure phases differ')
    crypto = [le64(state, 8) for event, _, state in stages if event == 20 and le64(state, 8) in (3, 5)]
    exact(crypto, [3, 5] if mode == 'signature' else [3], 'Native signing/authentication precedence changed')
    final = phases[-1]
    need(le64(final, 24) == 0 and le64(final, 32) == underlying and le64(final, 40) == 1
         and le64(final, 56) == 0 and le64(final, 80) == 1 and final[256:328] == bytes(72),
         'A failed inner request authenticated/published data or lost transport entry')
    physical_input = struct.pack('<8s11Q', b'WPR23V1\0', operation, 0, 1, until,
        descriptor['observed_ns'], kind, phase, errno, sent, received, received) + reply
    physical = [item for item in stages if item[0] in (230, 231)]
    need(physical[0][1] == physical[1][1] == physical_input and physical[0][2] == bytes(3561)
         and physical[1][2] == decision + (reply if kind == 0 else bytes(3481)),
         'The actual V23 input or complete decision bytes differ from the live Unix result')
    terminal_input = struct.pack('<8s7Q', b'WFT25V1\0', operation, 0, 0, 1, 1, underlying, 1)
    terminal_input += decision + bytes(72) + (198 if kind == 0 else code).to_bytes(8, 'little')
    terminal_output = struct.pack('<4Q', code, 1, cas, underlying) + decision + bytes(80)
    terminal = [item for item in stages if item[0] in (250, 251)]
    need(terminal[0][1] == terminal[1][1] == terminal_input and terminal[0][2] == bytes(192)
         and terminal[1][2] == terminal_output, 'Actual terminal priority or non-publication bytes changed')
    followup_count = followups(directory / 'followups', operation, points[1], len(effects))
    return {'v16': len(phases) + followup_count, 'v23': 1, 'terminal': 1 + followup_count,
            'physical': len(effects), 'crypto': len(crypto)}


def scenario(directory, value, candidate, inputs):
    exact(read_json(directory / 'result.json'), value, 'The error receipt differs from its process output')
    required = {'schema': 'trnm.witness-owned-typed-unix-errors.v25.2', 'status': 'UNIX_TYPED_ERRORS_PASS',
        'candidate': candidate, 'fixed_cases': 14, 'no_adaptive_retries': True, 'fake_clocks': False,
        'real_clock': 'std::time::Instant with immutable epoch', 'original_max_exchange_ns': 250_000_000,
        'current_and_advance_original_none_only': True, 'inherited_deadline_migrated': False,
        'late_receipt_timing_experiment': False, 'actual_write_zero_qualified': False,
        'all_error_domains_qualified': False, 'production_syscall_provider_retired': False,
        'whole_chain_native': False}
    exact(sorted(value), sorted([*required, 'cases']), 'The fixed error corpus fields changed')
    exact({key: value[key] for key in required}, required, 'The error domain, clock or retained limits changed')
    exact([(row['operation'], row['mode']) for row in value['cases']], ROSTER,
          'A fixed actual Unix error case is absent, repeated or reordered')
    points = [bytes.fromhex(point) for point in inputs['points']]
    totals = {'v16': 0, 'v23': 0, 'terminal': 0, 'physical': 0, 'crypto': 0}
    rows = {}
    for row, (operation, mode) in zip(value['cases'], ROSTER):
        label = f'{operation}-{mode}'
        entry = directory / label
        exact(read_json(entry / 'result.json'), row, 'The individual error case receipt changed')
        need(row['candidate'] is candidate and row['case_matches'] is True and row['durable_unchanged'] is True,
             'A real native/original error case did not match')
        exact(row['expected_native_code'], MODES[mode][0], 'The fixed expected error code changed')
        exact(row['durable_before'], row['durable_after'], 'An unauthenticated error changed durable history')
        exact(actual_durable_row(entry), row['durable_after'], 'The complete actual durable row changed')
        need(durable_checkpoint(row['durable_before']) == points[0], 'The initial durable checkpoint differs')
        before = raw_file(entry / 'database-before.bin')
        need(before == raw_file(entry / 'database-after.bin') == raw_file(entry / 'witness/authority.sqlite'),
             'The raw SQLite bytes changed on a failed exchange')
        authority = read_json(entry / 'authority.json')
        need(authority['context'] == inputs['context'] and authority['public_fixture_key_material'] is True
             and authority['independent_key_custody'] is False, 'The public authority fixture scope changed')
        pin = bytes.fromhex(authority['pin'])
        need(len(pin) == 64, 'The independent authority pin is incomplete')
        transcript = read_json(entry / 'actual-witness-transcript.json')
        need(type(transcript) is list and len(transcript) == 1, 'A real error exchange is missing or repeated')
        exchange = transcript[0]
        need(exchange['actual_unix_stream'] is True and exchange['client'] == label
             and type(exchange['seconds']) in (int, float) and exchange['seconds'] >= 0,
             'The actual Unix observation identity changed')
        wire = bytes.fromhex(exchange['request'])
        need(len(wire) == 3554 and wire[:5] == b'PWR1' + bytes([operation]) and wire[5:69] == pin
             and wire[213:245] != bytes(32) and wire[245:] != bytes(3309),
             'The real signed request, binding or challenge is missing')
        need(wire[69:213] == (bytes(144) if operation == 1 else points[0] + points[1]),
             'The actual Current/Advance request semantics changed')
        reply = {'partial_eof': bytes([0x51]) * 7, 'partial_deadline': bytes([0x51]) * 7,
                 'context': bytes(3481), 'signature': b'PWS1' + pin + points[0] + wire[213:245] + bytes(3309)}.get(mode, b'')
        exact(row['peer'], {'mode': mode, 'received': 0 if mode == 'epipe' else 3554,
            'request': '' if mode == 'epipe' else wire.hex(), 'reply': reply.hex(), 'error': None,
            'actual_unix_peer': True, 'trusted_witness_service': False},
            'The independently observed physical peer bytes differ')
        if candidate:
            need(type(exchange['fcntl_before']) is int and exchange['fcntl_before'] >= 0
                 and exchange['fcntl_before'] == exchange['fcntl_after'], 'Typed error I/O changed shared fd flags')
            exact(exchange['reply'], reply.hex(), 'The actual native received prefix differs from the peer')
            counts = native_case(entry / 'call', row, exchange, operation, mode, points)
            for key in totals:
                totals[key] += counts[key]
            close = read_json(entry / 'owner-failure.close.json')
            exact(close, row['close'], 'The close receipt changed between observers')
            exact(close, {'close_status': 0, 'physical_context_destructors': 1, 'physical_calls': 5,
                'actual_native_key_and_verifier_owners': True, 'private_owner_closed_before_physical_context': True,
                'reentrant': [REENTRY]}, 'The real error owner did not close once with all reentry refused')
        else:
            exact(row['error'], original_error(mode), 'The independently executed original error differs')
            need(row['transport_entered'] == 1 and row['followups_no_transport'] is True
                 and type(row['fcntl_before']) is int and row['fcntl_before'] >= 0
                 and row['fcntl_before'] == row['fcntl_after'], 'Original retry/descriptor behavior changed')
            for name, display in (('local_followup', 'PQ_WITNESS_CHECKPOINT'),
                                  ('unavailable_followup', 'PQ_WITNESS_UNAVAILABLE')):
                exact(row[name], {'display': display, 'code': None, 'kind': 'Unclassified', 'os_errno': None},
                      'Original local-validation/availability precedence changed')
            if mode in ('context', 'signature'):
                need(exchange.get('error') is None and exchange['reply'] == reply.hex(),
                     'Original authentication error did not follow a complete actual reply')
            else:
                exact(exchange['error'], original_error(mode), 'The actual original transport error changed')
                need('reply' not in exchange, 'The original failed transport supplied a reply')
        rows[label] = row
    if candidate:
        exact(totals, {'v16': 128, 'v23': 14, 'terminal': 42, 'physical': 70, 'crypto': 16},
              'The complete primary and followup raw native stage census differs')
    return rows, totals


def validate_errors(gate, observed):
    gate = Path(gate)
    exact(sorted(observed['errors']), ['direct', 'original', 'selfhost'], 'The complete independent error runs are missing')
    inputs = read_json(gate / 'inputs/inputs.json')
    original, _ = scenario(gate / 'original-errors', observed['errors']['original'], False, inputs)
    total = {'v16': 0, 'v23': 0, 'terminal': 0, 'physical': 0, 'crypto': 0}
    for backend in ('selfhost', 'direct'):
        actual, counts = scenario(gate / (backend + '-errors'), observed['errors'][backend], True, inputs)
        for label in original:
            for field in ('operation', 'mode', 'durable_before', 'durable_after', 'durable_unchanged'):
                exact(actual[label][field], original[label][field],
                      'Native/original error-domain durable result differs: ' + backend + '/' + label + '/' + field)
        for key in total:
            total[key] += counts[key]
    return {'fixed_cases_per_implementation': 14, 'actual_native_primary_requests': 28,
        'actual_original_primary_requests': 14, 'actual_native_invalid_followups': 28,
        'actual_native_unavailable_followups': 28, 'actual_original_invalid_followups': 14,
        'actual_original_unavailable_followups': 14, 'actual_native_v16_calls': total['v16'],
        'actual_native_v23_calls': total['v23'], 'actual_native_terminal_calls': total['terminal'],
        'actual_native_physical_callbacks': total['physical'], 'actual_native_crypto_effects': total['crypto'],
        'actual_native_owner_closes': 28, 'actual_native_physical_releases': 28,
        'actual_native_reentrant_refusals': 140, 'actual_unix_peer_exchanges': 42,
        'complete_original_error_comparisons': 28, 'new_native_calls_in_readback': 0}
