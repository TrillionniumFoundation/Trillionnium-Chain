"""Observe exact V39 HIA, actual SQLite and deterministic owner callbacks.

No Python business transition replaces HIA. Original Rust differential, Rust
error identity, Node integration and release qualification are separate gates.
"""
from __future__ import annotations

import argparse
import _ctypes
import ctypes
from dataclasses import dataclass, replace
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
import tempfile
import time

from hia.platform.generation_streaming_prepare_v32.error_abi import (
    CommitPhase, INVALID_CODES, Kind, decode_error)
from hia.platform.generation_streaming_prepare_v32.fold_fixtures import (
    ANCHOR, CHECKPOINT, JOURNAL, NAMESPACE, OWNER, PROFILE, PROVIDER,
    configuration, h, identity, statement, text, u64)
from hia.platform.generation_streaming_prepare_v32.qualify_prepare import (
    EVENTS, META, MechanicalObserver, word)


def sha(raw):
    return hashlib.sha256(raw).digest()


def changed(raw, offset, value):
    result = raw[:offset] + value + raw[offset + len(value):]
    if len(result) != len(raw):
        raise ValueError('Fixed-width fixture changed extent')
    return result


@dataclass(frozen=True)
class Verdict:
    receipt: bytes
    header: bytes
    artifacts: bytes
    journal: bytes
    work: bytes
    image: bytes
    verifier: bytes
    owned: bytes
    consumed: tuple[int, int, int, int]
    profile: bytes = PROFILE
    sdk: bytes = b'3.0.6'

    def fixed(self):
        raw = (self.receipt + self.header + self.artifacts + self.journal
               + self.work + self.image + u64(len(self.profile)) + u64(len(self.sdk))
               + self.verifier + self.owned + b''.join(map(u64, self.consumed)))
        if len(raw) != 304:
            raise ValueError('Typed fixture verdict metadata is not 304 bytes')
        return raw

    def borsh(self):
        return (self.receipt + self.header + self.artifacts + self.journal
                + self.work + self.image + text(self.profile) + text(self.sdk)
                + self.verifier + self.owned + b''.join(map(u64, self.consumed)))


@dataclass(frozen=True)
class Fixture:
    statement: bytes
    record: bytes
    job: bytes
    header: bytes
    artifacts: bytes
    receipt: bytes
    owned: bytes
    verdict: Verdict
    history: tuple[bytes, ...]

    def verified(self, verdict=None, anchor=ANCHOR, clock=CHECKPOINT):
        return b'\3' + self.record + anchor + clock + (verdict or self.verdict).borsh()


def fixture(*, index=0, header=b'header', artifacts=bytes(range(64)),
            receipt=b'receipt', receipt_cap=4096, job=b'owned-job'):
    body = changed(statement(index), 129, sha(header))
    body = changed(body, 161, sha(artifacts))
    body = changed(body, 561, u64(receipt_cap))
    record, owned = identity(body), h('owned-execution')
    verdict = Verdict(sha(receipt), sha(header), sha(artifacts),
                      body[193:225], body[225:257], body[257:289],
                      body[321:353], owned, (1, 1, 1, len(receipt)))
    prepared = b'\0' + ANCHOR + CHECKPOINT + body + OWNER + PROVIDER + u64(100) + u64(20)
    intent = b'\1' + record + ANCHOR + CHECKPOINT
    bound = b'\2' + record + body[441:537] + text(job)
    assert len(prepared) == 866 and len(body) == 569
    return Fixture(body, record, job, header, artifacts, receipt, owned,
                   verdict, (prepared, intent, bound))


@dataclass(frozen=True)
class Case:
    name: str
    fixture: Fixture
    history: tuple[bytes, ...]
    outcome: str = 'append'
    error: str | None = None
    retained_kind: Kind | None = None
    callbacks: tuple[int, ...] = (16, 36, 16, 17)
    header: bytes | None = None
    artifacts: bytes | None = None
    receipt: bytes | None = None
    owned: bytes | None = None
    verdict: Verdict | None = None
    snapshot_fence: str | None = None
    update_fence: str | None = None
    concurrent: str | None = None
    fault: str | None = None
    callback_failure: str | None = None
    clocks: tuple[bytes, bytes] = (CHECKPOINT, CHECKPOINT)
    anchor: bytes = ANCHOR
    funding: int = 100
    status_field: str = 'reserved'
    commit_phase: CommitPhase = CommitPhase.NOT_ATTEMPTED
    append_committed: bool = False
    active_on_exit: bool = False
    secondary_errors: int = 0
    bank_offset: int | None = None

    @property
    def evidence(self):
        f = self.fixture
        return (f.header if self.header is None else self.header,
                f.artifacts if self.artifacts is None else self.artifacts,
                f.receipt if self.receipt is None else self.receipt)

    @property
    def supplied_owned(self):
        return self.fixture.owned if self.owned is None else self.owned

    @property
    def returned_verdict(self):
        return self.fixture.verdict if self.verdict is None else self.verdict


def cases():
    f = fixture()
    def case(name, **options):
        return Case(name, f, f.history, **options)
    def invalid(name, reason, **options):
        return case(name, outcome='reject', error=reason, **options)

    yield case('verified_event_append')
    yield replace(case('initial_verified_replay', outcome='initial-replay', callbacks=()),
                  history=f.history + (f.verified(),))
    yield replace(case('initial_replay_never_calls_unavailable_verifier',
                       outcome='initial-replay', callbacks=(), callback_failure='verify'),
                  history=f.history + (f.verified(),))
    yield replace(invalid('initial_replay_receipt_differs', 'GENERATION_VERDICT_REPLAY',
                          callbacks=(), receipt=b'other-receipt'),
                  history=f.history + (f.verified(),))
    yield replace(invalid('initial_replay_owned_evidence_differs', 'GENERATION_VERDICT_REPLAY',
                          callbacks=(), owned=h('other-owned-evidence')),
                  history=f.history + (f.verified(),))
    yield replace(invalid('unknown_record_before_external_checks', 'GENERATION_UNKNOWN',
                          callbacks=(), header=b'wrong'), history=())
    yield replace(invalid('job_unknown_after_external_checks', 'GENERATION_JOB_UNKNOWN',
                          callbacks=()), history=f.history[:2])
    yield replace(invalid('external_checks_before_job_unknown', 'GENERATION_EXTERNAL_EXPECTATION',
                          callbacks=(), header=b'wrong'), history=f.history[:2])
    cancelled = f.history + (b'\5' + f.record + h('cancel-reason'),)
    yield replace(invalid('cancel_fence_before_external_checks', 'GENERATION_VERIFICATION_FENCE',
                          callbacks=(), header=b'wrong'), history=cancelled)
    for key, value, label in (
        ('header', b'wrong-header', 'header_hash'),
        ('artifacts', f.artifacts[:-1], 'artifacts_exact_size'),
        ('artifacts', b'z' * 64, 'artifacts_hash'),
        ('owned', bytes(32), 'nonzero_owned_evidence'),
    ):
        yield invalid('external_' + label, 'GENERATION_EXTERNAL_EXPECTATION',
                      callbacks=(), **{key: value})
    cap = fixture(receipt_cap=6)
    yield Case('receipt_above_exact_resource_cap', cap, cap.history, outcome='reject',
               error='GENERATION_EXTERNAL_EXPECTATION', callbacks=())
    empty = fixture(receipt=b'')
    yield Case('empty_receipt_is_hashed', empty, empty.history)
    for length in (65535, 65536, 65537, 1048577):
        paged = fixture(header=b'h' * (length if length < 100000 else 1),
                        receipt=b'r' * length, receipt_cap=length)
        yield Case('borrowed_receipt_bytes_' + str(length), paged, paged.history)
    long_job = fixture(job=b'j' * 512)
    yield Case('complete_512_byte_job_identity', long_job, long_job.history)
    for name, clock, reason in (
        ('clock_domain', h('other-clock') + u64(200), 'GENERATION_CLOCK_CONTINUITY_UNKNOWN'),
        ('clock_before_winner', CHECKPOINT[:32] + u64(99), 'GENERATION_ORIGINAL_DEADLINE'),
        ('clock_exact_deadline', CHECKPOINT[:32] + u64(10000), 'GENERATION_ORIGINAL_DEADLINE'),
    ):
        yield invalid('initial_' + name, reason, callbacks=(16,), clocks=(clock, CHECKPOINT))
        yield invalid('update_' + name, reason, callbacks=(16, 36, 16), clocks=(CHECKPOINT, clock))
    for key, change in (
        ('receipt', h('bad-receipt')),
        ('owned', h('bad-owned')),
        ('consumed', (1, 1, 1, len(f.receipt) + 1)),
    ):
        yield invalid('callback_receipt_binding_' + key, 'GENERATION_RECEIPT_BINDING',
                      callbacks=(16, 36), verdict=replace(f.verdict, **{key: change}))
    for key in ('header', 'artifacts', 'journal', 'work', 'image', 'verifier'):
        yield invalid('full_verdict_' + key, 'GENERATION_FULL_VERDICT_BINDING',
                      verdict=replace(f.verdict, **{key: h('different-' + key)}))
    for index, limit in enumerate((1000, 1000, 4096)):
        values = list(f.verdict.consumed); values[index] = limit + 1
        yield invalid('full_verdict_resource_' + str(index), 'GENERATION_FULL_VERDICT_BINDING',
                      verdict=replace(f.verdict, consumed=tuple(values)))
    for key, value, label in (
        ('profile', b'', 'empty_profile'), ('profile', b'p' * 1048577, 'full_long_profile'),
        ('profile', b'x' + PROFILE[1:], 'same_size_profile'),
        ('sdk', b'', 'empty_sdk'), ('sdk', b'9.9.9', 'same_size_sdk'),
    ):
        yield invalid('full_verdict_' + label, 'GENERATION_FULL_VERDICT_BINDING',
                      verdict=replace(f.verdict, **{key: value}))
    yield case('concurrent_equal_verdict_replay', outcome='concurrent-replay',
               callbacks=(16, 36), concurrent='same-verdict')
    yield case('concurrent_equal_verdict_then_cancel_replays_before_owner',
               outcome='concurrent-replay', callbacks=(16, 36),
               concurrent='same-verdict-then-cancel')
    yield invalid('concurrent_different_verdict_replay', 'GENERATION_VERDICT_REPLAY',
                  callbacks=(16, 36), concurrent='other-verdict')
    yield invalid('concurrent_cancel_preserves_clock_funding_order',
                  'GENERATION_VERIFICATION_FENCE', concurrent='cancel')
    yield invalid('concurrent_job_repin_before_second_owner', 'GENERATION_VERIFICATION_REPIN',
                  callbacks=(16, 36), concurrent='job-change')
    for boundary in ('snapshot', 'update'):
        yield case(boundary + '_exact_recovery_fence', **{boundary + '_fence': 'current'})
        yield invalid(boundary + '_wrong_recovery_fence', 'GENERATION_RECOVERY_TRANSACTION_HEAD',
                      callbacks=() if boundary == 'snapshot' else (16, 36),
                      **{boundary + '_fence': 'wrong-root'})
    yield invalid('update_fence_rejects_callback_concurrent_suffix',
                  'GENERATION_RECOVERY_TRANSACTION_HEAD', callbacks=(16, 36),
                  concurrent='cancel', update_fence='current')
    yield case('public_current_recovery_fence',
               snapshot_fence='current', update_fence='current')
    yield invalid('public_wrong_recovery_fence', 'GENERATION_RECOVERY_TRANSACTION_HEAD',
                  callbacks=(), snapshot_fence='wrong-root', update_fence='wrong-root')
    yield invalid('public_current_fence_rejects_concurrent_suffix',
                  'GENERATION_RECOVERY_TRANSACTION_HEAD', callbacks=(16, 36),
                  concurrent='cancel', snapshot_fence='current', update_fence='current')
    yield invalid('funding_repin_before_bad_verdict', 'GENERATION_NATIVE_REPIN',
                  funding=99, verdict=replace(f.verdict, header=h('bad-header')))
    for label, count in (('clock-1', (16,)), ('verify', (16, 36)),
                         ('clock-2', (16, 36, 16)), ('funding', (16, 36, 16, 17))):
        yield case('retain_original_callback_' + label, outcome='reject',
                   retained_kind=Kind.CALLBACK, callback_failure=label, callbacks=count)
    for fault, callbacks, phase, committed in (
        ('deny-initial-begin', (), CommitPhase.NOT_ATTEMPTED, False),
        ('deny-initial-read-commit', (), CommitPhase.NOT_ATTEMPTED, False),
        ('deny-write-begin', (16, 36), CommitPhase.NOT_ATTEMPTED, False),
        ('deny-insert', (16, 36, 16, 17), CommitPhase.NOT_ATTEMPTED, False),
        ('deny-update', (16, 36, 16, 17), CommitPhase.NOT_ATTEMPTED, False),
        ('deny-write-commit', (16, 36, 16, 17), CommitPhase.ATTEMPTED_UNCERTAIN, False),
        ('deny-postcommit-begin', (16, 36, 16, 17), CommitPhase.ACKNOWLEDGED, True),
        ('deny-postcommit-read', (16, 36, 16, 17), CommitPhase.ACKNOWLEDGED, True),
        ('deny-postcommit-read-commit', (16, 36, 16, 17), CommitPhase.ACKNOWLEDGED, True),
    ):
        yield case('sqlite_' + fault, outcome='reject', retained_kind=Kind.STORE,
                   callbacks=callbacks, fault=fault, commit_phase=phase, append_committed=committed)
    yield case('caller_existing_transaction_is_untouched', outcome='reject', callbacks=(),
               fault='existing-transaction', retained_kind=Kind.STORE, active_on_exit=True)
    yield invalid('real_cas_zero_rows', 'GENERATION_JOURNAL_WRITE', fault='cas-zero')
    yield case('callback_primary_before_failed_rollback', outcome='reject',
               retained_kind=Kind.CALLBACK, callback_failure='funding', fault='deny-first-rollback',
               active_on_exit=True, secondary_errors=1)
    yield invalid('native_primary_before_failed_rollback', 'GENERATION_FULL_VERDICT_BINDING',
                  verdict=replace(f.verdict, header=h('bad-header')), fault='deny-first-rollback',
                  active_on_exit=True, secondary_errors=1)
    for fault, reason in (('schema-version', 'GENERATION_FOREIGN_DATABASE'),
                          ('extra-schema', 'GENERATION_STORE_SCHEMA'),
                          ('row-root', 'GENERATION_JOURNAL_ROOT')):
        yield invalid('actual_' + fault, reason, callbacks=(), fault=fault)
    for offset, label in ((1168, 'receipt'), (1200, 'owned'), (1232, 'consumed')):
        yield invalid('precommit_full_record_' + label, 'GENERATION_COMMITTED_READBACK',
                      fault='expected-bank', bank_offset=offset)
    yield invalid('postcommit_full_record_retains_ack', 'GENERATION_COMMITTED_READBACK',
                  fault='postcommit-bank', bank_offset=1200,
                  commit_phase=CommitPhase.ACKNOWLEDGED, append_committed=True)


def head_for(history):
    count, root = 0, bytes(32)
    for raw in history:
        count += 1
        root = sha(NAMESPACE + JOURNAL + root + u64(count) + u64(len(raw)) + raw)
    return count, root


def fence(mode, head):
    if mode is None:
        return u64(0) + bytes(72)
    if mode not in ('current', 'wrong-root'):
        raise ValueError('Unknown recovery fixture mode')
    config = configuration()
    context = hashlib.sha512(b'TRNM/M12/full-generation-recovery/context/v3\0'
        + len(config).to_bytes(8, 'big') + config + JOURNAL).digest()
    sequence = head[0] + 1
    root = hashlib.sha512(b'TRNM/M12/full-generation-recovery/checkpoint/v3\0'
        + context + sequence.to_bytes(8, 'big') + head[1]).digest()
    if mode == 'wrong-root':
        root = bytes([root[0] ^ 1]) + root[1:]
    return u64(1) + u64(sequence) + root


def request(case, initial):
    header, artifacts, receipt = case.evidence
    raw = (b'GV39\1\0\0\0' + JOURNAL + configuration() + u64(1)
           + case.fixture.record + fence(case.snapshot_fence, initial)
           + fence(case.update_fence, initial)
           + u64(len(header)) + u64(len(artifacts)) + u64(len(receipt)) + case.supplied_owned)
    if len(raw) != 396:
        raise ValueError('Original request fixture has the wrong extent')
    return raw


def rows_for(history):
    count, root, rows = 0, bytes(32), []
    for payload in history:
        count += 1
        root = sha(NAMESPACE + JOURNAL + root + u64(count) + u64(len(payload)) + payload)
        rows.append((count, payload, root))
    return rows, count, root


def database(path, history):
    connection = sqlite3.connect(str(path), isolation_level=None, cached_statements=0)
    connection.execute(META)
    connection.execute(EVENTS)
    connection.execute('PRAGMA application_id=1347307314')
    connection.execute('PRAGMA user_version=2')
    rows, count, root = rows_for(history)
    connection.execute('BEGIN IMMEDIATE')
    connection.execute('INSERT INTO native_generation_meta_v2 VALUES(1,?,?,?,?)',
                       (configuration(), JOURNAL, count, root))
    connection.executemany('INSERT INTO native_generation_events_v2 VALUES(?,?,?)', rows)
    connection.execute('COMMIT')
    return connection


def physical(connection):
    return (connection.execute('SELECT * FROM native_generation_meta_v2 ORDER BY singleton').fetchall(),
            connection.execute('SELECT sequence,payload,root FROM native_generation_events_v2 '
                               'ORDER BY sequence').fetchall())


def physical_digest(value):
    raw = json.dumps(value, default=lambda value: {'hex': value.hex()},
                     sort_keys=True, separators=(',', ':')).encode()
    return sha(raw).hex()


def physical_rows(value):
    return json.loads(json.dumps(value, default=lambda item: {'hex': item.hex()},
                                 sort_keys=True, separators=(',', ':')))


def expected_history(case):
    history, f = list(case.history), case.fixture
    if case.concurrent == 'cancel':
        history.append(b'\5' + f.record + h('callback-cancel'))
    elif case.concurrent == 'same-verdict':
        history.append(f.verified(case.returned_verdict))
    elif case.concurrent == 'same-verdict-then-cancel':
        history.extend((f.verified(case.returned_verdict),
                        b'\5' + f.record + h('callback-cancel')))
    elif case.concurrent == 'other-verdict':
        history.append(f.verified(replace(f.verdict, receipt=h('concurrent-other-receipt'))))
    elif case.concurrent == 'job-change':
        history[2] = b'\2' + f.record + f.statement[441:537] + text(b'concurrent-other-job')
    elif case.concurrent is not None:
        raise ValueError('Unknown specified concurrent event')
    if case.outcome == 'append' or case.append_committed:
        history.append(f.verified(case.returned_verdict, case.anchor, case.clocks[1]))
    return history


def validate(case, observer, status, result, before, after):
    if observer.owner_calls != list(case.callbacks):
        raise ValueError(case.name + ': callback order differs: ' + repr(observer.owner_calls))
    for index, row in enumerate(observer.callback_trace):
        expected_write = row['action'] == 17 or (row['action'] == 16 and index > 0)
        if row['in_transaction'] != expected_write or (row['transaction'] == 'write') != expected_write:
            raise ValueError(case.name + ': owner callback crossed its original transaction boundary')
    if observer.exit_autocommit == case.active_on_exit:
        raise ValueError(case.name + ': actual caller transaction state differs')
    if len(observer.secondary) != case.secondary_errors:
        raise ValueError(case.name + ': cleanup error cardinality differs')
    if case.fault == 'deny-first-rollback' and observer.rollback_attempts != 1:
        raise ValueError(case.name + ': cleanup did not preserve one original rollback attempt')
    if case.fault == 'existing-transaction' and observer.rollback_attempts:
        raise ValueError('Rejected nested BEGIN rolled back a caller-owned transaction')
    if case.fault in ('cas-zero', 'expected-bank', 'postcommit-bank') and not observer.injected:
        raise ValueError(case.name + ': negative control never reached its injection')
    rejected = case.outcome == 'reject'
    if rejected:
        if status != 1:
            raise ValueError(case.name + ': expected original error, got ' + repr((status, result.hex())))
        error = decode_error(result)
        if error.commit_phase != case.commit_phase:
            raise ValueError(case.name + ': original commit phase differs: ' + repr(error))
        if case.error is not None:
            if error.kind != Kind.INVALID or error.detail != INVALID_CODES[case.error]:
                raise ValueError(case.name + ': original Invalid priority differs: ' + repr(error))
        else:
            if error.kind != case.retained_kind or error.arg0 != observer.primary:
                raise ValueError(case.name + ': original primary error token was replaced')
            kind, original = observer.retained[error.arg0]
            if kind != case.retained_kind:
                raise ValueError(case.name + ': original error kind was replaced')
            if kind == Kind.CALLBACK and original is not observer.original_callback_error:
                raise ValueError(case.name + ': callback error object identity was not retained')
            if kind == Kind.STORE and not isinstance(original, sqlite3.Error):
                raise ValueError(case.name + ': store failure is not an actual sqlite3 error')
    elif status != 0 or len(result) != 80 or result[:32] != case.fixture.record:
        raise ValueError(case.name + ': successful native result differs')

    changed_database = case.concurrent is not None or case.outcome == 'append' or case.append_committed
    if changed_database:
        history = expected_history(case)
        rows, count, root = rows_for(history)
        old = before[0][0]
        wanted = ([(old[0], old[1], old[2], count, root)], rows)
    else:
        wanted = before
        count, root = before[0][0][3], before[0][0][4]
    if after != wanted:
        raise ValueError(case.name + ': complete physical metadata/event rows differ')
    acknowledged = case.outcome in ('append', 'concurrent-replay') or case.append_committed
    wanted_commit = u64(count) + root if acknowledged else None
    if observer.committed != wanted_commit:
        raise ValueError(case.name + ': independent write-COMMIT observation differs')
    if not rejected:
        if result[32:] != u64(count) + root + u64(acknowledged):
            raise ValueError(case.name + ': native success lost its read/write commit distinction')
    if case.outcome == 'initial-replay':
        if observer.write_begins or observer.commands != ['BEGIN DEFERRED', 'COMMIT']:
            raise ValueError(case.name + ': initial replay wrote or changed transaction order')
    if case.outcome == 'concurrent-replay' and observer.actions.get(36) != 1:
        raise ValueError(case.name + ': concurrent replay repeated the verifier')
    if case.concurrent is not None and observer.concurrent_history is None:
        raise ValueError(case.name + ': required concurrent SQLite commit did not occur')
    if case.outcome == 'append':
        retained = bytes(observer.banks[0][64:5864])
        v = case.returned_verdict
        if not retained[641] & 8 or retained[1168:1264] != v.receipt + v.owned + b''.join(map(u64, v.consumed)):
            raise ValueError(case.name + ': complete native record lost verdict fields')
    if case.name == 'full_verdict_full_long_profile' and observer.string_pages:
        raise ValueError('Native verifier borrowed an oversized profile before rejecting its length')
    retained_error = None
    if observer.primary is not None:
        retained_kind, retained_cause = observer.retained[observer.primary]
        retained_error = {
            'kind': int(retained_kind),
            'python_type': type(retained_cause).__module__ + '.' + type(retained_cause).__qualname__,
            'message': str(retained_cause),
            'is_callback_object': retained_cause is observer.original_callback_error,
        }
    return {'name': case.name, 'outcome': case.outcome, 'expected_invalid': case.error,
            'retained_error': retained_error,
            'retained_kind': None if case.retained_kind is None else int(case.retained_kind),
            'result_hex': result.hex(), 'native_calls': observer.native_calls,
            'commands': observer.commands, 'callbacks': observer.callback_trace,
            'evidence_pages': observer.pages, 'verdict_pages': observer.string_pages,
            'committed_hex': None if observer.committed is None else observer.committed.hex(),
            'before_sha256': physical_digest(before), 'after_sha256': physical_digest(after),
            'before_rows': physical_rows(before), 'after_rows': physical_rows(after),
            'physical_events': len(after[1]), 'rollback_attempts': observer.rollback_attempts,
            'entry_autocommit': observer.entry_autocommit, 'exit_autocommit': observer.exit_autocommit,
            'secondary_errors': len(observer.secondary), 'codec_selectors': observer.codec_errors}


def observe(verify_image, fold_image, *, progress=None, started_case=None):
    from hia.platform.generation_streaming_verify_v39.mechanical import Images, Observer
    images, rows = Images(verify_image, fold_image), []
    began = time.monotonic_ns()
    manifest = list(cases())
    names = [case.name for case in manifest]
    if len(names) != len(set(names)):
        raise ValueError('Duplicate execution case')
    try:
        with tempfile.TemporaryDirectory(prefix='trnm-v39-verify-') as temporary:
            for index, case in enumerate(manifest):
                if started_case is not None:
                    started_case(case.name)
                path = Path(temporary) / (str(index) + '.sqlite')
                connection = database(path, case.history)
                if case.fault == 'schema-version':
                    connection.execute('PRAGMA user_version=999')
                if case.fault == 'extra-schema':
                    connection.execute('CREATE TABLE unrelated(value INTEGER)')
                if case.fault == 'row-root':
                    connection.execute('UPDATE native_generation_events_v2 SET root=? WHERE sequence=1',
                                       (h('wrong-root'),))
                before = physical(connection)
                initial = before[0][0][3], before[0][0][4]
                if case.fault == 'existing-transaction':
                    connection.execute('BEGIN DEFERRED')
                observer = Observer(connection, path, images, case)
                connection.set_authorizer(observer.authorize)
                try:
                    status, result = observer.run_verify(request(case, initial))
                    connection.set_authorizer(None)
                    if connection.in_transaction:
                        with sqlite3.connect(str(path), isolation_level=None) as independent:
                            after = physical(independent)
                    else:
                        after = physical(connection)
                    row = validate(case, observer, status, result, before, after)
                    rows.append(row)
                    if progress is not None:
                        progress(row)
                finally:
                    connection.set_authorizer(None)
                    # Disposal occurs after the observed lifecycle and is never
                    # counted as a provider retry, rollback or successful call.
                    for slot in observer.slots.values():
                        if slot.get('cursor') is not None:
                            slot['cursor'].close()
                    if connection.in_transaction:
                        connection.rollback()
                    connection.close()
                    observer.retained.clear()
                    observer.banks.allocated.clear()
                    observer.coordinate = observer.state = None
    finally:
        images.close()
    return {'schema': 'trnm.v39.sqlite-native-mechanical-observation.v1',
            'status': 'NATIVE_VERIFY_MECHANICAL_CASES_MATCH', 'cases': rows,
            'native_calls': sum(row['native_calls'] for row in rows),
            'images': images.identities, 'elapsed_ns': time.monotonic_ns() - began,
            'source_recompiled_in_this_phase': False, 'original_rust_compared': False,
            'rust_error_objects_qualified': False, 'public_node_qualified': False,
            'production_activation': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('verify-image', 'fold-image', 'output', 'case-log'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.case_log.exists():
        raise FileExistsError('Fresh execution evidence is required')
    report = {'schema': 'trnm.v39.sqlite-native-mechanical-observation.v1', 'status': 'FAIL',
              'original_rust_compared': False, 'public_node_qualified': False}
    with args.case_log.open('x') as stream:
        def persist(row):
            stream.write(json.dumps(row, sort_keys=True) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
        def started(name):
            persist({'status': 'STARTED', 'name': name})
            print(json.dumps({'case_started': name}), flush=True)
        def progress(row):
            persist({'status': 'PASSED', 'case': row})
            print(json.dumps({'case': row['name'], 'outcome': row['outcome'],
                              'native_calls': row['native_calls']}), flush=True)
        try:
            report = observe(args.verify_image, args.fold_image,
                             progress=progress, started_case=started)
        except BaseException as error:
            report['failure'] = repr(error)
            raise
        finally:
            with args.output.open('x') as output:
                json.dump(report, output, indent=2, sort_keys=True)
                output.write('\n')
    print(json.dumps({key: value for key, value in report.items() if key != 'cases'}
                     | {'cases': len(report['cases'])}, sort_keys=True))


if __name__ == '__main__':
    main()
