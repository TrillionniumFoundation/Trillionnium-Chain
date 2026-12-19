"""Original/native successor policies, genuine dual proofs and private custody.

The command is a complete gate: semantic comparison, independent stream
readback and mandatory physical final-checkpoint controls must all pass.
The separately named functional corpus is useful for narrowly scoped developer
observations; its result is never a complete qualification receipt.
"""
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
from .qualify_normal import (be64, blob, complete_snapshot, intent_bytes, message,
                            replace, state_digest)
from .qualify_state import canonical
from .verify import compare_streams


def operation_id(statement):
    return hashlib.sha512(framed(b'TRNM/RootV3/Operation/v3\0', [statement])).digest()


def approval_charge(statement, rows):
    return len(message(statement)) + 8152 + sum(64 + len(signature) for _, signature in rows)


def possession_charge(statement, rows):
    return 6 * (len(statement) + 256) + 8152 + sum(64 + len(signature) for _, signature in rows)


class PolicyState:
    """Independent public canonical encoding, supplied only as expected output."""
    def __init__(self, wire, scope, now=90, expiry=140):
        self.scope = scope
        self.now = now
        self.sequence = 0
        self.generation = 1
        self.nonces = []
        self.revoked = set()
        self.entries = {}
        self.set_policy(wire, expiry)

    def set_policy(self, wire, expiry):
        self.wire, self.expiry = wire, expiry
        self.policy = b'TRNM/RootRecovery/Policy/v3\0' + be64(expiry) + blob(wire)
        self.policy_id = state_digest(b'TRNM/RootRecovery/PolicyCommitment/v3\0', self.policy)

    def encode(self):
        return (b'TRNM/RootRecovery/State/v3\0' + self.scope + be64(self.generation)
                + be64(self.sequence) + be64(self.now) + blob(self.policy)
                + struct.pack('>I', len(self.nonces)) + b''.join(sorted(self.nonces))
                + struct.pack('>I', len(self.revoked)) + b''.join(sorted(self.revoked))
                + struct.pack('>I', len(self.entries))
                + b''.join(key + self.entries[key] for key in sorted(self.entries)))

    def checkpoint(self):
        return state_digest(b'TRNM/RootRecovery/Checkpoint/v3\0', self.encode())

    def statement(self, index, tag, payload, *, valid_from=100, expires=500, nonce=None):
        if nonce is None:
            nonce = hashlib.sha256(b'actual-policy-nonce-' + be64(index)).digest()
        return (b'TRNM/RootRecovery/Statement/UnixSeconds/v3\0' + self.scope
                + be64(self.generation) + be64(self.sequence + 1) + self.checkpoint()
                + nonce + be64(valid_from) + be64(expires) + bytes([tag]) + payload)

    def successor_statement(self, index, tag, wire, expiry, **kw):
        policy = b'TRNM/RootRecovery/Policy/v3\0' + be64(expiry) + blob(wire)
        return self.statement(index, tag, blob(policy), **kw)

    def advance(self, statement, now, *, intent=None, approvers=(), revoked=(), next_policy=None):
        operation = operation_id(statement)
        if intent is not None:
            self.entries[operation] = (be64(self.generation) + self.policy_id + statement[219:235]
                                       + blob(intent) + b''.join(sorted(approvers)))
        self.revoked.update(revoked)
        if next_policy is not None:
            self.set_policy(*next_policy)
            self.generation += 1
        self.sequence += 1
        self.now = now
        self.nonces.append(statement[187:219])
        return operation


def policy_functional_cases(elf, original, output, *, checks=None):
    """Fresh positive lifecycle; no trace injection or retained-input replay."""
    output.mkdir(mode=0o700)
    pair = Compare(elf, original, output / 'comparison', seconds=1200)
    openssl = Path(original.env['TRNM_PQ_OPENSSL'])
    signature_count = 0
    policy_successes = []
    normal_successes = revoke_successes = 0
    boundary_cases = 0
    fixture = None
    try:
        with tempfile.TemporaryDirectory(prefix='original-policy-private-', dir=output) as directory:
            private = Path(directory)
            keys, tags, groups = {}, {}, {}
            for group in ('old', 'next', 'recovery'):
                public = []
                for tag, algorithm, prefix, size in ((1, 'ML-DSA-87', ML_PREFIX, 2614),
                                                     (2, 'SLH-DSA-SHA2-256s', SLH_PREFIX, 82)):
                    for index in range(3):
                        label = group + '-' + str(tag) + '-' + str(index)
                        path = private / (label + '.der')
                        original.run('policy-keygen-' + label,
                            [openssl, 'genpkey', '-provider', 'default', '-algorithm', algorithm,
                             '-outform', 'DER', '-out', path], timeout=60)
                        path.chmod(0o600)
                        der = original.run('policy-public-' + label,
                            [openssl, 'pkey', '-provider', 'default', '-in', path, '-inform', 'DER',
                             '-pubout', '-outform', 'DER'], timeout=60)
                        need(len(der) == size and der.startswith(prefix), 'Noncanonical actual public key')
                        ident = key_id(tag, der)
                        keys[ident], tags[ident] = path, tag
                        public.append((tag, der))
                public.sort(key=lambda row: (row[0], key_id(*row)))
                ids = [key_id(*row) for row in public]
                wire = ROSTER_PREFIX + records(public)
                handle = pair.call('actual-' + group + '-roster', 1, data=wire, status=0)['result']
                groups[group] = {'ids': ids, 'wire': wire, 'handle': handle}
            save(output / 'public-keys.json', {
                group: {'wire_hex': row['wire'].hex(), 'key_ids_hex': [key.hex() for key in row['ids']]}
                for group, row in groups.items()})

            def sign(signer, raw):
                nonlocal signature_count
                signature_count += 1
                signature = original.run('policy-signature-' + str(signature_count).zfill(4),
                    [original.executable, '--sign', keys[signer]], input=raw, timeout=60)
                need(len(signature) == (4627 if tags[signer] == 1 else 29792), 'Actual signer width differs')
                return signer, signature

            def approvals(statement, group):
                return [sign(group['ids'][i], message(statement)) for i in (0, 1, 3, 4)]

            def possessions(statement, group, label):
                result = []
                for index, signer in enumerate(group['ids']):
                    answer = pair.call(label + '-possession-message-' + str(index), 16,
                        a=group['handle'], key=statement, data=signer, status=0)
                    result.append(sign(signer, bytes.fromhex(answer['data_hex'])))
                return result

            def apply(name, opcode, owner, current, statement, old_rows, next_rows, now, **effect):
                budget = pair.budget(name + '-exact-budget', 10 if opcode == 24 else 4)
                # Reversing within each group tests envelope order normalization;
                # the two distinct groups must never be merged or deduplicated.
                payload = signatures(list(reversed(old_rows))) + signatures(list(reversed(next_rows)))
                pair.call(name, opcode, a=owner, b=budget, arg=now, key=message(statement),
                          data=payload, status=0, expected=operation_id(statement))
                charge = approval_charge(statement, old_rows)
                if next_rows:
                    charge += possession_charge(statement, next_rows)
                pair.call(name + '-actual-shared-charges', 8, a=budget, status=0,
                          expected=words(10 if next_rows else 4, charge))
                operation = current.advance(statement, now, **effect)
                complete_snapshot(pair, name + '-complete-canonical-state', owner, current)
                pair.call(name + '-drop-budget', 11, a=budget, status=0)
                return operation

            model = PolicyState(groups['old']['wire'], bytes(range(1, 65)))
            initial = copy.deepcopy(model)
            state = pair.call('bootstrap-original-policy', 17, a=groups['old']['handle'], arg=model.now,
                              key=model.scope, data=words(model.expiry), status=0)['result']
            need(canonical(model.scope, model.now, model.expiry, model.wire) == (model.checkpoint(), model.encode()),
                 'Independent bootstrap canonical encodings differ')
            complete_snapshot(pair, 'initial-complete-state', state, model)

            # A bootstrap clone supplies a concrete signed transition for the
            # separately required physical control without importing any state.
            first = model.successor_statement(1, 2, groups['next']['wire'], 150)
            old_rows = approvals(first, groups['old'])
            next_rows = possessions(first, groups['next'], 'first-rotate')
            fixture = {'wire': model.wire, 'scope': model.scope, 'bootstrap_now': model.now,
                       'expiry': model.expiry, 'statement': first, 'old_rows': old_rows, 'next_rows': next_rows,
                       'before': model.encode(), 'checkpoint': model.checkpoint(), 'now': 100}
            first_clone = pair.call('clone-before-any-transition', 19, a=state, status=0)['result']
            first_model = copy.deepcopy(model)
            apply('actual-rotate-from-empty-clone', 24, first_clone, first_model, first, old_rows, next_rows,
                  100, next_policy=(groups['next']['wire'], 150))
            policy_successes.append('Rotate')
            complete_snapshot(pair, 'original-unchanged-after-clone-rotate', state, model)
            pair.call('drop-rotated-clone', 20, a=first_clone, status=0)
            if checks is not None:
                boundary_cases += checks(pair, state, model, first, old_rows, next_rows, groups, 'initial')

            first_intent = intent_bytes(20001, maximum=True)
            normal = model.statement(2, 1, blob(first_intent))
            normal_rows = approvals(normal, groups['old'])
            old_operation = apply('actual-normal-before-policy-change', 22, state, model, normal, normal_rows, [],
                100, intent=first_intent, approvers=[key for key, _ in normal_rows])
            normal_successes += 1
            # Revoke an unused old key, retain the full revocation and old
            # authorization through all successor transitions.
            revoked = groups['old']['ids'][2]
            revoke = model.statement(3, 3, b'\x01' + revoked)
            revoke_rows = approvals(revoke, groups['old'])
            apply('actual-revoke-before-rotation', 23, state, model, revoke, revoke_rows, [], 101, revoked=[revoked])
            revoke_successes += 1
            pair.call('unused-revocation-keeps-intent-current', 21, a=state, arg=101,
                      key=old_operation, status=0, expected=first_intent)
            before_rotate = pair.call('clone-before-real-rotation', 19, a=state, status=0)['result']
            before_rotate_model = copy.deepcopy(model)
            if checks is not None:
                attempted = model.successor_statement(300, 2, groups['old']['wire'], 250)
                boundary_cases += checks(pair, state, model, attempted, old_rows, next_rows, groups, 'revoked')

            rotate = model.successor_statement(4, 2, groups['next']['wire'], 150)
            rotate_old = approvals(rotate, groups['old'])
            rotate_next = possessions(rotate, groups['next'], 'main-rotate')
            apply('actual-rotate-retains-full-history', 24, state, model, rotate, rotate_old, rotate_next, 110,
                  next_policy=(groups['next']['wire'], 150))
            policy_successes.append('Rotate')
            pair.call('actual-generation-change-invalidates-old-intent', 21, a=state, arg=110,
                      key=old_operation, status=103)
            pair.call('earlier-clone-retains-old-policy-authorization', 21, a=before_rotate, arg=110,
                      key=old_operation, status=0, expected=first_intent)
            complete_snapshot(pair, 'earlier-clone-retains-original-policy-bytes', before_rotate, before_rotate_model)
            pair.call('drop-old-public-roster-after-rotation', 5, a=groups['old']['handle'], status=0)

            second_intent = intent_bytes(20002)
            normal = model.statement(5, 1, blob(second_intent))
            normal_rows = approvals(normal, groups['next'])
            next_operation = apply('actual-normal-under-new-roster', 22, state, model, normal, normal_rows, [],
                120, intent=second_intent, approvers=[key for key, _ in normal_rows])
            normal_successes += 1
            before_policy = pair.call('clone-before-policy-change', 19, a=state, status=0)['result']
            before_policy_model = copy.deepcopy(model)
            policy = model.successor_statement(6, 5, groups['next']['wire'], 170)
            policy_old = approvals(policy, groups['next'])
            policy_next = possessions(policy, groups['next'], 'policy-change')
            need(set(key for key, _ in policy_old).issubset(key for key, _ in policy_next),
                 'Fixture did not overlap identities across independent signature groups')
            apply('actual-policy-change-with-shared-identities', 24, state, model, policy, policy_old, policy_next,
                  130, next_policy=(groups['next']['wire'], 170))
            policy_successes.append('PolicyChange')
            pair.call('same-roster-new-generation-invalidates-older-intent', 21, a=state, arg=130,
                      key=next_operation, status=103)
            pair.call('pre-policy-clone-keeps-its-generation', 21, a=before_policy, arg=130,
                      key=next_operation, status=0, expected=second_intent)
            complete_snapshot(pair, 'pre-policy-clone-is-independent', before_policy, before_policy_model)

            recover = model.successor_statement(7, 4, groups['recovery']['wire'], 1000, valid_from=170)
            recover_old = approvals(recover, groups['next'])
            recover_next = possessions(recover, groups['recovery'], 'recover')
            apply('actual-recover-after-old-policy-expiry', 24, state, model, recover, recover_old, recover_next,
                  180, next_policy=(groups['recovery']['wire'], 1000))
            policy_successes.append('Recover')
            pair.call('recovery-preserves-historical-intent-context', 21, a=state, arg=180,
                      key=next_operation, status=103)
            pair.call('older-clone-retains-earlier-policy-expiry', 21, a=before_policy, arg=180,
                      key=next_operation, status=104)
            pair.call('drop-intermediate-public-roster', 5, a=groups['next']['handle'], status=0)

            final_intent = intent_bytes(20003, maximum=True)
            normal = model.statement(8, 1, blob(final_intent), valid_from=170, expires=900)
            normal_rows = approvals(normal, groups['recovery'])
            final_operation = apply('actual-normal-under-recovered-policy', 22, state, model, normal, normal_rows, [],
                181, intent=final_intent, approvers=[key for key, _ in normal_rows])
            normal_successes += 1
            final_clone = pair.call('clone-complete-successor-history', 19, a=state, status=0)['result']
            pair.call('drop-live-current-state', 20, a=state, status=0)
            pair.call('drop-final-public-roster', 5, a=groups['recovery']['handle'], status=0)
            complete_snapshot(pair, 'complete-history-clone-after-all-public-drops', final_clone, model)
            pair.call('final-private-roster-keeps-intent-current', 21, a=final_clone, arg=181,
                      key=final_operation, status=0, expected=final_intent)
            pair.call('terminal-erases-all-policy-allocations', 26, status=0)
    finally:
        receipt = pair.finish()
    need(receipt['all_equal'] and not receipt['cleanup_errors'], 'Incomplete actual successor functional comparison')
    return {'comparison': receipt, 'successful_original_native_policy_applies': policy_successes,
            'successful_original_native_normal_applies': normal_successes,
            'successful_original_native_revoke_applies': revoke_successes,
            'actual_original_signatures': signature_count, 'final_generation': model.generation,
            'final_revocation_count': len(model.revoked), 'complete_state_bytes': len(model.encode()),
            'boundary_cases': boundary_cases, 'private_keys_retained': False,
            'scope': 'functional-and-boundaries' if checks is not None else 'positive-functional'}, fixture


def policy_boundary_cases(pair, state, model, statement, old_rows, next_rows, groups, phase):
    """Original error order, charged refusals and complete unchanged snapshots."""
    start = len(pair.cases)

    def failure(name, candidate, expected, *, old=old_rows, new=next_rows, now=100,
                maximum=16, attempts=0, cancel=False, raw=None, opcode=24):
        budget = pair.budget('policy-' + name + '-budget', maximum)
        if cancel:
            pair.call('policy-' + name + '-cancel', 9, a=budget, status=0)
        pair.call('policy-' + name, opcode, a=state, b=budget, arg=now, key=message(candidate),
                  data=signatures(old) + signatures(new) if raw is None else raw, status=expected)
        charged = approval_charge(candidate, old) if attempts else 0
        if attempts == 10:
            charged += possession_charge(candidate, new)
        pair.call('policy-' + name + '-actual-charges', 8, a=budget, status=0,
                  expected=words(attempts, charged))
        complete_snapshot(pair, 'policy-' + name + '-complete-unchanged-state', state, model)
        pair.call('policy-' + name + '-drop-budget', 11, a=budget, status=0)

    if phase == 'revoked':
        failure('successor-cannot-readmit-revoked-key', statement, 102, now=105)
        revoked = next(iter(model.revoked))
        row = (revoked, old_rows[0][1])
        failure('revoked-approver-precedes-successor-policy', statement, 106,
                old=[row, *old_rows[1:]], now=105)
        failure('context-precedes-revoked-successor-policy', replace(statement, 43, b'x' * 64), 103, now=105)
        return len(pair.cases) - start

    need(phase == 'initial', 'Unknown policy boundary phase')
    for label, candidate, status in (
        ('statement-domain', b'X' + statement[1:], 101),
        ('unknown-action', replace(statement, 235, b'\x00'), 101),
        ('normal-on-policy-lane', replace(statement, 235, b'\x01'), 69),
        ('revoke-on-policy-lane', replace(statement, 235, b'\x03'), 69),
        ('policy-blob-capacity', replace(statement, 236, struct.pack('>I', 16385)), 107),
        ('policy-domain', replace(statement, 240, b'X'), 101),
        ('roster-blob-capacity', replace(statement, 276, struct.pack('>I', 16001)), 107),
        ('short-roster-extent', replace(statement, 276, struct.pack('>I', 8151)), 206),
        ('roster-domain', replace(statement, 280, b'X'), 206),
        ('roster-unknown-suite', replace(statement, 314, b'\x00'), 201),
        ('roster-key-width', replace(statement, 315, struct.pack('>I', 2613)), 202),
        ('roster-public-key-domain', replace(statement, 319, b'X'), 202),
        ('zero-successor-expiry', replace(statement, 268, bytes(8)), 102),
        ('trailing-statement-byte', statement + b'x', 101),
        ('zero-scope', replace(statement, 43, bytes(64)), 103),
        ('zero-generation', replace(statement, 107, bytes(8)), 103),
        ('zero-sequence', replace(statement, 115, bytes(8)), 103),
        ('zero-predecessor', replace(statement, 123, bytes(64)), 103),
        ('zero-nonce', replace(statement, 187, bytes(32)), 103),
        ('invalid-statement-time-range', replace(statement, 219, be64(500)), 103),
        ('wrong-nonzero-scope', replace(statement, 43, b'x' * 64), 103),
        ('wrong-generation', replace(statement, 107, be64(2)), 103),
        ('wrong-sequence', replace(statement, 115, be64(2)), 103),
        ('wrong-predecessor', replace(statement, 123, b'x' * 64), 103),
        ('policy-before-zero-context', replace(replace(statement, 43, bytes(64)), 268, bytes(8)), 102),
        ('roster-before-nonzero-context', replace(replace(statement, 43, b'x' * 64), 280, b'X'), 206),
    ):
        failure(label, candidate, status)
    for size in (0, 1, 42, 43, 106, 107, 114, 115, 122, 123, 186, 187, 218, 219,
                 226, 227, 234, 235, 236, 237, 239, 240, 267, 268, 275, 276, 279,
                 280, 313, 314, 315, 318, 319, len(statement) - 1):
        failure('truncated-statement-' + str(size), statement[:size], 101)
    failure('oversized-original-statement', statement + bytes(32769 - len(statement)), 101)
    for label, now in (('before-floor', 89), ('before-valid-from', 99),
                       ('exclusive-statement-expiry', 500), ('old-policy-expiry', 140)):
        failure(label, statement, 104, now=now)
    failure('successor-expiry-at-current-time', replace(statement, 268, be64(100)), 102)
    failure('recover-still-checks-next-expiry', replace(statement, 235, b'\x04'), 102, now=160)
    failure('cancel-before-signature-shape', statement, 211, old=[(old_rows[0][0], b'')]+old_rows[1:], cancel=True)
    failure('cancel-before-context', replace(statement, 43, b'x' * 64), 211, cancel=True)
    failure('decode-before-cancel', replace(statement, 268, bytes(8)), 102, cancel=True)
    failure('missing-successor-group', statement, 64, raw=signatures(old_rows))
    failure('extra-successor-byte', statement, 64, raw=signatures(old_rows)+signatures(next_rows)+b'x')
    failure('truncated-final-signature', statement, 64, raw=(signatures(old_rows)+signatures(next_rows))[:-1])
    failure('duplicate-old-group', statement, 101, old=[old_rows[0], old_rows[0], *old_rows[2:]])
    failure('duplicate-successor-group', statement, 101, new=[next_rows[0], next_rows[0], *next_rows[2:]])
    failure('zero-successor-signer', statement, 101, new=[(bytes(64), next_rows[0][1]), *next_rows[1:]])
    failure('successor-shape-precedes-old-crypto', statement, 101,
            old=[(b'x' * 64, old_rows[0][1]), *old_rows[1:]], new=[(next_rows[0][0], b''), *next_rows[1:]])
    failure('unknown-old-signer', statement, 208, old=[(b'x' * 64, old_rows[0][1]), *old_rows[1:]], attempts=4)
    failure('unknown-successor-signer', statement, 208, new=[(b'x' * 64, next_rows[0][1]), *next_rows[1:]], attempts=10)
    failure('successor-wrong-suite-width', statement, 209, new=[(next_rows[0][0], bytes(29792)), *next_rows[1:]], attempts=10)
    for maximum in (3, 4, 9):
        failure('shared-attempt-budget-' + str(maximum), statement, 211,
                maximum=maximum, attempts=4 if maximum == 3 else 10)
    for label, rows, index, attempts in (('old-real-math-refusal', old_rows, 0, 4),
                                       ('next-ml-real-math-refusal', next_rows, 0, 10),
                                       ('next-slh-real-math-refusal', next_rows, 3, 10)):
        signer, signature = rows[index]
        at = len(signature) // 2
        modified = list(rows)
        modified[index] = signer, replace(signature, at, bytes([signature[at] ^ 1]))
        failure(label, statement, 210, old=modified if attempts == 4 else old_rows,
                new=modified if attempts == 10 else next_rows, attempts=attempts)
    return len(pair.cases) - start


def final_checkpoint_controls(elf, fixture, output):
    """Mandatory independent physical clock and all ten arithmetic calls."""
    output.mkdir(mode=0o700)
    controls = []
    for name, injection in (('actual-policy-commit', None),
                            ('actual-final-policy-deadline', 'clock_gettime:delay_enter=11000ms:when=25')):
        child = TracedSession(elf, output / name, injection=injection)
        try:
            roster = child.request(1, data=fixture['wire'])
            need(roster['status'] == 0, 'Traced policy roster failed')
            state = child.request(17, a=roster['result'], arg=fixture['bootstrap_now'], key=fixture['scope'],
                                  data=words(fixture['expiry']))
            need(state['status'] == 0, 'Traced policy bootstrap failed')
            budget = child.request(7, arg=10, data=words(time.monotonic_ns() + 10_000_000_000))
            need(budget['status'] == 0, 'Traced policy budget failed')
            before = child.request(18, a=state['result'], b=len(fixture['before']))
            need(before['status'] == 0 and bytes.fromhex(before['data_hex'])
                 == fixture['checkpoint'] + fixture['before'], 'Traced initial policy state differs')
            payload = signatures(fixture['old_rows']) + signatures(fixture['next_rows'])
            answer = child.request(24, a=state['result'], b=budget['result'], arg=fixture['now'],
                                   key=message(fixture['statement']), data=payload)
            need(answer['status'] == (211 if injection else 0), 'Policy final checkpoint outcome differs')
            charged = approval_charge(fixture['statement'], fixture['old_rows'])
            charged += possession_charge(fixture['statement'], fixture['next_rows'])
            observed = child.request(8, a=budget['result'])
            need(observed['status'] == 0 and bytes.fromhex(observed['data_hex']) == words(10, charged),
                 'Physical policy refusal lost the actual charged work')
            if injection:
                snapshot = child.request(18, a=state['result'], b=len(fixture['before']))
                need(snapshot['status'] == 0 and bytes.fromhex(snapshot['data_hex'])
                     == fixture['checkpoint'] + fixture['before'], 'Final refusal changed private canonical state')
                need(snapshot['result'] == before['result'] and snapshot['live_blocks'] == before['live_blocks'],
                     'Final refusal leaked the unpublished candidate or temporary successor roster')
                need(answer['result'] == 0 and not answer['data_hex'], 'Final refusal published authorization')
            else:
                need(bytes.fromhex(answer['data_hex']) == operation_id(fixture['statement']),
                     'Physical policy operation identity differs')
            need(child.request(26)['status'] == 0, 'Traced policy owner did not close')
        finally:
            receipt = child.finish(allow_failure=not child.closed)
        need(receipt['exit_code'] == 0 and receipt['clean_close'] and receipt['cleanup'] is None,
             'Traced policy process did not terminate naturally')
        trace = (child.output / 'syscalls.raw').read_bytes()
        clocks = len(re.findall(rb'clock_gettime\(CLOCK_MONOTONIC,', trace))
        arithmetic = len(re.findall(rb'mprotect\(0x[0-9a-f]+, 65536, PROT_READ\)\s*=\s*0', trace))
        need(clocks == 25 and arithmetic == 10, 'Missing actual old/next quorum math or final checkpoint')
        need((b'DELAYED' in trace) == bool(injection), 'Required physical final delay differs')
        controls.append({'name': name, 'status': 'PASS', 'process': receipt,
                         'syscalls': {'path': name + '/syscalls.raw', **identity(trace)},
                         'actual_monotonic_calls': clocks, 'actual_readonly_arithmetic_frames': arithmetic,
                         'unpublished_candidate_erased': bool(injection),
                         'caller_crypto_or_clock_injection': False})
    save(output / 'report.json', controls)
    return controls


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.absolute()
    output.mkdir(mode=0o700)
    started = time.monotonic_ns()
    report = {'schema': 'trnm.hia.root-v3-policy-apply.v1', 'status': 'RUNNING', 'failure': None,
              'semantic_status': 'NOT_RUN', 'physical_control_status': 'REQUIRED_NOT_RUN',
              'actions_exercised': ['Normal', 'Revoke', 'Rotate', 'Recover', 'PolicyChange'],
              'caller_supplied_state_or_crypto_result': False, 'trusted_current_root_authority': False,
              'production_activation': False, 'explicit_original_unix_time_argument': True}

    def write():
        save(output / 'report.json', report)

    write()
    try:
        builder = Build(output / 'native-build')
        report['native_build'] = builder.build()
        report['mechanical_carrier'] = carrier_exact(builder, output / 'carrier-comparison')
        original = Original(output / 'original-build', os.environ)
        original.build()
        initial = dict(sorted({**builder.inputs, **original.inputs}.items()))
        report.update(source_inputs=initial, source_set_sha256=digest(initial), original_build=original.report)
        write()
        try:
            report['policy'], fixture = policy_functional_cases(builder.executable, original, output / 'policy',
                                                               checks=policy_boundary_cases)
            need(report['policy']['boundary_cases'] > 0, 'Required original refusal corpus was not executed')
            report['independent_stream_readback'] = compare_streams(output / 'policy/comparison',
                report['policy']['comparison'], builder.report['executable'],
                {key: original.report['executable'][key] for key in ('bytes', 'sha256')})
            report['semantic_status'] = 'PASS'
            original.report.update(status='BUILT_AND_ACTUALLY_EXECUTED', actual_original_root_state_policy_apply=True,
                                   actual_original_root_state_normal_apply=True, actual_original_root_state_revoke_apply=True,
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
            need(after == initial, 'Complete source graph changed during policy qualification')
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
