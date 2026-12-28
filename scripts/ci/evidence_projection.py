"""Pin the complete host-path redaction delta for each measured campaign.

The pins below are derived from two immutable repository snapshots by
audit_artifact_projection.py. They do not grant current-source qualification.
"""
from hashlib import sha256
import json
import re

# Keys are measured implementation commits. The fingerprint covers the schema,
# commit and every changed relative name, original SHA-256 and published SHA-256.
PROJECTIONS = {
    'ed4d95c3e558ad28b5f3132152704bdf77df5f49': (3, 'b140c83a7c133e7bbedb55988a94ed1a583057a76ef55b8e17a92f72b8ae0bf7'),
    'faf144086067f9b0a301a2b46760164d80fec04e': (14, '15926249c939dfadf40662df64f8de79840e4872e48d69b165b875b66f076543'),
    'dbb1c989342639c4c04366a0d12bc3ecb4760e04': (7, '2059ae611defcd97f7fba5ff8abb5b998e98be0157f5c22525b2ffcaa970ea26'),
    '50e158640d8278ca94dbecb6539dab96c6a9fb84': (5, 'da8686814f1b89048c50f4d2400d31a7d1e507ef8b6d9fd64aceeb6770db7515'),
    'b34561d1ade376512a34fed3fd78938ed2431ecd': (13, 'd9fff5c1062cea0fc21b339c2014b68b9e3295c94fd72cc17a170f548623b01f'),
    'fbe72b70f096d04290b8ef14ac95a4b32cdaf4fb': (10, '0251374c72b0afa9cdd6576da16ad46092e75ac645e36c366dd7b1d006b7b01c'),
    'c2b1ca2503aeca35873d20d1b188689369edc752': (80, '2c2a155d4ebf08f0c83f45240a60be9b2da7cba05f8afe876868a4f47e99e75d'),
    '242906bae4f281c738c60adbd2c053d2ded1eae5': (5, '7157984ade965e97b755738bad061e1230f14ecb8e78dbff0f865761769a6d79'),
    '30b85c34d1be404dcccd9f415286bb43b00f64ea': (6, '8deb6eed9e3cc6c137b6f57c341fc371ecc6e62b0669482fc32e22199a969245'),
}


INVENTORIES = {
    ('ed4d95c3e558ad28b5f3132152704bdf77df5f49', 'pon-client-confirmation-evidence-v1'):
        '02cc42e4d11bd709c8abd7d64459b635a9c330a1003a4d785427b7dbaa4cf02f',
    ('faf144086067f9b0a301a2b46760164d80fec04e', 'pon-native-node-evidence-v1'):
        '41cbbf3fd8f9e47292a78c02361366c8dc5ec951a8934283395bd97e03493a55',
    ('dbb1c989342639c4c04366a0d12bc3ecb4760e04', 'pon-contract-authority-evidence-v1'):
        '7bb43c81deaaa519318765062d88bc9ea3faf5cad808bca9d4e172618bdc87bf',
    ('50e158640d8278ca94dbecb6539dab96c6a9fb84', 'pon-evaluation-evidence-v1'):
        'e8396b2abdecf45d0adbae291675e4cd18680428143500352751f6df6df85f1d',
    ('b34561d1ade376512a34fed3fd78938ed2431ecd', 'pon-native-node-evidence-v1'):
        '19ac424fe4ee69d7fd268de4660e812f75e6b4c6ae6b5f6b55f92fdc50dd2800',
    ('fbe72b70f096d04290b8ef14ac95a4b32cdaf4fb', 'pon-native-session-evidence-v1'):
        '10001e09c4c46ad788ac9d89dbfe16588d4104a582b48e09a9020a4cf0b5ef61',
    ('c2b1ca2503aeca35873d20d1b188689369edc752', 'trnm-public-readiness-evidence-v1'):
        'b82d682c24669784be0fcaa91b61a795b703dd3905c02a6825a066fa7f4a8691',
    ('242906bae4f281c738c60adbd2c053d2ded1eae5', 'pon-invariant-execution-evidence-v3'):
        '87426b1011ca6cdca68fcc061bd3c39ecea0693020ac35f5ea9cc126dfad9195',
    ('30b85c34d1be404dcccd9f415286bb43b00f64ea', 'pon-completion-evidence-v4'):
        '3b21e03bcc9806078e4b79be7ac05179edffc580593f6ce50fdc68626c5860b1',
    ('c2b1ca2503aeca35873d20d1b188689369edc752', 'pon-native-node-evidence-v1'):
        '4619bd6e4f1c8366372f440a2bb2a12a32e5774cbbc8258eb08096a7be184053',
}


def fingerprint(schema, commit, pairs):
    encoded = json.dumps([schema, commit, sorted(pairs)], ensure_ascii=True,
                         separators=(',', ':'), allow_nan=False).encode('ascii')
    return sha256(encoded).hexdigest()


def verify_artifact_hashes(manifest, observed):
    recorded = manifest['files']
    if not recorded or set(observed) != set(recorded):
        raise ValueError('artifact inventory mismatch')
    changed = []
    for name, actual in observed.items():
        expected = recorded[name]
        if any(not isinstance(h, str) or not re.fullmatch('[a-f0-9]{64}', h)
               for h in (actual, expected)):
            raise ValueError('artifact digest shape')
        if actual != expected:
            changed.append((name, expected, actual))
    commit = manifest.get('implementation_commit')
    projected = PROJECTIONS.get(commit)
    if commit == READINESS and manifest.get('schema') == 'pon-native-node-evidence-v1':
        projected = NESTED_BASELINE
    if projected is None:
        if changed:
            raise ValueError('changed artifact outside measured privacy projection')
        return 0
    # Also bind the whole original file map. Rehashing a formerly unchanged
    # file must not be able to retain the same redaction delta.
    schema = manifest['schema']
    if fingerprint(schema, commit, list(recorded.items())) != INVENTORIES.get((commit, schema)):
        raise ValueError('changed artifact inventory')
    key = fingerprint(schema, commit, changed)
    if (len(changed), key) != projected:
        raise ValueError('changed artifact or incomplete privacy projection')
    return len(changed)


# The v1 readiness package also pins a nested native regression from the same
# source commit, with a distinct schema and a separately verified inventory.
READINESS = 'c2b1ca2503aeca35873d20d1b188689369edc752'
NESTED_BASELINE = (4, 'c9450b2ef62b32c5d2bf1d572b55f7fc160e626a99e5fef48f8dd68746ca0077')

# Only executable or case names actually consumed by a historical predicate.
# These are data for comparison. No synthetic pathname is opened or executed.
EXAMPLES = {
    2891: 'pon_execute', 2892: 'pon_work_io',
    3410: 'pon_execute', 3411: 'pon_execute_session', 3412: 'pon_prepared_cost',
    3413: 'pon_work_io', 3164: 'pon_execute', 3165: 'pon_execute_session',
    3166: 'pon_prepared_cost', 3167: 'pon_work_io', 2618: 'pon_execute',
    2619: 'pon_execute_session', 2620: 'pon_work_io', 352: 'pon_execute',
    353: 'pon_execute_session', 354: 'pon_prepared_cost', 355: 'pon_work_io',
}
BASENAMES = {
    2921: 'hot-sender-queries.json', 2922: 'independent-queries.json',
    3168: 'trnm-pon-node', 410: 'python3', 351: 'continuous_pipeline',
    405: 'pipeline-hot-legacy', 407: 'pipeline-hot-protected',
    401: 'pipeline-disjoint4-protected', 403: 'pipeline-growth-protected',
}


def measured_suffix(value):
    """Only interpret whole published tokens. Unknown paths get no inference."""
    if not isinstance(value, str):
        return value
    match = re.fullmatch(r'/redacted/host-path-([0-9]{8})', value)
    if match is None:
        return value
    key = int(match.group(1))
    if key in EXAMPLES:
        return '/release/examples/' + EXAMPLES[key]
    return BASENAMES.get(key, value)


def interpret_commands(report):
    """In-memory command comparison view, after reading the retained record."""
    for row in report['results']:
        command = row['command']
        if isinstance(command, list):
            row['command'] = [measured_suffix(arg) for arg in command]
        env = row.get('environment_overrides')
        if isinstance(env, dict):
            for field in ('TRNM_NATIVE_WORK', 'TRNM_NATIVE_EXECUTOR', 'TRNM_NATIVE_SESSION'):
                if field in env:
                    env[field] = measured_suffix(env[field])
