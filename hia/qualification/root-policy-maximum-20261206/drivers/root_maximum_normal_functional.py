"""Fresh positive maximum-state observation; not a complete qualification gate.

This helper performs only real key generation, original signing and valid
functional transitions. It does not run tracing, fault controls, old captured
inputs, malformed input tests or any qualification acceptance command.
"""
import hashlib
import itertools
from pathlib import Path
import tempfile

from hia.platform.root_v3.qualify import (Compare, ML_PREFIX, SLH_PREFIX, ROSTER_PREFIX,
    key_id, need, records, save, signatures, words)
from hia.platform.root_v3.qualify_normal import (StateBytes, complete_snapshot,
    intent_bytes, message)


def maximum_functional_cases(elf, original, output):
    output.mkdir(mode=0o700)
    pair = Compare(elf, original, output / 'comparison', seconds=2400)
    openssl = Path(original.env['TRNM_PQ_OPENSSL'])
    signature_count = 0
    successful = 0
    try:
        with tempfile.TemporaryDirectory(prefix='original-max-state-private-', dir=output) as directory:
            private = Path(directory)
            keys, public = {}, []
            for tag, algorithm, prefix, size in ((1, 'ML-DSA-87', ML_PREFIX, 2614),
                                                 (2, 'SLH-DSA-SHA2-256s', SLH_PREFIX, 82)):
                for index in range(3):
                    label = str(tag) + '-' + str(index)
                    path = private / (label + '.der')
                    original.run('max-state-keygen-' + label,
                        [openssl, 'genpkey', '-provider', 'default', '-algorithm', algorithm,
                         '-outform', 'DER', '-out', path], timeout=60)
                    path.chmod(0o600)
                    der = original.run('max-state-public-' + label,
                        [openssl, 'pkey', '-provider', 'default', '-in', path, '-inform', 'DER',
                         '-pubout', '-outform', 'DER'], timeout=60)
                    need(len(der) == size and der.startswith(prefix), 'Noncanonical generated public key')
                    keys[key_id(tag, der)] = path
                    public.append((tag, der))
            public.sort(key=lambda row: (row[0], key_id(*row)))
            ids = [key_id(*row) for row in public]
            wire = ROSTER_PREFIX + records(public)
            save(output / 'public-keys.json', {'wire_hex': wire.hex(), 'key_ids_hex': [key.hex() for key in ids],
                                               'private_keys_retained': False})
            roster = pair.call('fresh-max-state-roster', 1, data=wire, status=0)['result']
            model = StateBytes(wire, bytes(range(1, 65)))
            state = pair.call('fresh-max-state-bootstrap', 17, a=roster, arg=model.now,
                              key=model.scope, data=words(model.expiry), status=0)['result']
            pair.call('drop-external-roster-before-state-growth', 5, a=roster, status=0)
            quorums = list(itertools.product(itertools.combinations(ids[:3], 2), itertools.combinations(ids[3:], 2)))
            last_operation = None
            for index in range(128):
                intent = intent_bytes(index, maximum=True)
                need(len(intent) == 16532, 'Maximum intent encoding width differs')
                statement = model.statement(index, intent)
                selected = [*quorums[index % 9][0], *quorums[index % 9][1]]
                rows = []
                for signer in selected:
                    signature_count += 1
                    signature = original.run('max-state-signature-' + str(signature_count).zfill(4),
                        [original.executable, '--sign', keys[signer]], input=message(statement), timeout=60)
                    need(len(signature) in (4627, 29792), 'Original signature width differs')
                    rows.append((signer, signature))
                budget = pair.budget('max-state-budget-' + str(index), 4)
                operation = model.retain(statement, intent, selected, 100 + index)
                pair.call('fresh-valid-maximum-normal-' + str(index), 22, a=state, b=budget, arg=100 + index,
                          key=message(statement), data=signatures(rows), status=0, expected=operation)
                charged = len(message(statement)) + 8152 + sum(64 + len(signature) for _, signature in rows)
                pair.call('max-state-charges-' + str(index), 8, a=budget, status=0, expected=words(4, charged))
                pair.call('max-state-current-intent-' + str(index), 21, a=state, arg=100 + index,
                          key=operation, status=0, expected=intent)
                if index in (0, 63, 127):
                    complete_snapshot(pair, 'max-state-complete-' + str(index), state, model)
                else:
                    pair.call('max-state-checkpoint-' + str(index), 18, a=state, status=0, expected=model.checkpoint())
                pair.call('max-state-budget-drop-' + str(index), 11, a=budget, status=0)
                successful += 1
                last_operation = operation
                if index % 16 == 15:
                    save(output / 'progress.json', {'successful_original_native_maximum_applies': successful,
                         'actual_original_signatures': signature_count, 'current_canonical_state_bytes': len(model.encode()),
                         'scope': 'positive-functional', 'full_qualification_status': 'NOT_RUN'})
            expected = model.encode()
            need(len(expected) == 2181251, 'True reachable maximum state width differs')
            clone = pair.call('clone-actual-maximum-state', 19, a=state, status=0)['result']
            pair.call('drop-original-maximum-state', 20, a=state, status=0)
            complete_snapshot(pair, 'clone-complete-maximum-state-after-original-drop', clone, model)
            pair.call('clone-final-full-intent', 21, a=clone, arg=227, key=last_operation,
                      status=0, expected=intent_bytes(127, maximum=True))
            pair.call('close-erases-maximum-private-state', 26, status=0)
    finally:
        receipt = pair.finish()
    need(receipt['all_equal'] and not receipt['cleanup_errors'], 'Maximum-state functional comparison incomplete')
    return {'comparison': receipt, 'scope': 'positive-functional', 'full_qualification_status': 'NOT_RUN',
            'successful_original_native_maximum_applies': successful, 'actual_original_signatures': signature_count,
            'canonical_state_bytes': len(model.encode()), 'complete_snapshot_windows': 34,
            'maximum_intent_bytes': 16532, 'private_keys_retained': False,
            'canonical_state_sha256': hashlib.sha256(model.encode()).hexdigest()}
