"""Observe actual public owner capacity, every allocation refusal and full wipe."""
from pathlib import Path
import argparse
import ctypes as C
import hashlib
import json
import lzma
import struct
import sys
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_auth.qualification.api import U, buffer, load
from hia.platform.pq_sign_matrix_cache_v24.authoring.derive_owned import need


def run(image, image_sha256, output):
    need(hashlib.sha256(image.read_bytes()).hexdigest() == image_sha256, 'Test image changed')
    need(not output.exists() and output.is_absolute() and output.resolve() == output,
         'Fresh observation output required')
    output.mkdir(parents=True, mode=0o700)
    lib, api = load(image)
    signatures = {'trnm_pq_test_stat': (U, [U]), 'trnm_pq_test_fail_after': (None, [U]),
                  'trnm_pq24_extent_count': (U, []), 'trnm_pq24_extent_row': (U, [U, U]),
                  'trnm_pq24_extent_poison': (None, [U]), 'trnm_pq24_extent_probe': (None, [U])}
    functions = {}
    for name, (result, arguments) in signatures.items():
        function = getattr(lib, name)
        function.restype, function.argtypes = result, arguments
        functions[name] = function
    stat = functions['trnm_pq_test_stat']
    fail = functions['trnm_pq_test_fail_after']
    count = functions['trnm_pq24_extent_count']
    at = functions['trnm_pq24_extent_row']
    report = {'schema': 'trnm.pq-sign-matrix-cache-owned-lifecycle.v24', 'status': 'FAIL',
              'image_sha256': image_sha256, 'calls': [], 'extent_rows': [],
              'allocator_is_test_observer_only': True, 'actual_hia_business_execution': True,
              'full_authentication_qualified': False, 'whole_chain_native': False,
              'register_stack_or_constant_time_qualified': False}
    live = set()

    def snapshot():
        return [stat(i) for i in range(9)]

    def call(name, *arguments):
        before, extent_before = snapshot(), count()
        answer = api[name](*arguments)
        row = {'entry': name, 'allocator_before': before, 'allocator_after': snapshot(),
               'extent_before': extent_before, 'extent_after': count()}
        if hasattr(answer, 'status'):
            row.update(status=answer.status, has_value=bool(answer.value))
        elif hasattr(answer, 'size'):
            row.update(size=answer.size, has_data=bool(answer.data))
        else:
            row['value'] = answer
        report['calls'].append(row)
        return answer

    def own(answer, kind):
        need(answer.status == 0 and answer.value and answer.value not in live, 'Owned result missing')
        live.add(answer.value)
        need(call('kind', answer.value) == kind, 'Result kind differs')
        return answer.value

    def drop(value):
        need(value in live and call('drop', value) == 0, 'Owned drop failed')
        live.remove(value)

    def view(name, owner):
        observed = call(name, owner)
        need(observed.data, 'Public view missing')
        return C.string_at(observed.data, observed.size)

    try:
        need(snapshot() == [0] * 9, 'Observer did not start clean')
        functions['trnm_pq24_extent_probe'](0)
        need(snapshot() == [1, 1, 0, 0, 0, 0, 1, 3, 162053], 'Tail dirty positive control failed')
        functions['trnm_pq24_extent_probe'](1)
        baseline = snapshot()
        need(baseline == [2, 2, 0, 0, 0, 0, 1, 3, 324109], 'Full-tail clean control failed')
        report['observer_baseline'] = baseline
        functions['trnm_pq24_extent_poison'](1)
        seed = own(call('seed_copy', buffer(bytes(32)), 32), 1)
        public = own(call('public_spki_from_seed', seed), 100)
        spki, key_id = view('identity_spki', public), view('identity_key_id', public)
        key = own(call('signing_from_owned_seed', seed, buffer(key_id)), 2)
        live.remove(seed)
        verifier = own(call('verifier_from_pinned_spki', buffer(spki), len(spki), buffer(key_id)), 3)
        message = b'V24 real owner work capacity and complete cleanup'
        (output / 'message.raw').write_bytes(message)
        signatures_seen = []
        for ordinal in range(2):
            signed = own(call('sign_exact_message', key, buffer(message), len(message)), 101)
            signature = view('signature_bytes', signed)
            need(len(signature) == 3309, 'Actual ML-DSA-65 signature width differs')
            signatures_seen.append(signature)
            (output / ('signature-' + str(ordinal) + '.raw')).write_bytes(signature)
            verified = own(call('verify_exact_message', verifier, buffer(message), len(message),
                                buffer(signature), len(signature)), 102)
            need(view('message_authenticated_message', verified) == message, 'Real signature verification failed')
            drop(verified)
            drop(signed)
        need(signatures_seen[0] == signatures_seen[1], 'Repeated deterministic signing changed')
        failures = []
        for ordinal in range(1, 5):
            before = snapshot()
            fail(ordinal)
            answer = call('sign_exact_message', key, buffer(message), len(message))
            fail(0)
            after = snapshot()
            need(answer.status == 103 and not answer.value and after[2:4] == before[2:4]
                 and after[0] - before[0] == ordinal and after[1] - before[1] == ordinal - 1
                 and after[4] == before[4] + 1, 'Signing allocation failure leaked or changed borrow')
            failures.append({'entry': 'sign_exact_message', 'ordinal': ordinal})
            need(view('key_public_key_id', key) == key_id, 'Immutable signing owner changed after refusal')
        for ordinal in range(1, 5):
            temporary = own(call('seed_copy', buffer(bytes(32)), 32), 1)
            before = snapshot()
            fail(ordinal)
            answer = call('signing_from_owned_seed', temporary, buffer(key_id))
            fail(0)
            live.remove(temporary)
            after = snapshot()
            need(answer.status == 103 and not answer.value and after[2] == before[2] - 1
                 and after[3] == before[3] - 64 and after[0] - before[0] == ordinal
                 and after[1] - before[1] == ordinal and after[4] == before[4] + 1,
                 'Failed constructor did not consume exactly its seed')
            failures.append({'entry': 'signing_from_owned_seed', 'ordinal': ordinal})
        for pin in (None, bytes(32)):
            temporary = own(call('seed_copy', buffer(bytes(32)), 32), 1)
            before = snapshot()
            answer = call('signing_from_owned_seed', temporary, None if pin is None else buffer(pin))
            live.remove(temporary)
            if pin is None:
                need(answer.status == 104 and not answer.value, 'Null-pin refusal changed')
            else:
                error = own(answer, 255)
                need(call('value_code', error) == 3, 'Actual pin mismatch error changed')
                drop(error)
            after = snapshot()
            need(after[2] == before[2] - 1 and after[3] == before[3] - 64, 'Refusal retained consumed seed')
        cases = json.loads(lzma.decompress((ROOT / 'hia/platform/pq_auth/qualification/cases.json.xz').read_bytes()))
        fixture = next(row['original'] for row in cases if row['label'] == 'sign-statement')
        fields = fixture['expected']
        need(bytes.fromhex(fields['signer_key_id']) == key_id, 'Fixed request signer differs from actual key')
        expected = bytes([fields['purpose']]) + bytes(7) + b''.join(bytes.fromhex(fields[key])
            for key in ('network', 'owner_context', 'signer_key_id')) + struct.pack('<4Q',
            *(fields[key] for key in ('owner_generation', 'operation_sequence', 'expires_at', 'now')))
        statement, payload = bytes.fromhex(fixture['statement']), bytes.fromhex(fixture['payload'])
        start = count()
        frame = own(call('sign_statement', key, buffer(statement), len(statement), buffer(expected),
                         buffer(payload), len(payload)), 103)
        wire = view('signed_frame_bytes', frame)
        verified = own(call('verify_frame', verifier, buffer(wire), len(wire), buffer(expected),
                            buffer(payload), len(payload)), 104)
        need(view('frame_authenticated_statement', verified) == statement, 'Real streaming roundtrip changed')
        # Frozen PQ authority operations are 8 = seed_statement (sign) and
        # 7 = native_frame (verify).  The original maximum-8/maximum-7 corpus
        # and native_cases.py use that same mapping.  Observe each actual call;
        # do not infer success from the six-call total alone.
        original_operations = {row['label']: row['original']['op'] for row in cases
                               if row['label'] in ('maximum-8', 'maximum-7')}
        need(original_operations == {'maximum-8': 'seed_statement',
                                     'maximum-7': 'native_frame'},
             'Frozen original streaming-operation mapping changed')
        streaming_operations = [at(i, 0) for i in range(start, count())]
        report['streaming_auth_operations'] = streaming_operations
        report['original_streaming_operations'] = original_operations
        need(streaming_operations == [8, 9, 10, 7, 9, 10],
             'Actual three-call signing/verification loop was not exercised')
        drop(verified)
        drop(frame)
        for value in (verifier, key, public):
            drop(value)
        final = snapshot()
        rows = [[at(i, field) for field in range(8)] for i in range(count())]
        need(not live and final[2:4] == [0, 0] and final[5:8] == baseline[5:8]
             and final[0] == final[1] + 8 and final[4] == 8, 'Actual native allocation leak or incomplete wipe')
        need(rows and all(row[1:3] == [162056, 98304] and row[3] == 0 and row[6] == 0 for row in rows),
             'Private capacity, fresh zero allocation or HIA cache wipe differs')
        need(sum(row[7] for row in rows) > 0 and all(row[7] == (0 if row[5] == 256 else 3) for row in rows),
             'Caller tail-wipe markers were not observed')
        report.update(status='OWNED_CAPACITY_LIFECYCLE_PASS', allocation_failures=failures,
            final_stats=final, extent_rows=rows, full_tail_markers_cleared=sum(row[7] for row in rows),
            actual_private_auth_calls=len(rows), seed_consumption_refusals=6,
            actual_streaming_auth_calls=6, all_allocations_released=True,
            complete_162056_byte_work_wipe_observed=True)
        return report
    except BaseException:
        report['traceback'] = traceback.format_exc()
        raise
    finally:
        report['extent_rows'] = [[at(i, field) for field in range(8)] for i in range(count())]
        report['final_stats'] = snapshot()
        report['unreleased_handles'] = len(live)
        (output / 'result.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--image-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.image, args.image_sha256, args.output), sort_keys=True))
