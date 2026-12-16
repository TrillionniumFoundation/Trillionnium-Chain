"""Execute real public owned signing calls without reading original outputs.

Only artifact identities use Python hashes. Every key derivation, signature,
self-verification and rejection is performed by the loaded native image.
"""
from __future__ import annotations

import argparse
from collections import Counter
import ctypes as C
import json
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_auth.qualification.api import Result, View, buffer, load
from hia.platform.pq_sign_matrix_cache_v24.contract import (
    CORPUS_CASES, KEY_ID_BYTES, SIGNATURE_BYTES, SPKI_BYTES, identity, need, regular, requests)


def run(image, image_sha256, corpus, output):
    image_raw, corpus_raw = regular(image), regular(corpus)
    need(identity(image_raw)['sha256'] == image_sha256, 'Actual owned image changed')
    cases = requests(corpus_raw)
    need(output.is_absolute() and output.resolve() == output and not output.exists(),
         'Fresh owned-corpus observation directory required')
    output.mkdir(parents=True, mode=0o700)
    (output / 'requests.jsonl').write_bytes(corpus_raw)
    library, functions = load(image)
    # Keep the loaded image and its ABI declarations alive for the full run.
    need(library is not None, 'Native owned image was not loaded')
    live, owners = set(), {}
    counts = Counter()
    rows, timing = [], []
    result = {'schema': 'trnm.pq-sign-matrix-cache-owned-corpus.v24', 'status': 'FAIL',
              'image': identity(image_raw), 'requests': identity(corpus_raw),
              'actual_public_owner_calls': True, 'original_outputs_read': False,
              'host_crypto_callbacks': 0, 'witness_deadline_qualified': False,
              'whole_chain_native': False, 'production_activation': False}
    label = 'initial'
    log = (output / 'native-calls.jsonl').open('x')

    def call(name, *args):
        answer = functions[name](*args)
        counts[name] += 1
        row = {'case': label, 'entry': name}
        if isinstance(answer, Result):
            row.update(status=answer.status, has_value=bool(answer.value))
        elif isinstance(answer, View):
            row.update(size=answer.size, has_data=bool(answer.data))
        else:
            row['value'] = int(answer)
        log.write(json.dumps(row, sort_keys=True) + '\n')
        log.flush()
        return answer

    def own(answer, kind):
        need(answer.status == 0 and answer.value and answer.value not in live,
             'Owned native result missing or aliased')
        live.add(answer.value)
        need(call('kind', answer.value) == kind, 'Owned result kind differs')
        return answer.value

    def drop(value):
        need(value in live and call('drop', value) == 0, 'Actual owned drop failed')
        live.remove(value)

    def view(name, value, width=None):
        answer = call(name, value)
        need(answer.data and (width is None or answer.size == width),
             'Native borrowed view extent differs: ' + name)
        return C.string_at(answer.data, answer.size)

    def owner(seed):
        if seed in owners:
            return owners[seed]
        copied = own(call('seed_copy', buffer(seed), len(seed)), 1)
        public = own(call('public_spki_from_seed', copied), 100)
        spki = view('identity_spki', public, SPKI_BYTES)
        key_id = view('identity_key_id', public, KEY_ID_BYTES)
        key = own(call('signing_from_owned_seed', copied, buffer(key_id)), 2)
        live.remove(copied)
        verifier = own(call('verifier_from_pinned_spki', buffer(spki), len(spki), buffer(key_id)), 3)
        need(view('key_public_spki', key, SPKI_BYTES) == spki
             and view('key_public_key_id', key, KEY_ID_BYTES) == key_id,
             'Actual key owner/public identity differs')
        drop(public)
        owners[seed] = key, verifier, spki, key_id
        return owners[seed]

    def sign(key, message):
        message_buffer = buffer(message)
        began_wall, began_cpu = time.monotonic_ns(), time.process_time_ns()
        answer = functions['sign_exact_message'](key, message_buffer, len(message))
        ended_cpu, ended_wall = time.process_time_ns(), time.monotonic_ns()
        # Timings bracket only the actual owned FFI call, including its native
        # allocation, signing, original self-verifier and complete work wipe.
        counts['sign_exact_message'] += 1
        raw_timing = {'case': label, 'entry': 'sign_exact_message',
                      'status': answer.status, 'has_value': bool(answer.value),
                      'wall_ns': ended_wall - began_wall,
                      'process_cpu_ns': ended_cpu - began_cpu}
        timing.append(raw_timing)
        log.write(json.dumps(raw_timing, sort_keys=True) + '\n')
        log.flush()
        signed = own(answer, 101)
        signature = view('signature_bytes', signed, SIGNATURE_BYTES)
        drop(signed)
        return signature, raw_timing

    def reject(verifier, message, signature):
        error = own(call('verify_exact_message', verifier, buffer(message), len(message),
                         buffer(signature), len(signature)), 255)
        need(call('value_code', error) == 4, 'Actual verifier rejection code changed')
        drop(error)

    try:
        for index, request in enumerate(cases):
            label = index
            seed, message = bytes.fromhex(request['seed']), bytes.fromhex(request['message'])
            key, verifier, spki, key_id = owner(seed)
            signature, first = sign(key, message)
            repeated, second = sign(key, message)
            need(signature == repeated, 'Repeated deterministic signing changed')
            verified = own(call('verify_exact_message', verifier, buffer(message), len(message),
                                buffer(signature), len(signature)), 102)
            need(view('message_authenticated_message', verified, len(message)) == message
                 and view('message_signer_key_id', verified, KEY_ID_BYTES) == key_id,
                 'Actual authenticated message/key differs')
            drop(verified)
            bad_signature = bytes([signature[0] ^ 1]) + signature[1:]
            reject(verifier, message, bad_signature)
            reject(verifier, message + b'\0', signature)
            need(view('key_public_key_id', key, KEY_ID_BYTES) == key_id,
                 'A reused signing key changed identity')
            row = {'case': index, 'code': 0, 'spki': spki.hex(), 'key_id': key_id.hex(),
                   'signature': signature.hex(), 'second_signature_equal': True,
                   'bad_signature_rejected': True, 'wrong_message_rejected': True,
                   'sign_and_selfverify_wall_ns': [first['wall_ns'], second['wall_ns']],
                   'sign_and_selfverify_cpu_ns': [first['process_cpu_ns'], second['process_cpu_ns']]}
            rows.append(row)
            (output / (f'{index:03d}.signature.raw')).write_bytes(signature)
            (output / (f'{index:03d}.repeat-signature.raw')).write_bytes(repeated)
        for key, verifier, _, _ in owners.values():
            drop(verifier)
            drop(key)
        need(not live and len(rows) == CORPUS_CASES and counts['sign_exact_message'] == 100,
             'Incomplete signing corpus or live values remain')
        need(regular(image) == image_raw and regular(corpus) == corpus_raw,
             'Corpus/image changed during actual owned calls')
        result.update(status='OWNED_SIGNING_CORPUS_OBSERVED', cases=len(rows), key_owners=len(owners),
                      actual_signatures=100, negative_signature_checks=100,
                      all_values_released=True, source_interval_unchanged=True)
    except BaseException:
        result['traceback'] = traceback.format_exc()
        raise
    finally:
        log.close()
        result.update(native_calls=sum(counts.values()), call_counts=dict(counts),
                      unreleased_values=len(live), completed_cases=len(rows))
        (output / 'observations.jsonl').write_text(''.join(json.dumps(row, sort_keys=True) + '\n'
                                                         for row in rows))
        (output / 'timings.json').write_text(json.dumps(timing, sort_keys=True, indent=2) + '\n')
        (output / 'result.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--image-sha256', required=True)
    parser.add_argument('--requests', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = run(args.image, args.image_sha256, args.requests, args.output)
    print(json.dumps(report, sort_keys=True))
