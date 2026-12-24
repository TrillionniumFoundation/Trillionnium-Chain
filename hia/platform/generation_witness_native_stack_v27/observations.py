"""Read native Linux physical observations with cached owned authentication.

The reader makes no native calls. It binds the complete retained V16/V23/V25
audit bytes to independently served Unix exchanges and complete original rows.
It does not invent syscall-by-syscall traces for the direct native provider.
"""
from pathlib import Path
import struct

from hia.platform.generation_witness_owned_transport_v25.binding import need
from hia.platform.generation_witness_owned_transport_v25.observations import (
    ADVANCES, CASES, COMPLETE, CURRENT_POINTS, DIRECTORIES, FALSE_FLAGS, NATIVE_COUNTS,
    ORDER, TRUE_FLAGS, actual_durable_row, durable_checkpoint, exact, le64,
    raw_identity, read_json, retained_audit)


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
    need(all(row.get('error') is None and row['provider'] == 'native-linux-v26'
             and row['read_only_audit'] is True and row['host_callback'] is False for row in effects),
         'A physical effect did not come from the direct native provider audit')
    # Bind every displayed physical input/output to the actual V16 boundary.
    # The observer only copies these bytes; it supplies no physical result.
    actual_effects, pending = [], None
    for event, raw, state in stages:
        if event == 20:
            need(pending is None, 'A native effect overlaps another effect')
            pending = (le64(state, 8), raw)
        elif event == 21:
            need(pending is not None and pending[0] == le64(state, 8), 'A native effect return is unpaired')
            action, request = pending
            pending = None
            if action in (1, 2, 4):
                actual_effects.append((action, request, raw))
    need(pending is None and len(actual_effects) == len(effects), 'A complete physical effect is missing')
    clocks = []
    for row, (action, request, response) in zip(effects, actual_effects):
        exact([row['action'], row['request'], row['response']], [action, request.hex(), response.hex()],
              'The physical observation differs from its retained native ABI bytes')
        need(not {'syscalls', 'start_ns', 'end_ns', 'real_instant_epoch'}.intersection(row),
             'A direct native callback must not be relabelled as a host syscall observation')
        if action == 1:
            need(request == b'' and len(response) == 8, 'Actual native clock extent differs')
            clocks.append(le64(response, 0))
        elif action == 2:
            need(request == b'' and len(response) == 32 and response != bytes(32),
                 'Actual native kernel entropy extent differs')
    need(all(a <= b for a, b in zip(clocks, clocks[1:])), 'Native monotonic clocks moved backwards')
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
    descriptor = transport['typed']
    exact(descriptor, exchange['typed'], 'The actual physical descriptor differs between observers')
    exact({key: descriptor[key] for key in ('kind', 'phase', 'errno', 'sent_bytes', 'received_bytes')},
          {'kind': 0, 'phase': 3, 'errno': 0, 'sent_bytes': 3554, 'received_bytes': 3481},
          'An ordinary exchange did not record complete actual Unix progress')
    need(type(descriptor['observed_ns']) is int and descriptor['observed_ns'] >= clocks[2],
         'The complete native physical observation predates the pre-transport clock')
    if operation == 1:
        need(descriptor['observed_ns'] <= clocks[3],
             'The physical completion timestamp follows the final authenticated Current clock')
    need(exchange['read_only_native_audit'] is True and exchange['host_physical_callback'] is False,
         'The ordinary transcript did not retain a direct native physical exchange')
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
    exact(value['host_physical_callbacks'], 0, 'A Rust physical callback was admitted')
    exact(value['native_physical_provider'], 'v26', 'The physical implementation differs')
    exact(value['cached_signing_profile'], 'v24', 'The owned signing profile differs')
    return {'v16': len(phase_rows), 'v23': 1, 'terminal': 1, 'physical': len(effects), 'crypto': 2}


def scenario(directory, value, candidate, inputs):
    directory = Path(directory)
    exact(read_json(directory / 'result.json'), value, 'The scenario receipt differs from its actual process result')
    exact(value['schema'], 'trnm.witness-owned-linux-cached-normal.v24-v25-v26', 'Wrong ordinary typed transport schema')
    exact(value['status'], 'NORMAL_SCENARIO_PASS', 'The complete actual normal matrix did not pass')
    need(value['candidate'] is candidate and value['native_constructor_handles_composed'] is candidate,
         'The original/native ownership scope differs')
    for flag in TRUE_FLAGS:
        need(value[flag] is True, 'A required actual normal observation is missing: ' + flag)
    for flag in FALSE_FLAGS:
        need(value[flag] is False, 'An ordinary observation overstates its scope: ' + flag)
    exact(value['real_clock'], 'CLOCK_MONOTONIC with immutable native epoch' if candidate else
          'std::time::Instant with immutable epoch', 'The actual selected clock changed')
    for field in ('native_physical_provider', 'cached_native_signing', 'read_only_native_audit'):
        need(value[field] is candidate, 'The native/original implementation boundary differs: ' + field)
    exact(value['host_physical_callback_functions'], 0, 'The candidate uses a host physical function')
    exact(value['independent_peer_supervision_ms'], 5000 if candidate else 250,
          'The independent peer supervision scope changed')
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
        expected_peers = []
        for label, physical_calls, exchanges in (('current-hot', 30, 5), ('state-advancer', 15, 3),
                                                ('current-cold', 12, 2)):
            close = read_json(directory / ('owner-' + label + '.close.json'))
            flags = close['caller_flags_before']
            need(type(flags) is int and flags >= 0, 'The native close lost the caller descriptor')
            exact(close, {'close_status': 0, 'caller_flags_before': flags, 'caller_flags_after': flags,
                'caller_fd_retained_after_native_close': True, 'direct_native_local_transport_release': True,
                'rust_physical_callback_functions': 0, 'physical_calls': physical_calls,
                'actual_native_key_and_verifier_owners': True}, 'The actual direct-provider close differs')
            constructor = read_json(directory / ('owner-' + label + '.constructor.json'))
            exact(constructor, {'status': 0, 'physical_status': 0, 'caller_fd_retained': True,
                'caller_flags': flags, 'direct_native_local_transport_release': True,
                'rust_physical_callback_functions': 0, 'native_cached_signing_owner': True,
                'binding': pin.hex()}, 'The actual direct-provider constructor differs')
            expected_peers.append({'client': label, 'actual_service_exchanges': exchanges,
                                   'peer_eof_after_owner_and_caller_close': True})
        exact(sorted(value['provider_closes'], key=lambda row: row['client']),
              sorted(expected_peers, key=lambda row: row['client']), 'An actual native owned descriptor leaked')
        exact(totals, {'v16': 87, 'v23': 10, 'terminal': 10, 'physical': 57, 'crypto': 20},
              'Actual native calls do not match the complete raw stage roster')
    if not candidate:
        exact(value['provider_closes'], [], 'The original process claims native provider closure')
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
        captured = read_json(gate / backend / 'native-images.json')
        image = observed['builds'][backend]['image']
        exact(captured, {'owner': image, 'provider': image,
            'owner_sealed_memfd': True, 'provider_sealed_memfd': True,
            'direct_native_local_transport_release': True, 'host_physical_callback_functions': 0},
            'The actual sealed owner/provider image bytes differ from the admitted same image')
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
            'actual_native_terminal_calls': total['terminal'], 'actual_native_physical_calls': total['physical'],
            'actual_native_crypto_effects': total['crypto'], 'actual_native_owner_closes': 6,
            'actual_native_service_exchanges': 20, 'actual_original_service_exchanges': 10,
            'actual_service_exchanges': 30, 'actual_cold_reopens': 3,
            'complete_current_and_cas_output_comparisons': 20, 'new_native_calls_in_readback': 0,
            'direct_native_provider_peer_eof_closes': 6, 'host_physical_callback_functions': 0,
            'native_cached_signing_owners': 6}
