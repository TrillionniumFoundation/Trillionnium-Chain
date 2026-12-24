"""Read fixed errors through the actual cached native Linux Witness stack.

The reader binds raw V16/V23/V25 states, direct native physical prefixes,
independent Unix peers and per-process descriptor lifecycles. It executes no
candidate code and invents no syscall trace for the native provider.
"""
from pathlib import Path
import struct

from hia.platform.generation_witness_optimized_native_stack_v30.binding import identity, need
from hia.platform.generation_witness_owned_transport_v25.observations import (
    COMPLETE, actual_durable_row, durable_checkpoint, exact, le64, raw_identity,
    read_json, retained_audit)
from hia.platform.generation_witness_owned_transport_v25.error_observations import (
    MODES, ROSTER, EMPTY_DECISION, raw_file, original_error, followups)


def descriptor_lifecycle(directory):
    captured = read_json(directory / 'owner-failure.descriptors.json')
    exact(sorted(captured), sorted(['schema', 'status', 'socket_device', 'socket_inode',
          'caller_fd', 'readonly_procfs_fstat', 'inside_request_timing', 'stages']),
          'The complete direct native descriptor evidence fields changed')
    exact(captured['schema'], 'trnm.witness-native-linux-descriptor-lifecycle.v30',
          'Wrong native descriptor lifecycle schema')
    need(captured['status'] == 'PASS' and captured['readonly_procfs_fstat'] is True
         and captured['inside_request_timing'] is False,
         'Actual descriptor lifetime was not independently observed outside request timing')
    device, inode, caller = (captured[name] for name in ('socket_device', 'socket_inode', 'caller_fd'))
    need(type(device) is int and device >= 0 and type(inode) is int and inode > 0
         and type(caller) is int and caller >= 0, 'The actual caller socket identity is incomplete')
    phases = ('before_constructor', 'after_constructor', 'after_native_close', 'after_caller_drop')
    expected_counts = (1, 2, 1, 0)
    exact([row['phase'] for row in captured['stages']], list(phases),
          'A native descriptor lifecycle phase is missing or reordered')
    for row, phase, count in zip(captured['stages'], phases, expected_counts):
        exact(sorted(row), ['count', 'fds', 'phase'], 'The actual descriptor stage fields changed')
        fds = row['fds']
        need(type(fds) is list and all(type(fd) is int and fd >= 0 for fd in fds)
             and fds == sorted(set(fds)) and type(row['count']) is int and row['count'] == len(fds) == count,
             'A native owned socket descriptor leaked, vanished early or was counted twice')
        exact(read_json(directory / ('owner-failure.descriptors.' + phase + '.json')), row,
              'The original independently retained descriptor stage differs')
        if count == 1:
            exact(fds, [caller], 'Native ownership consumed the independently retained caller descriptor')
        elif count == 2:
            need(caller in fds and len(set(fds) - {caller}) == 1, 'The native provider did not own one distinct duplicate')
        else:
            exact(fds, [], 'A socket descriptor survived native close and caller drop')
    return captured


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
    exact([row['action'] for row in effects], [1, 1, 2, 1, 4],
          'The fixed error-domain native physical order changed')
    stages = retained_audit(directory, read_json(directory / 'audit.json'))
    # The physical prefix and the V16 effect result have different meanings.
    # V23 retains actual partial bytes; a failed effect passes zero bytes to V16.
    actual_effects, pending = [], None
    for event, raw, state in stages:
        if event == 20:
            need(pending is None, 'Overlapping native effects in an error request')
            pending = (le64(state, 8), raw)
        elif event == 21:
            need(pending is not None and pending[0] == le64(state, 8),
                 'An actual native error effect return is unpaired')
            action, request_bytes = pending
            pending = None
            if action in (1, 2, 4):
                actual_effects.append((action, request_bytes, raw))
    need(pending is None and len(actual_effects) == len(effects),
         'A real error-domain physical effect is missing')
    physical_stages = [item for item in stages if item[0] in (230, 231)]
    need(len(physical_stages) == 2 and physical_stages[0][0] == 230 and physical_stages[1][0] == 231,
         'The typed native physical observation was repeated or omitted')
    typed_raw = physical_stages[0][1]
    need(len(typed_raw) >= 96 and len(typed_raw) == 96 + le64(typed_raw, 88)
         and le64(typed_raw, 88) == received and len(typed_raw) <= 3577,
         'The actual typed result extent differs from its physical prefix')
    clocks = []
    for row, (action, request_bytes, response_bytes) in zip(effects, actual_effects):
        need(row['provider'] == 'native-linux-v26' and row['read_only_audit'] is True
             and row['host_callback'] is False,
             'A direct native error result was replaced by a host physical callback')
        need(not {'syscalls', 'start_ns', 'end_ns', 'real_instant_epoch'}.intersection(row),
             'Direct native I/O cannot claim a fabricated host syscall trace')
        exact([row['action'], row['request']], [action, request_bytes.hex()],
              'The physical input changed from the retained native ABI')
        if action == 4:
            exact(row['response'], typed_raw[96:].hex(), 'The actual physical prefix changed')
            exact(row['v16_effect_response'], response_bytes.hex(),
                  'The V16 effect result differs from its actual native audit')
            need(response_bytes == (typed_raw[96:] if kind == 0 else b''),
                 'An incomplete physical result was forwarded to V16 authentication')
        else:
            exact(row['response'], response_bytes.hex(), 'The actual local native effect changed')
        if action == 1:
            need(request_bytes == b'' and len(response_bytes) == 8, 'The actual native clock extent changed')
            clocks.append(le64(response_bytes, 0))
        elif action == 2:
            need(request_bytes == b'' and len(response_bytes) == 32 and response_bytes != bytes(32),
                 'The actual native kernel entropy extent changed')
    need(all(a <= b for a, b in zip(clocks, clocks[1:])), 'Native monotonic clocks moved backwards')
    until = clocks[0] + 250_000_000
    need(len(clocks) == 3 and all(now < until for now in clocks[1:]),
         'The original immutable 250 ms request budget changed')
    transport = effects[4]
    exact(value['physical'], [transport], 'The physical error differs between retained observations')
    descriptor = transport['typed']
    exact(descriptor, exchange['typed'], 'The native Unix result differs between observers')
    exact({key: descriptor[key] for key in ('kind', 'phase', 'errno', 'sent_bytes', 'received_bytes')},
          {'kind': kind, 'phase': phase, 'errno': errno, 'sent_bytes': sent, 'received_bytes': received},
          'Native Unix classification or partial progress changed')
    need(transport['typed_callback'] is True and type(descriptor['observed_ns']) is int
         and descriptor['observed_ns'] >= clocks[2],
         'The typed completion predates the actual native pre-transport clock')
    if kind == 1:
        need(descriptor['observed_ns'] >= until, 'The deadline was reported before it elapsed')
    else:
        need(descriptor['observed_ns'] < until, 'A non-deadline result exceeded the original budget')
    exact(exchange.get('error'), descriptor if kind else None,
          'The native error transcript does not preserve the physical result')
    need(exchange['read_only_native_audit'] is True and exchange['host_physical_callback'] is False,
         'The error transcript lost its direct native implementation boundary')
    wire, reply = bytes.fromhex(exchange['request']), bytes.fromhex(exchange['reply'])
    need(transport['request'] == (until.to_bytes(8, 'little') + wire).hex()
         and transport['response'] == reply.hex() and len(reply) == received,
         'The actual signed request, physical prefix or absolute deadline changed')
    need(wire[213:245] == bytes.fromhex(effects[2]['response']),
         'The signed challenge differs from actual native kernel entropy')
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
    required = {'schema': 'trnm.witness-native-linux-typed-unix-errors.v30', 'status': 'UNIX_TYPED_ERRORS_PASS',
        'candidate': candidate, 'fixed_cases': 14, 'no_adaptive_retries': True, 'fake_clocks': False,
        'real_clock': 'CLOCK_MONOTONIC with immutable native epoch' if candidate else
                      'std::time::Instant with immutable epoch', 'original_max_exchange_ns': 250_000_000,
        'current_and_advance_original_none_only': True, 'inherited_deadline_migrated': False,
        'late_receipt_timing_experiment': False, 'actual_write_zero_qualified': False,
        'all_error_domains_qualified': False, 'production_syscall_provider_retired': False,
        'whole_chain_native': False, 'native_physical_provider': candidate,
        'cached_native_signing': candidate, 'read_only_native_audit': candidate,
        'host_physical_callback_functions': 0}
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
            flags = close['caller_flags_before']
            need(type(flags) is int and flags >= 0, 'The actual native close lost its caller descriptor')
            exact(close, {'close_status': 0, 'caller_flags_before': flags, 'caller_flags_after': flags,
                'caller_fd_retained_after_native_close': True, 'direct_native_local_transport_release': True,
                'rust_physical_callback_functions': 0, 'physical_calls': 5,
                'actual_native_key_and_verifier_owners': True},
                'The actual direct native error-owner close differs')
            constructor = read_json(entry / 'owner-failure.constructor.json')
            exact(constructor, {'status': 0, 'physical_status': 0, 'caller_fd_retained': True,
                'caller_flags': flags, 'direct_native_local_transport_release': True,
                'rust_physical_callback_functions': 0, 'native_cached_signing_owner': True,
                'binding': pin.hex()}, 'The actual native error-owner constructor differs')
            descriptor_lifecycle(entry)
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
        captured = read_json(gate / (backend + '-errors') / 'native-images.json')
        image = observed['builds'][backend]['image']
        exact(captured, {'owner': image, 'provider': image,
            'owner_sealed_memfd': True, 'provider_sealed_memfd': True,
            'direct_native_local_transport_release': True, 'host_physical_callback_functions': 0},
            'A fixed error process loaded another owner or physical provider image')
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
        'actual_native_physical_calls': total['physical'], 'actual_native_crypto_effects': total['crypto'],
        'actual_native_owner_closes': 28, 'actual_native_physical_releases': 28,
        'actual_native_descriptor_lifecycles': 28, 'actual_unix_peer_exchanges': 42,
        'host_physical_callback_functions': 0, 'native_cached_signing_owners': 28,
        'complete_original_error_comparisons': 28, 'new_native_calls_in_readback': 0}
