"""Fixed inputs and comparison rules for the additive V24 signing owner."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

CORPUS_SHA256 = '5c1ee7501184cd33cfcad6711a8a05df104bd57d726cb36909d0a44590bbf883'
CORPUS_BYTES = 34460
CORPUS_CASES = 50
SIGNATURE_BYTES = 3309
SPKI_BYTES = 1974
KEY_ID_BYTES = 32
WORK_BYTES = 162056
STREAMING_OPERATIONS = [8, 9, 10, 7, 9, 10]


def need(value, reason):
    if not value:
        raise ValueError(reason)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'Repeated JSON key: ' + key)
        result[key] = value
    return result


def json_lines(raw):
    return [json.loads(line, object_pairs_hook=unique_keys) for line in raw.splitlines()]


def requests(raw):
    need(identity(raw) == {'bytes': CORPUS_BYTES, 'sha256': CORPUS_SHA256},
         'The complete fixed 50-case signing input changed')
    rows = json_lines(raw)
    need(len(rows) == CORPUS_CASES, 'Incomplete signing input roster')
    for row in rows:
        need(set(row) == {'seed', 'message'}, 'Signing input shape changed')
        seed, message = bytes.fromhex(row['seed']), bytes.fromhex(row['message'])
        need(len(seed) == 32 and len(message) <= 1024, 'Signing fixture extent changed')
    need(len({row['seed'] for row in rows}) == 5, 'Signing key roster changed')
    need(all(len(bytes.fromhex(row['message'])) == 289 for row in rows[:34]),
         'Retained Witness message roster changed')
    return rows


def compare(native, original):
    """Compare full independently produced bytes, never a success count alone."""
    need(len(native) == CORPUS_CASES and len(original) == CORPUS_CASES,
         'Incomplete actual original/native signing observations')
    for index, (actual, reference) in enumerate(zip(native, original)):
        need(actual['case'] == index and actual['code'] == reference['code'] == 0,
             'Signing result/order differs at case ' + str(index))
        for key, width in (('spki', SPKI_BYTES), ('key_id', KEY_ID_BYTES),
                           ('signature', SIGNATURE_BYTES)):
            value = bytes.fromhex(actual[key])
            need(len(value) == width and value == bytes.fromhex(reference[key]),
                 'Complete original/native ' + key + ' differs at case ' + str(index))
        for key in ('bad_signature_rejected', 'wrong_message_rejected'):
            need(actual[key] is True and reference[key] is True,
                 'Required signature check missing at case ' + str(index))
        need(actual['second_signature_equal'] is True,
             'Actual repeated deterministic signing changed at case ' + str(index))
        need(len(actual['sign_and_selfverify_wall_ns']) == 2
             and len(actual['sign_and_selfverify_cpu_ns']) == 2
             and all(type(value) is int and value > 0 for key in
                     ('sign_and_selfverify_wall_ns', 'sign_and_selfverify_cpu_ns')
                     for value in actual[key]),
             'Actual signing timing observation missing at case ' + str(index))
    return {'original_cases': CORPUS_CASES, 'native_cases': CORPUS_CASES,
            'complete_signature_pairs': CORPUS_CASES, 'actual_signatures': 2 * CORPUS_CASES,
            'negative_signature_checks': 2 * CORPUS_CASES}


def regular(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path and path.is_file()
         and not any(parent.is_symlink() for parent in (path, *path.parents)),
         'Canonical regular input required: ' + str(path))
    return path.read_bytes()
