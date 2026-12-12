"""Genuine original/native Revoke transitions and retained authorization custody."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import tempfile
import time
import traceback

from .build import Build, compose, digest, identity
from .original import Original
from .physical import TracedSession, carrier_exact
from .qualify import (Compare, ML_PREFIX, SLH_PREFIX, ROSTER_PREFIX, framed,
                      key_id, need, records, save, signatures, words)
from .qualify_normal import (StateBytes, be64, blob, complete_snapshot, intent_bytes,
                             message, replace)
from .qualify_state import canonical
from .verify import compare_streams


class RevocationState(StateBytes):
    """Independent public encoding; never supplied to the private owner."""
    def __init__(self, wire, scope, now=90, expiry=1000):
        super().__init__(wire, scope, now, expiry)
        self.revoked = set()

    def encode(self):
        return (b'TRNM/RootRecovery/State/v3\0' + self.scope + be64(1) + be64(self.sequence)
                + be64(self.now) + blob(self.policy) + struct.pack('>I', len(self.nonces))
                + b''.join(sorted(self.nonces)) + struct.pack('>I', len(self.revoked))
                + b''.join(sorted(self.revoked)) + struct.pack('>I', len(self.entries))
                + b''.join(key + self.entries[key] for key in sorted(self.entries)))

    def revoke_statement(self, index, keys, *, nonce=None, valid_from=100, expires=500):
        header = self.statement(index, b'', nonce=nonce, valid_from=valid_from, expires=expires)[:235]
        return header + b'\x03' + bytes([len(keys)]) + b''.join(keys)

    def revoke(self, statement, keys, now):
        need(len(keys) == len(set(keys)) and not self.revoked.intersection(keys),
             'Independent expected revocations must be new distinct identities')
        self.revoked.update(keys)
        self.sequence += 1
        self.now = now
        self.nonces.append(statement[187:219])
        return operation_id(statement)


def operation_id(statement):
    return hashlib.sha512(framed(b'TRNM/RootV3/Operation/v3\0', [statement])).digest()


def charge(statement, rows):
    return len(message(statement)) + 8152 + sum(64 + len(signature) for _, signature in rows)


def separated_keys(ids, tags):
    """Select interior opposite-suite keys with a gap for a later sorted merge."""
    ordered = sorted(ids)
    for first in range(1, 4):
        for second in range(first + 2, 5):
            if tags[ordered[first]] != tags[ordered[second]]:
                return ordered[first], ordered[second]
    raise AssertionError('Six keys with two groups of three lack separated opposite-suite keys')


def revoke_cases(elf, original, output):
    output.mkdir(mode=0o700)
    pair = Compare(elf, original, output / 'comparison', seconds=900)
    openssl = Path(original.env['TRNM_PQ_OPENSSL'])
    signature_count = 0
    normal_successes = 0
    revoke_successes = 0
    insertion_positions = set()
    fixture = None
    try:
        with tempfile.TemporaryDirectory(prefix='original-revoke-private-', dir=output) as directory:
            private = Path(directory)
            keys = {}
            public = []
            for tag, algorithm, prefix, size in ((1, 'ML-DSA-87', ML_PREFIX, 2614),
                                                  (2, 'SLH-DSA-SHA2-256s', SLH_PREFIX, 82)):
                for index in range(3):
                    label = str(tag) + '-' + str(index)
                    path = private / (label + '.der')
                    original.run('revoke-keygen-' + label,
                        [openssl, 'genpkey', '-provider', 'default', '-algorithm', algorithm,
                         '-outform', 'DER', '-out', path], timeout=60)
                    path.chmod(0o600)
                    der = original.run('revoke-public-' + label,
                        [openssl, 'pkey', '-provider', 'default', '-in', path, '-inform', 'DER',
                         '-pubout', '-outform', 'DER'], timeout=60)
                    need(len(der) == size and der.startswith(prefix), 'Noncanonical actual public key')
                    keys[key_id(tag, der)] = path
                    public.append((tag, der))
            public.sort(key=lambda row: (row[0], key_id(*row)))
            ids = [key_id(*row) for row in public]
            tags = {key_id(*row): row[0] for row in public}
            wire = ROSTER_PREFIX + records(public)
            first_key, second_key = separated_keys(ids, tags)
            save(output / 'public-keys.json', {
                'wire_hex': wire.hex(), 'key_ids_hex': [value.hex() for value in ids],
                'first_revoked_hex': first_key.hex(), 'second_revoked_hex': second_key.hex(),
                'private_keys_retained': False})

            def quorum(current, *, required=()):
                chosen = []
                for tag in (1, 2):
                    available = [value for value in ids if tags[value] == tag and value not in current.revoked]
                    must = [value for value in required if tags[value] == tag]
                    need(len(available) >= 2 and all(value in available for value in must),
                         'Fixture lacks the actual current dual quorum')
                    chosen.extend(must + [value for value in available if value not in must][:2 - len(must)])
                need(len(chosen) == 4 and len(set(chosen)) == 4, 'Fixture quorum shape differs')
                return chosen

            def sign(statement, selected):
                nonlocal signature_count
                rows = []
                for signer in selected:
                    signature_count += 1
                    signature = original.run('revoke-signature-' + str(signature_count).zfill(4),
                        [original.executable, '--sign', keys[signer]], input=message(statement), timeout=60)
                    need(len(signature) == (4627 if tags[signer] == 1 else 29792),
                         'Actual signer returned the wrong suite width')
                    rows.append((signer, signature))
                return rows

            roster = pair.call('actual-roster', 1, data=wire, status=0)['result']
            model = RevocationState(wire, bytes(range(1, 65)))
            state = pair.call('actual-state-bootstrap', 17, a=roster, arg=model.now, key=model.scope,
                              data=words(model.expiry), status=0)['result']
            need(canonical(model.scope, model.now, model.expiry, wire) == (model.checkpoint(), model.encode()),
                 'Independent initial canonical models differ')
            complete_snapshot(pair, 'initial-complete-state', state, model)
            initial = copy.deepcopy(model)
            first_statement = model.revoke_statement(10000, sorted(ids))
            selected = quorum(model, required=(first_key, second_key))
            good = sign(first_statement, selected)
            fixture = {'wire': wire, 'scope': model.scope, 'bootstrap_now': model.now,
                'expiry': model.expiry, 'statement': first_statement, 'rows': good,
                'before': model.encode(), 'checkpoint': model.checkpoint(), 'now': 100}

            def failure(name, statement, rows, expected_status, *, now=100, maximum=16,
                        cancel=False, spent=False, owner=state, current=model, supplied=None, op=23):
                budget = pair.budget(name + '-budget', maximum)
                if cancel:
                    pair.call(name + '-cancel', 9, a=budget, status=0)
                pair.call(name, op, a=owner, b=budget, arg=now, key=message(statement),
                          data=signatures(rows) if supplied is None else supplied, status=expected_status)
                pair.call(name + '-retained-charges', 8, a=budget, status=0,
                          expected=words(4 if spent else 0, charge(statement, rows) if spent else 0))
                complete_snapshot(pair, name + '-unchanged-state', owner, current)
                pair.call(name + '-drop-budget', 11, a=budget, status=0)

            # Transport admission and the actual original decoder are distinct.
            transport_budget = pair.budget('transport-budget', 4)
            for label, arguments, code in (
                ('unknown-state', dict(a=999999, b=transport_budget, key=message(first_statement)), 65),
                ('wrong-state-kind', dict(a=roster, b=transport_budget, key=message(first_statement)), 68),
                ('unknown-budget', dict(a=state, b=999999, key=message(first_statement)), 65),
                ('wrong-budget-kind', dict(a=state, b=roster, key=message(first_statement)), 68),
                ('missing-approval-frame', dict(a=state, b=transport_budget, key=b''), 64),
                ('short-approval-frame', dict(a=state, b=transport_budget, key=message(first_statement)[:31]), 64),
                ('approval-domain', dict(a=state, b=transport_budget, key=b'X' + message(first_statement)[1:]), 64),
                ('approval-length', dict(a=state, b=transport_budget,
                     key=replace(message(first_statement), 24, be64(len(first_statement) + 1))), 64),
            ):
                pair.call('revoke-transport-' + label, 23, arg=100, data=signatures(good), status=code, **arguments)
            pair.call('transport-did-not-charge', 8, a=transport_budget, status=0, expected=words(0, 0))
            complete_snapshot(pair, 'transport-did-not-mutate', state, model)
            pair.call('drop-transport-budget', 11, a=transport_budget, status=0)

            unknown = b'\xff' * 64
            need(unknown not in ids, 'Unknown-key test identity accidentally belongs to roster')
            ordered = sorted(ids)
            for label, statement, code in (
                ('empty-revocation-count', model.revoke_statement(10001, []), 102),
                ('seven-revocation-count', model.revoke_statement(10002, sorted(ids + [unknown])), 102),
                ('zero-revocation-key', model.revoke_statement(10003, [bytes(64)]), 102),
                ('duplicate-revocation-key', model.revoke_statement(10004, [first_key, first_key]), 102),
                ('descending-revocation-keys', model.revoke_statement(10005, [ordered[1], ordered[0]]), 102),
                ('trailing-revocation-byte', first_statement + b'x', 101),
                ('statement-domain', b'X' + first_statement[1:], 101),
                ('unknown-action', replace(first_statement, 235, b'\x00'), 101),
                ('normal-action-on-revoke-lane', model.statement(10006, intent_bytes(10006)), 69),
                ('rotate-action-on-revoke-lane', replace(first_statement, 235, b'\x02'), 69),
                ('recover-action-on-revoke-lane', replace(first_statement, 235, b'\x04'), 69),
                ('policy-action-on-revoke-lane', replace(first_statement, 235, b'\x05'), 69),
                ('zero-scope', replace(first_statement, 43, bytes(64)), 103),
                ('zero-generation', replace(first_statement, 107, bytes(8)), 103),
                ('zero-sequence', replace(first_statement, 115, bytes(8)), 103),
                ('zero-predecessor', replace(first_statement, 123, bytes(64)), 103),
                ('zero-nonce', replace(first_statement, 187, bytes(32)), 103),
                ('invalid-time-range', replace(first_statement, 219, be64(500)), 103),
                ('nonmember-target', model.revoke_statement(10007, [unknown]), 106),
                ('mixed-member-nonmember-target', model.revoke_statement(10008, sorted([first_key, unknown])), 106),
                ('context-before-nonmember', replace(model.revoke_statement(10009, [unknown]), 43, b'x' * 64), 103),
                ('header-before-key-policy', replace(model.revoke_statement(10010, [bytes(64)]), 43, bytes(64)), 103),
                ('decode-policy-before-nonzero-context', replace(model.revoke_statement(10011, [bytes(64)]), 43, b'x' * 64), 102),
                ('count-policy-before-zero-context', replace(model.revoke_statement(10012, []), 43, bytes(64)), 102),
            ):
                failure(label, statement, good, code)
            for length in (0, 1, 42, 43, 106, 107, 114, 115, 122, 123, 186, 187,
                           218, 219, 226, 227, 234, 235, 236, 237, 238, 299, 300,
                           301, 556, 620):
                failure('truncated-statement-' + str(length), first_statement[:length], good, 101)
            failure('oversized-statement', first_statement + bytes(32769 - len(first_statement)), good, 101)
            for label, now in (('before-floor', 89), ('before-valid-from', 99),
                               ('exclusive-statement-expiry', 500), ('exclusive-policy-expiry', 1000)):
                failure(label, first_statement, good, 104, now=now)
            failure('expiry-before-nonmember-target', model.revoke_statement(10013, [unknown]), good, 104, now=1000)
            failure('cancel-before-context', replace(first_statement, 43, b'x' * 64), good, 211, cancel=True)
            failure('decode-policy-before-cancel', model.revoke_statement(10014, [bytes(64)]), good, 102, cancel=True)
            failure('decode-codec-before-cancel', first_statement[:-1], good, 101, cancel=True)
            failure('cancel-before-envelope-shape', first_statement, [good[0], good[0], *good[2:]], 211, cancel=True)
            failure('short-signature-record', first_statement, good, 64, supplied=signatures(good)[:-1])
            failure('trailing-signature-record', first_statement, good, 64, supplied=signatures(good) + b'x')
            failure('duplicate-approvers', first_statement, [good[0], good[0], *good[2:]], 101)
            failure('zero-approver', first_statement, [(bytes(64), good[0][1]), *good[1:]], 101)
            failure('envelope-shape-before-context', replace(first_statement, 43, b'x' * 64),
                    [good[0], good[0], *good[2:]], 101)
            failure('invalid-envelope-signature-length', first_statement, [(good[0][0], good[0][1][:-1]), *good[1:]], 101)
            failure('unknown-approver', first_statement, [(unknown, good[0][1]), *good[1:]], 208, spent=True)
            failure('wrong-suite-signature-width', first_statement, [(good[0][0], bytes(29792)), *good[1:]], 209, spent=True)
            failure('attempt-bound-keeps-charges', first_statement, good, 211, maximum=3, spent=True)
            for index in range(4):
                bad = list(good)
                signer, signature = bad[index]
                at = len(signature) // 2
                bad[index] = (signer, replace(signature, at, bytes([signature[at] ^ 1])))
                failure('actual-invalid-signature-' + str(index), first_statement, bad, 210, spent=True)

            def apply_revoke(name, owner, current, statement, revoked_keys, rows, now):
                nonlocal revoke_successes
                before = sorted(current.revoked)
                for key in revoked_keys:
                    if before:
                        insertion_positions.add('first' if key < before[0] else 'last' if key > before[-1] else 'middle')
                budget = pair.budget(name + '-exact-budget', 4)
                operation = operation_id(statement)
                pair.call(name, 23, a=owner, b=budget, arg=now, key=message(statement),
                          data=signatures(list(reversed(rows))), status=0, expected=operation)
                pair.call(name + '-actual-charge', 8, a=budget, status=0, expected=words(4, charge(statement, rows)))
                need(current.revoke(statement, revoked_keys, now) == operation, 'Independent Revoke identity differs')
                complete_snapshot(pair, name + '-complete-state', owner, current)
                pair.call(name + '-no-retained-revoke-intent', 21, a=owner, arg=now, key=operation, status=108)
                pair.call(name + '-drop-budget', 11, a=budget, status=0)
                revoke_successes += 1
                return operation

            def apply_normal(name, index, current, *, required=(), now):
                nonlocal normal_successes
                intent = intent_bytes(index)
                statement = current.statement(index, intent)
                rows = sign(statement, quorum(current, required=required))
                budget = pair.budget(name + '-exact-budget', 4)
                operation = operation_id(statement)
                pair.call(name, 22, a=state, b=budget, arg=now, key=message(statement),
                          data=signatures(rows), status=0, expected=operation)
                pair.call(name + '-actual-charge', 8, a=budget, status=0, expected=words(4, charge(statement, rows)))
                need(current.retain(statement, intent, [signer for signer, _ in rows], now) == operation,
                     'Independent Normal identity differs')
                complete_snapshot(pair, name + '-complete-state', state, current)
                pair.call(name + '-current-intent', 21, a=state, arg=now, key=operation, status=0, expected=intent)
                pair.call(name + '-drop-budget', 11, a=budget, status=0)
                normal_successes += 1
                return operation, intent, rows

            # Real successful Revoke without retained intents supplies the exact
            # fixture for the mandatory post-crypto physical checkpoint controls.
            isolated = pair.call('clone-empty-state-for-revoke', 19, a=state, status=0)['result']
            isolated_model = copy.deepcopy(initial)
            apply_revoke('actual-bootstrap-six-key-revoke', isolated, isolated_model, first_statement, sorted(ids), good, 100)
            need(isolated_model.revoked == set(ids), 'Maximum six-key Revoke did not retain every key')
            complete_snapshot(pair, 'revoke-clone-did-not-change-original', state, model)
            pair.call('drop-isolated-revoked-state', 20, a=isolated, status=0)

            # The external roster can be released: state policy/key custody is private.
            pair.call('drop-external-roster', 5, a=roster, status=0)
            op_a, intent_a, rows_a = apply_normal('normal-before-revocations', 20000, model,
                                                 required=(first_key, second_key), now=100)
            clone_before = pair.call('clone-before-revocations', 19, a=state, status=0)['result']
            model_before = copy.deepcopy(model)
            statement = model.revoke_statement(20001, [first_key])
            rows = sign(statement, quorum(model, required=(first_key, second_key)))
            apply_revoke('actual-first-approver-revoke', state, model, statement, [first_key], rows, 101)
            pair.call('revoked-approver-invalidates-retained-intent', 21, a=state, arg=101, key=op_a, status=106)
            pair.call('time-precedes-revoked-approver', 21, a=state, arg=100, key=op_a, status=104)
            pair.call('missing-intent-precedes-revoked-roster', 21, a=state, arg=1000, key=bytes(64), status=108)
            pair.call('old-clone-retains-unrevoked-authorization', 21, a=clone_before, arg=100,
                      key=op_a, status=0, expected=intent_a)
            clone_after_first = pair.call('clone-after-first-revocation', 19, a=state, status=0)['result']
            model_after_first = copy.deepcopy(model)
            op_b, intent_b, remaining_rows = apply_normal('normal-after-one-revocation', 20008, model,
                                                          required=(second_key,), now=102)
            need(all(key not in model.revoked for key, _ in remaining_rows),
                 'Already-revoked target tests must have entirely unrevoked approvers')
            failure('already-revoked-target', model.revoke_statement(20002, [first_key]), remaining_rows, 106, now=102)
            failure('mixed-already-revoked-target', model.revoke_statement(20003, sorted([first_key, second_key])),
                    remaining_rows, 106, now=102)
            failure('nonce-before-revoked-target', model.revoke_statement(20004, [first_key], nonce=model.nonces[0]),
                    remaining_rows, 105, now=102)
            failure('expired-before-revoked-target', model.revoke_statement(20005, [first_key]),
                    remaining_rows, 104, now=1000)
            failure('revoked-approver-before-actual-crypto', model.revoke_statement(20006, [second_key]), rows_a, 106, now=102)
            failure('normal-rejects-revoked-approver-before-crypto', model.statement(20007, intent_bytes(20007)),
                    rows_a, 106, now=102, op=22)
            statement = model.revoke_statement(20009, [second_key])
            rows = sign(statement, quorum(model, required=(second_key,)))
            apply_revoke('actual-opposite-suite-revoke', state, model, statement, [second_key], rows, 103)
            pair.call('second-revocation-invalidates-new-intent', 21, a=state, arg=103, key=op_b, status=106)
            complete_snapshot(pair, 'earlier-revoked-clone-is-independent', clone_after_first, model_after_first)
            pair.call('earlier-clone-does-not-inherit-new-intent', 21, a=clone_after_first, arg=103, key=op_b, status=108)
            op_c, intent_c, rows_c = apply_normal('normal-with-last-live-dual-quorum', 20010, model, now=104)
            final_clone = pair.call('clone-before-final-revocation', 19, a=state, status=0)['result']
            final_clone_model = copy.deepcopy(model)
            remaining = sorted(set(ids) - model.revoked)
            need(len(remaining) == 4 and sorted(key for key, _ in rows_c) == remaining,
                 'Final Revoke must be signed by every currently live key')
            statement = model.revoke_statement(20011, remaining)
            rows = sign(statement, remaining)
            apply_revoke('actual-revoke-all-remaining-approvers', state, model, statement, remaining, rows, 105)
            need(model.revoked == set(ids), 'All six keys were not actually revoked')
            for label, operation in (('initial', op_a), ('middle', op_b), ('last', op_c)):
                pair.call('all-revoked-retained-intent-' + label, 21, a=state, arg=105, key=operation, status=106)
            failure('all-revoked-normal-refusal', model.statement(20012, intent_bytes(20012)), rows_c, 106, now=105, op=22)
            failure('all-revoked-repeat-refusal', model.revoke_statement(20013, [first_key]), rows_c, 106, now=105)
            pair.call('final-clone-keeps-prior-live-quorum', 21, a=final_clone, arg=104, key=op_c, status=0, expected=intent_c)
            complete_snapshot(pair, 'final-clone-keeps-complete-older-state', final_clone, final_clone_model)
            complete_snapshot(pair, 'pre-revoke-clone-keeps-complete-older-state', clone_before, model_before)
            pair.call('drop-fully-revoked-original', 20, a=state, status=0)
            pair.call('dropped-state-cannot-query', 21, a=state, arg=105, key=op_c, status=65)
            pair.call('clone-survives-fully-revoked-original-drop', 21, a=final_clone, arg=104,
                      key=op_c, status=0, expected=intent_c)
            pair.call('revoke-complete-terminal-erasure', 26, status=0)
    finally:
        receipt = pair.finish()
    need(revoke_successes == 4 and normal_successes == 3 and signature_count == 28,
         'Missing genuine original/native state transitions or signatures')
    need(insertion_positions == {'first', 'middle', 'last'}, 'Sorted revocation insertion coverage is incomplete')
    need(receipt['all_equal'] and not receipt['cleanup_errors'], 'Incomplete actual Revoke differential')
    return {'comparison': receipt, 'successful_original_native_revoke_applies': revoke_successes,
            'successful_original_native_normal_applies': normal_successes,
            'actual_original_signatures': signature_count,
            'revocation_insertion_positions': sorted(insertion_positions),
            'maximum_actual_revoke_batch': 6,
            'final_revoked_key_count': len(model.revoked), 'final_state_bytes': len(model.encode()),
            'private_keys_retained': False}, fixture


def final_checkpoint_controls(elf, fixture, output):
    """Require real final-checkpoint expiry after four actual signature verifications."""
    output.mkdir(mode=0o700)
    controls = []
    for name, injection in (
        ('actual-revoke-commit', None),
        ('actual-revoke-final-checkpoint-deadline', 'clock_gettime:delay_enter=11000ms:when=12'),
    ):
        child = TracedSession(elf, output / name, injection=injection)
        try:
            roster = child.request(1, data=fixture['wire'])
            need(roster['status'] == 0, 'Traced roster admission failed')
            state = child.request(17, a=roster['result'], arg=fixture['bootstrap_now'], key=fixture['scope'],
                                  data=words(fixture['expiry']))
            need(state['status'] == 0, 'Traced state bootstrap failed')
            deadline = time.monotonic_ns() + 10_000_000_000
            budget = child.request(7, arg=4, data=words(deadline))
            need(budget['status'] == 0, 'Traced budget construction failed')
            before = child.request(18, a=state['result'], b=len(fixture['before']))
            need(bytes.fromhex(before['data_hex']) == fixture['checkpoint'] + fixture['before'],
                 'Traced initial canonical bytes differ')
            answer = child.request(23, a=state['result'], b=budget['result'], arg=fixture['now'],
                                   key=message(fixture['statement']), data=signatures(fixture['rows']))
            need(answer['status'] == (0 if injection is None else 211), 'Final Revoke checkpoint outcome differs')
            counters = child.request(8, a=budget['result'])
            need(bytes.fromhex(counters['data_hex']) == words(4, charge(fixture['statement'], fixture['rows'])),
                 'Final refusal refunded actual cryptographic charges')
            if injection:
                after = child.request(18, a=state['result'], b=len(fixture['before']))
                need(after['result'] == before['result'] and after['data_hex'] == before['data_hex'],
                     'Final refusal changed canonical state bytes')
                need(after['live_blocks'] == before['live_blocks'], 'Unpublished Revoke candidate leaked')
                need(answer['result'] == 0 and not answer['data_hex'], 'Final refusal published authorization')
            else:
                need(bytes.fromhex(answer['data_hex']) == operation_id(fixture['statement']),
                     'Actual traced Revoke operation differs')
            need(child.request(26)['status'] == 0, 'Traced Revoke owner did not close')
        finally:
            receipt = child.finish(allow_failure=not child.closed)
        need(receipt['exit_code'] == 0 and receipt['clean_close'] and receipt['cleanup'] is None,
             'Traced Revoke process did not terminate naturally')
        trace = (child.output / 'syscalls.raw').read_bytes()
        clocks = len(re.findall(rb'clock_gettime\(CLOCK_MONOTONIC,', trace))
        arithmetic = len(re.findall(rb'mprotect\(0x[0-9a-f]+, 65536, PROT_READ\)\s*=\s*0', trace))
        need(clocks == 12 and arithmetic == 4, 'Missing actual quorum math or final checkpoint')
        need((b'DELAYED' in trace) == bool(injection), 'Required actual final syscall delay differs')
        controls.append({'name': name, 'status': 'PASS', 'process': receipt,
                         'syscalls': {'path': name + '/syscalls.raw', **identity(trace)},
                         'actual_monotonic_calls': clocks, 'actual_readonly_arithmetic_frames': arithmetic,
                         'unpublished_candidate_erased': bool(injection), 'caller_crypto_or_clock_injection': False})
    save(output / 'report.json', controls)
    return controls


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.absolute()
    output.mkdir(mode=0o700)
    started = time.monotonic_ns()
    report = {'schema': 'trnm.hia.root-v3-revoke-apply.v1', 'status': 'RUNNING', 'failure': None,
              'semantic_status': 'NOT_RUN', 'physical_control_status': 'REQUIRED_NOT_RUN',
              'normal_and_revoke_implemented': True, 'successor_actions_exercised': False,
              'caller_supplied_state_or_crypto_result': False, 'trusted_current_root_authority': False,
              'production_activation': False, 'explicit_original_unix_time_argument': True}

    def write():
        save(output / 'report.json', report)

    write()
    try:
        builder = Build(output / 'native-build')
        report['native_build'] = builder.build()
        report['mechanical_carrier'] = carrier_exact(builder, output / 'carrier-comparison')
        write()
        original = Original(output / 'original-build', os.environ)
        original.build()
        initial = dict(sorted({**builder.inputs, **original.inputs}.items()))
        report.update(source_inputs=initial, source_set_sha256=digest(initial), original_build=original.report)
        write()
        try:
            report['revoke'], fixture = revoke_cases(builder.executable, original, output / 'revoke')
            report['independent_stream_readback'] = compare_streams(output / 'revoke/comparison',
                report['revoke']['comparison'], builder.report['executable'],
                {key: original.report['executable'][key] for key in ('bytes', 'sha256')})
            report['semantic_status'] = 'PASS'
            original.report.update(status='BUILT_AND_ACTUALLY_EXECUTED', actual_original_root_state_revoke_apply=True,
                                   actual_original_root_state_normal_apply=True,
                                   actual_original_root_state_check_current=True, production_authority_claim=False)
            original.save()
            report['physical_control_status'] = 'RUNNING'
            write()
            try:
                report['final_checkpoint_controls'] = final_checkpoint_controls(builder.executable, fixture,
                                                                                output / 'final-checkpoint')
                report['physical_control_status'] = 'PASS'
            except BaseException as error:
                report['physical_control_status'] = 'FAIL'
                report['physical_control_failure'] = repr(error)
                raise
        finally:
            builder.check()
            original.check()
            after = dict(sorted({**compose()[1], **original.inputs}.items()))
            need(after == initial, 'Complete source graph changed during Revoke qualification')
            report['source_after'] = {'status': 'PASS', 'inputs': after}
        report['status'] = 'PASS'
    except BaseException as error:
        report.update(status='FAIL', failure=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        report['elapsed_ns'] = time.monotonic_ns() - started
        write()
        print(json.dumps({key: report.get(key) for key in ('status', 'failure', 'elapsed_ns')}, sort_keys=True))


if __name__ == '__main__':
    main()
