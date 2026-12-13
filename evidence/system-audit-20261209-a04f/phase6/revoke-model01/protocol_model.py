"""Finite protocol model and isolated SQLite-journal causal controls.

This is not a Hepta implementation, CURRENT encoder, FinalUse caller, TLA
specification, distributed liveness proof, or power-loss/fsync test.  All effects
are INSERTs into fresh local SQLite journals owned solely by this experiment.
"""
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sqlite3
import sys
import threading
import time
import traceback
from typing import NamedTuple


ROOT = Path('/home/qian-qi/chain-a04f-revoke-finaluse-model-01')
TASK = 'trnm-a04fb8df-revoke-finaluse-model-01'
START = time.monotonic()
DEADLINE = START + 90
MAX_STATES = 80000
MAX_TRANSITIONS = 1500000
MAX_DEPTH = 18
SOURCE_HEPTA = '7b19b2269f57776d464d0f5364dd601a2765ba2b'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def budget():
    if time.monotonic() >= DEADLINE:
        raise TimeoutError('the original 90 second experiment budget is exhausted')


def store(name, value):
    raw = json.dumps(value, sort_keys=True, indent=2).encode() + b'\n'
    if len(raw) > 8 * 1024 * 1024:
        raise RuntimeError('bounded evidence file exceeded 8 MiB')
    with (ROOT / name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': str(ROOT / name), 'bytes': len(raw), 'sha256': sha(raw)}


class Core(NamedTuple):
    snapshot: int = 0
    fence: int = 0
    current: int = 0
    floor: int = 0
    ack: int = 0
    up: int = 1
    crashes: int = 0
    receipts: int = 0
    tries0: int = 0
    tries1: int = 0
    effects0: int = 0
    effects1: int = 0
    dedup0: int = 0
    dedup1: int = 0
    pending_op: int = -1
    pending_payload: int = 0
    external_rollback: int = 0


def core_next(state, variant):
    """One step. fence is the local durable revocation epoch/tombstone.

    CURRENT observations are deliberately NOT authorizations.  Receiver policy
    and verified withdrawal authority are explicit model assumptions.  This
    scope is permanently revoked; re-grants and new scopes are outside the model.
    """
    if not state.external_rollback:
        values = {'external_rollback': 1}
        if variant == 'rollback_couples_local_authority':
            values.update(fence=0, dedup0=0, dedup1=0)
        yield 'ExternalChainHeadRollback', state._replace(**values)
    if not state.up:
        yield 'RecoverProcessRetainDurableState', state._replace(up=1)
        return
    if state.crashes < 2:
        yield 'CrashLoseOnlyVolatilePending', state._replace(
            up=0, crashes=state.crashes + 1, pending_op=-1, pending_payload=0)
    if not state.snapshot:
        yield 'PersistVerifiedSuccessorSnapshotAndWitness', state._replace(snapshot=1)
    if state.snapshot and not state.fence:
        yield 'CommitSharedFenceEpochAndExactIntent', state._replace(fence=1)
    publication_allowed = state.fence or variant == 'publication_ack_before_fence'
    if state.snapshot and not state.current and publication_allowed:
        yield 'DurablyPublishModelCurrent', state._replace(current=1)
    if state.current and not state.floor and publication_allowed:
        yield 'DurablyAdvanceTrustedFloor', state._replace(floor=1)
    if state.current and state.floor and not state.ack and publication_allowed:
        yield 'ReturnRevocationAcknowledgement', state._replace(ack=1)
    for op in range(2):
        bit = 1 << op
        if not state.receipts & bit and not state.current:
            yield f'ObserveModelCurrent.op{op}.epoch0', state._replace(receipts=state.receipts | bit)
        tries = getattr(state, f'tries{op}')
        if not state.receipts & bit or tries >= 2 or state.pending_op != -1:
            continue
        for payload in (1, 2):
            values = {f'tries{op}': tries + 1}
            old_dedup = getattr(state, f'dedup{op}')
            if old_dedup == payload:
                outcome = 'CachedReceiptNoNewEffect'
            elif old_dedup:
                outcome = 'RejectConflictingPayload'
            elif state.fence and variant != 'unchecked_last_current':
                outcome = 'RejectStaleEpochOrRevokedScope'
            else:
                outcome = 'CommitEffect'
                values[f'effects{op}'] = getattr(state, f'effects{op}') + 1
                if variant == 'effect_before_durable_dedup':
                    values.update(pending_op=op, pending_payload=payload)
                else:
                    values[f'dedup{op}'] = payload
            yield f'Deliver.op{op}.payload{payload}.{outcome}', state._replace(**values)
    if state.pending_op != -1:
        yield 'PersistDedupAfterSeparateEffect', state._replace(
            **{f'dedup{state.pending_op}': state.pending_payload},
            pending_op=-1, pending_payload=0)


def core_violations(before, after, action):
    found = []
    if after.fence < before.fence:
        found.append('local_epoch_rollback')
    if any(getattr(before, f'dedup{i}') and not getattr(after, f'dedup{i}') for i in range(2)):
        found.append('dedup_rollback')
    if after.ack and not (after.snapshot and after.fence and after.current and after.floor):
        found.append('ack_before_durable_fence_and_publication')
    for op in range(2):
        count = getattr(before, f'effects{op}')
        if getattr(after, f'effects{op}') <= count:
            continue
        if before.fence:
            found.append('stale_effect_after_fence')
        if before.ack:
            found.append('stale_effect_after_ack')
        if count:
            found.append('duplicate_effect')
        if getattr(before, f'dedup{op}'):
            found.append('effect_reexecutes_committed_operation')
    return found


class Cas(NamedTuple):
    prepared: int = 0
    calls0: int = 0
    calls1: int = 0
    winner: int = 0
    committed: int = 0
    current: int = 0
    floor: int = 0
    acknowledged: int = 0
    up: int = 1
    crashes: int = 0
    external_rollback: int = 0


def cas_next(state, variant):
    if not state.external_rollback:
        yield 'ExternalChainHeadRollback', state._replace(external_rollback=1)
    if not state.up:
        yield 'RecoverRetainWinningIntent', state._replace(up=1)
        return
    if state.crashes < 2:
        yield 'Crash', state._replace(up=0, crashes=state.crashes + 1)
    for op in range(2):
        intent = op + 1
        bit = 1 << op
        if not state.prepared & bit:
            yield f'PersistIntent{intent}Snapshot', state._replace(prepared=state.prepared | bit)
        calls = getattr(state, f'calls{op}')
        if state.prepared & bit and calls < 2:
            values = {f'calls{op}': calls + 1}
            if state.winner == intent:
                outcome = 'ReturnOriginalCommittedIntent'
            elif state.winner == 0 or variant == 'ignore_expected_head':
                values.update(winner=intent, committed=state.committed | bit)
                outcome = 'CommitFenceCAS'
            else:
                outcome = 'RejectChangedExpectedHeadAndEpoch'
            yield f'CAS.intent{intent}.{outcome}', state._replace(**values)
        if state.winner == intent:
            if not state.current:
                yield f'PublishWinningIntent{intent}', state._replace(current=intent)
            if state.current == intent and not state.floor:
                yield f'FloorWinningIntent{intent}', state._replace(floor=intent)
            if state.current == intent and state.floor == intent and not state.acknowledged & bit:
                yield f'AcknowledgeWinningIntent{intent}', state._replace(acknowledged=state.acknowledged | bit)


def cas_violations(before, after, action):
    found = []
    if after.committed == 3:
        found.append('two_successful_cas_for_same_expected_head')
    if before.winner and after.winner != before.winner:
        found.append('winning_intent_replaced')
    if after.current and after.current != after.winner:
        found.append('publication_does_not_match_winning_intent')
    if after.floor and after.floor != after.winner:
        found.append('floor_does_not_match_winning_intent')
    if after.acknowledged and (not after.winner or after.acknowledged != 1 << (after.winner - 1)
                              or after.current != after.winner or after.floor != after.winner):
        found.append('acknowledged_wrong_or_incomplete_intent')
    return found


def conditional_recovery(state, transitions, variant):
    """There exists this finite completion with no further faults/rollback.

    This is not a fair-scheduling or asynchronous-network liveness theorem.
    Recovered revocation ACK never means reopening the revoked scope.
    """
    original = state
    actions = []
    for _ in range(5):
        if isinstance(state, Core):
            if not state.fence:
                return None
            if state.up and state.current and state.floor and state.ack:
                if (state.fence != original.fence or state.dedup0 != original.dedup0
                        or state.dedup1 != original.dedup1 or state.effects0 != original.effects0
                        or state.effects1 != original.effects1):
                    raise AssertionError('recovery changed committed authority/effects')
                return actions
            wanted = ('RecoverProcessRetainDurableState', 'DurablyPublishModelCurrent',
                      'DurablyAdvanceTrustedFloor', 'ReturnRevocationAcknowledgement')
        else:
            if not state.winner:
                return None
            target = state.winner
            if (state.up and state.current == target and state.floor == target
                    and state.acknowledged == 1 << (target - 1)):
                if state.winner != original.winner or state.committed != original.committed:
                    raise AssertionError('recovery replaced durable winning intent')
                return actions
            wanted = ('RecoverRetainWinningIntent', f'PublishWinningIntent{target}',
                      f'FloorWinningIntent{target}', f'AcknowledgeWinningIntent{target}')
        candidates = dict(transitions(state, variant))
        action = next((name for name in wanted if name in candidates), None)
        if action is None:
            raise AssertionError('durable intent cannot complete under the declared no-new-fault schedule')
        state = candidates[action]
        actions.append(action)
    raise AssertionError('declared bounded recovery path did not complete')


def reconstruct(states, parents, actions, index, final_action=None, final_state=None):
    selected = []
    while index != -1:
        selected.append(index)
        index = parents[index]
    selected.reverse()
    result = [{'step': 0, 'action': 'Initial', 'state': states[selected[0]]._asdict()}]
    for ordinal, index in enumerate(selected[1:], 1):
        result.append({'step': ordinal, 'action': actions[index], 'state': states[index]._asdict()})
    if final_action is not None:
        result.append({'step': len(result), 'action': final_action, 'state': final_state._asdict()})
    return result


def enumerate_case(name, initial, transitions, inspect, required):
    budget()
    started = time.monotonic()
    states = [initial]
    visited = {initial: 0}
    parents = [-1]
    actions = ['Initial']
    depths = [0]
    queue = deque([0])
    failures = {}
    coverage = {'positive_effect': False, 'cached_receipt_after_revocation': False,
                'conflicting_payload_refused': False, 'stale_delivery_refused': False,
                'external_head_rollback': False, 'cas_same_intent_retry': False,
                'cas_other_intent_rejected': False}
    edges = 0
    recovery_checks = 0
    max_recovery_steps = 0
    cutoff = None
    completed_goal = False
    while queue:
        if edges % 256 == 0:
            budget()
        index = queue.popleft()
        state = states[index]
        if not required:
            recovery = conditional_recovery(state, transitions, name)
            if recovery is not None:
                recovery_checks += 1
                max_recovery_steps = max(max_recovery_steps, len(recovery))
        for action, successor in transitions(state, name):
            edges += 1
            coverage['positive_effect'] |= action.endswith('.CommitEffect')
            coverage['cached_receipt_after_revocation'] |= (action.endswith('.CachedReceiptNoNewEffect')
                                                           and bool(getattr(state, 'ack', 0)))
            coverage['conflicting_payload_refused'] |= action.endswith('.RejectConflictingPayload')
            coverage['stale_delivery_refused'] |= action.endswith('.RejectStaleEpochOrRevokedScope')
            coverage['external_head_rollback'] |= action == 'ExternalChainHeadRollback'
            coverage['cas_same_intent_retry'] |= action.endswith('.ReturnOriginalCommittedIntent')
            coverage['cas_other_intent_rejected'] |= action.endswith('.RejectChangedExpectedHeadAndEpoch')
            for violation in inspect(state, successor, action):
                if violation not in failures:
                    failures[violation] = reconstruct(states, parents, actions, index, action, successor)
            if required and set(required) <= set(failures):
                completed_goal = True
                break
            if not required and failures:
                completed_goal = True
                break
            if edges >= MAX_TRANSITIONS:
                cutoff = 'transition_limit'
                break
            if successor not in visited:
                if depths[index] >= MAX_DEPTH:
                    cutoff = 'depth_limit'
                    break
                if len(states) >= MAX_STATES:
                    cutoff = 'state_limit'
                    break
                visited[successor] = len(states)
                queue.append(len(states))
                states.append(successor)
                parents.append(index)
                actions.append(action)
                depths.append(depths[index] + 1)
        if cutoff or completed_goal:
            break
    exhaustive = not queue and not cutoff and not completed_goal
    if cutoff:
        status = 'NOT_EXHAUSTED'
    elif required:
        status = 'EXPECTED_COUNTEREXAMPLES_FOUND' if set(required) <= set(failures) else 'EXPECTED_COUNTEREXAMPLE_MISSING'
    else:
        status = 'FINITE_BOUND_EXHAUSTED_NO_SAFETY_VIOLATION' if exhaustive and not failures else 'SAFETY_VIOLATION_FOUND'
    return {'case': name, 'status': status, 'graph_exhausted': exhaustive,
            'states': len(states), 'transitions': edges, 'max_reached_depth': max(depths),
            'limits': {'states': MAX_STATES, 'transitions': MAX_TRANSITIONS, 'depth': MAX_DEPTH},
            'cutoff': cutoff, 'required_counterexamples': required,
            'shortest_counterexamples': failures, 'coverage': coverage,
            'conditional_recovery_states_checked': recovery_checks,
            'max_conditional_recovery_steps': max_recovery_steps,
            'elapsed_seconds': time.monotonic() - started,
            'scope': 'explicit finite protocol model; no production API or general proof'}


class Journal:
    def __init__(self, name):
        self.path = ROOT / (name + '.sqlite3')
        if self.path.exists():
            raise RuntimeError('journal target already exists')
        self.events = []
        self.event_lock = threading.Lock()
        connection = self.connect()
        connection.executescript('''
            CREATE TABLE authority(id INTEGER PRIMARY KEY, epoch INTEGER NOT NULL,
              gate INTEGER NOT NULL, snapshot INTEGER NOT NULL, model_current INTEGER NOT NULL,
              floor INTEGER NOT NULL, ack INTEGER NOT NULL, intent TEXT NOT NULL);
            INSERT INTO authority VALUES (1,0,1,0,0,0,0,'');
            CREATE TABLE effects(id INTEGER PRIMARY KEY AUTOINCREMENT, op TEXT NOT NULL,
              payload TEXT NOT NULL, receipt_epoch INTEGER NOT NULL, authority_epoch INTEGER NOT NULL);
            CREATE TABLE dedup(op TEXT PRIMARY KEY, payload TEXT NOT NULL, effect_id INTEGER NOT NULL);
            CREATE TABLE preparation(intent TEXT PRIMARY KEY);
        ''')
        connection.close()

    def connect(self):
        connection = sqlite3.connect(str(self.path), isolation_level=None, timeout=5)
        connection.execute('PRAGMA journal_mode=WAL')
        connection.execute('PRAGMA synchronous=FULL')
        connection.execute('PRAGMA busy_timeout=5000')
        return connection

    def event(self, name, **data):
        with self.event_lock:
            self.events.append({'sequence': len(self.events) + 1, 'event': name, **data})

    def observe(self):
        connection = self.connect()
        row = connection.execute('SELECT epoch,model_current FROM authority WHERE id=1').fetchone()
        connection.close()
        if row != (0, 0):
            raise AssertionError('positive observation must occur at the initial model CURRENT')
        self.event('ActualModelCurrentRead', epoch=row[0], head=row[1])
        return row[0]

    def receiver(self, op, payload, receipt_epoch, protected=True):
        connection = self.connect()
        try:
            # No deferred-read upgrade and no INSERT-only retry.  Revocation
            # uses this same database's write serialization domain.
            connection.execute('BEGIN IMMEDIATE')
            prior = connection.execute('SELECT payload,effect_id FROM dedup WHERE op=?', (op,)).fetchone()
            epoch, gate = connection.execute('SELECT epoch,gate FROM authority WHERE id=1').fetchone()
            if prior:
                result = 'CACHED_RECEIPT' if prior[0] == payload else 'CONFLICT'
            elif protected and (not gate or epoch != receipt_epoch):
                result = 'STALE_REJECTED'
            else:
                cursor = connection.execute(
                    'INSERT INTO effects(op,payload,receipt_epoch,authority_epoch) VALUES (?,?,?,?)',
                    (op, payload, receipt_epoch, epoch))
                connection.execute('INSERT INTO dedup VALUES (?,?,?)', (op, payload, cursor.lastrowid))
                result = 'EFFECT_COMMITTED'
            connection.execute('COMMIT')
            self.event(result, op=op, payload=payload, receipt_epoch=receipt_epoch, actual_epoch=epoch)
            return result
        except Exception:
            if connection.in_transaction:
                connection.execute('ROLLBACK')
            raise
        finally:
            connection.close()

    def stage(self, stage, intent='withdrawal-A'):
        connection = self.connect()
        try:
            connection.execute('BEGIN IMMEDIATE')
            if stage == 'snapshot':
                connection.execute('INSERT INTO preparation VALUES (?)', (intent,))
                connection.execute('UPDATE authority SET snapshot=1 WHERE id=1')
            elif stage == 'fence':
                cursor = connection.execute('''UPDATE authority SET epoch=1,gate=0,intent=?
                    WHERE id=1 AND epoch=0 AND model_current=0 AND gate=1 AND snapshot=1''', (intent,))
                if cursor.rowcount != 1:
                    raise AssertionError('exact expected head/epoch CAS must win exactly once here')
            elif stage in ('current', 'floor', 'ack'):
                row = connection.execute('SELECT epoch,gate,snapshot,model_current,floor,intent FROM authority').fetchone()
                if row[0:3] != (1, 0, 1) or row[5] != intent:
                    raise AssertionError('publication/recovery must use the actual durable winning intent')
                if stage == 'current':
                    connection.execute('UPDATE authority SET model_current=1 WHERE id=1')
                elif stage == 'floor':
                    if row[3] != 1:
                        raise AssertionError('floor cannot precede current')
                    connection.execute('UPDATE authority SET floor=1 WHERE id=1')
                else:
                    if row[3:5] != (1, 1):
                        raise AssertionError('ack cannot precede current and floor')
                    connection.execute('UPDATE authority SET ack=1 WHERE id=1')
            else:
                raise AssertionError('unknown model publication stage')
            connection.execute('COMMIT')
            self.event('DurableModelStageCommitted', stage=stage, intent=intent)
        except Exception:
            if connection.in_transaction:
                connection.execute('ROLLBACK')
            raise
        finally:
            connection.close()

    def revoke(self):
        for stage in ('snapshot', 'fence', 'current', 'floor', 'ack'):
            self.stage(stage)

    def view(self):
        connection = self.connect()
        result = {'authority': connection.execute('SELECT * FROM authority').fetchall(),
                  'effects': connection.execute('SELECT * FROM effects ORDER BY id').fetchall(),
                  'dedup': connection.execute('SELECT * FROM dedup ORDER BY op').fetchall()}
        connection.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        connection.close()
        result['events'] = list(self.events)
        result['journal_sha256_after_checkpoint'] = sha(self.path.read_bytes())
        return result


def ordered_race(name, protected):
    journal = Journal(name)
    observed = threading.Event()
    revoked = threading.Event()
    failures = []
    outputs = []

    def actor():
        try:
            receipt = journal.observe()
            observed.set()
            if not revoked.wait(8):
                raise TimeoutError('withdrawal must commit before the paused effect is resumed')
            outputs.append(journal.receiver('operation-A', 'payload-A', receipt, protected))
        except BaseException as error:
            failures.append(repr(error))
            observed.set()

    def revoker():
        try:
            if not observed.wait(8):
                raise TimeoutError('the actual last CURRENT read was not observed')
            journal.revoke()
            revoked.set()
        except BaseException as error:
            failures.append(repr(error))
            revoked.set()

    workers = [threading.Thread(target=actor), threading.Thread(target=revoker)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(12)
    if any(worker.is_alive() for worker in workers) or failures:
        raise RuntimeError({'thread_failures': failures, 'alive': [w.is_alive() for w in workers]})
    state = journal.view()
    expected = 'STALE_REJECTED' if protected else 'EFFECT_COMMITTED'
    assert outputs == [expected], (outputs, state)
    assert len(state['effects']) == (0 if protected else 1)
    if not protected:
        assert state['effects'][0][-2:] == (0, 1)
    return {'case': name, 'passed': True, 'protected': protected, 'output': outputs, 'actual': state,
            'scope': 'local protocol-model concurrent schedule witness; effects are this new SQLite journal only'}


def real_controls():
    cases = [ordered_race('last_current_without_shared_fence', False),
             ordered_race('same_schedule_with_shared_fence', True)]
    budget()
    journal = Journal('positive_then_revoked_receipt_replay')
    receipt = journal.observe()
    assert journal.receiver('operation-A', 'payload-A', receipt) == 'EFFECT_COMMITTED'
    journal.revoke()
    assert journal.receiver('operation-A', 'payload-A', receipt) == 'CACHED_RECEIPT'
    assert journal.receiver('operation-A', 'payload-B', receipt) == 'CONFLICT'
    assert journal.receiver('operation-B', 'payload-A', receipt) == 'STALE_REJECTED'
    state = journal.view()
    assert len(state['effects']) == 1 and len(state['dedup']) == 1
    cases.append({'case': 'positive_then_revoked_receipt_replay', 'passed': True, 'actual': state})
    for prefix_count in (2, 3, 4):
        journal = Journal('durable_intent_connection_reopen_' + str(prefix_count))
        receipt = journal.observe()
        stages = ('snapshot', 'fence', 'current', 'floor', 'ack')
        for stage in stages[:prefix_count]:
            journal.stage(stage)
        # Every stage closes its real connection.  This exercises readback of
        # committed SQLite data; it is NOT a killed process or power loss.
        assert journal.receiver('operation-A', 'payload-A', receipt) == 'STALE_REJECTED'
        for stage in stages[prefix_count:]:
            journal.stage(stage)
        state = journal.view()
        assert state['authority'][0][1:7] == (1, 0, 1, 1, 1, 1)
        assert not state['effects']
        cases.append({'case': 'durable_intent_connection_reopen_' + str(prefix_count),
                      'passed': True, 'actual': state,
                      'scope': 'connection reopen after actual commits; logical process crashes are covered only by the finite model'})
    # Competing exact-head writers run against the very same serialized store.
    journal = Journal('two_competing_expected_head_cas')
    journal.stage('snapshot', 'withdrawal-A')
    connection = journal.connect()
    connection.execute("INSERT INTO preparation VALUES ('withdrawal-B')")
    connection.close()
    barrier = threading.Barrier(2)
    outcomes = []
    failures = []

    def contender(intent):
        connection = journal.connect()
        try:
            barrier.wait(timeout=8)
            connection.execute('BEGIN IMMEDIATE')
            cursor = connection.execute('''UPDATE authority SET epoch=1,gate=0,intent=?
                WHERE id=1 AND epoch=0 AND model_current=0 AND gate=1 AND snapshot=1''', (intent,))
            outcome = 'WIN' if cursor.rowcount == 1 else 'CAS_CONFLICT'
            connection.execute('COMMIT')
            journal.event('ActualCAS', intent=intent, outcome=outcome)
            outcomes.append((intent, outcome))
        except BaseException as error:
            failures.append(repr(error))
            if connection.in_transaction:
                connection.execute('ROLLBACK')
        finally:
            connection.close()

    workers = [threading.Thread(target=contender, args=(name,)) for name in ('withdrawal-A', 'withdrawal-B')]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(12)
    if failures or any(worker.is_alive() for worker in workers):
        raise RuntimeError({'cas_thread_failures': failures})
    assert sorted(result for _, result in outcomes) == ['CAS_CONFLICT', 'WIN']
    winner = next(intent for intent, outcome in outcomes if outcome == 'WIN')
    for stage in ('current', 'floor', 'ack'):
        journal.stage(stage, winner)
    state = journal.view()
    assert state['authority'][0][-1] == winner and not state['effects']
    cases.append({'case': 'two_competing_expected_head_cas', 'passed': True, 'outcomes': outcomes, 'actual': state})
    return cases


def environment():
    entry = next(line.split(':', 2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines()
                 if line.startswith('0::'))
    cgroup = Path('/sys/fs/cgroup') / entry.lstrip('/')
    cpu = (cgroup / 'cpu.max').read_text().strip()
    memory = (cgroup / 'memory.max').read_text().strip()
    quota, period = cpu.split()
    if quota == 'max' or int(quota) > int(period) or memory == 'max' or int(memory) > 268435456:
        raise RuntimeError('required 1 CPU / 256 MiB supervisor limits are absent')
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(allowed)})
    return {'python': sys.version, 'executable': sys.executable, 'platform': platform.platform(),
            'sqlite_version': sqlite3.sqlite_version, 'cpu_max': cpu, 'memory_max': memory,
            'affinity': sorted(os.sched_getaffinity(0)), 'cgroup': str(cgroup)}


def main():
    if len(sys.argv) != 3:
        raise RuntimeError('exact expected source and plan hashes required')
    source = Path(__file__)
    source_raw = source.read_bytes()
    plan_raw = (ROOT / 'model-plan.json').read_bytes()
    if sha(source_raw) != sys.argv[1] or sha(plan_raw) != sys.argv[2]:
        raise RuntimeError('frozen input identity mismatch')
    plan = json.loads(plan_raw)
    if plan['task_id'] != TASK or plan['source']['sha256'] != sha(source_raw):
        raise RuntimeError('task/source binding mismatch')
    if ROOT.is_symlink() or source.is_symlink() or (ROOT / 'model-plan.json').is_symlink():
        raise RuntimeError('private source input must not be a symlink')
    store('RUN_STARTED.json', {'task_id': TASK, 'started_utc': datetime.now(timezone.utc).isoformat(),
                             'source_sha256': sha(source_raw), 'plan_sha256': sha(plan_raw)})
    result = {'task_id': TASK, 'status': 'RUNNING', 'source_sha256': sha(source_raw),
              'plan_sha256': sha(plan_raw), 'hepta_reference_commit': SOURCE_HEPTA,
              'hepta_source_imported_or_executed': False, 'hepta_repository_or_service_modified': False,
              'real_finaluse_invoked': False, 'checkpoint_encoded': False,
              'production_gap_closed': False, 'qualification': False,
              'protocol_models': [], 'local_journal_controls': []}
    failure = None
    try:
        result['environment'] = environment()
        result['local_journal_controls'] = real_controls()
        cases = [
            ('shared_transaction_protocol', Core(), core_next, core_violations, []),
            ('unchecked_last_current', Core(), core_next, core_violations, ['stale_effect_after_fence']),
            ('effect_before_durable_dedup', Core(), core_next, core_violations, ['duplicate_effect']),
            ('publication_ack_before_fence', Core(), core_next, core_violations,
             ['ack_before_durable_fence_and_publication', 'stale_effect_after_ack']),
            ('rollback_couples_local_authority', Core(), core_next, core_violations,
             ['local_epoch_rollback', 'dedup_rollback', 'duplicate_effect']),
            ('exact_expected_head_cas', Cas(), cas_next, cas_violations, []),
            ('ignore_expected_head', Cas(), cas_next, cas_violations, ['two_successful_cas_for_same_expected_head']),
        ]
        for args in cases:
            record = enumerate_case(*args)
            result['protocol_models'].append(record)
            print(json.dumps({'case': record['case'], 'status': record['status'],
                              'states': record['states'], 'transitions': record['transitions']}, sort_keys=True), flush=True)
        correct = [item for item in result['protocol_models'] if not item['required_counterexamples']]
        mutants = [item for item in result['protocol_models'] if item['required_counterexamples']]
        assert len(correct) == 2 and all(item['status'] == 'FINITE_BOUND_EXHAUSTED_NO_SAFETY_VIOLATION' for item in correct)
        assert len(mutants) == 5 and all(item['status'] == 'EXPECTED_COUNTEREXAMPLES_FOUND' for item in mutants)
        coverage = correct[0]['coverage']
        assert all(coverage[key] for key in ('positive_effect', 'cached_receipt_after_revocation',
                                           'conflicting_payload_refused', 'stale_delivery_refused', 'external_head_rollback'))
        assert correct[1]['coverage']['cas_same_intent_retry'] and correct[1]['coverage']['cas_other_intent_rejected']
        assert all(item['conditional_recovery_states_checked'] > 0 for item in correct)
        result['status'] = 'FINITE_MODEL_AND_LOCAL_JOURNAL_CONTROLS_PASS'
    except BaseException as error:
        failure = {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}
        result['status'] = 'FAILED_OR_NOT_EXHAUSTED'
    finally:
        result['failure'] = failure
        result['elapsed_seconds'] = time.monotonic() - START
        result['peak_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['input_terminal_readback'] = {
            'source_sha256': sha(source.read_bytes()), 'plan_sha256': sha((ROOT / 'model-plan.json').read_bytes())}
        result['input_terminal_readback']['matched'] = (
            result['input_terminal_readback']['source_sha256'] == sys.argv[1]
            and result['input_terminal_readback']['plan_sha256'] == sys.argv[2])
        if not result['input_terminal_readback']['matched']:
            result['status'] = 'SOURCE_IDENTITY_CHANGED'
        result['bounds'] = {'operation_ids': 2, 'payload_identities': 2, 'crashes_per_path': 2,
                            'deliveries_per_operation': 2, 'withdrawals_per_scope': 1,
                            'competing_cas_intents': 2, 'external_head_rollbacks': 1,
                            'depth': MAX_DEPTH, 'states_per_case': MAX_STATES,
                            'transitions_per_case': MAX_TRANSITIONS, 'internal_seconds': 90}
        result['limitations'] = [
            'Explicit finite safety enumeration and conditional no-new-fault recovery only.',
            'No asynchronous-network liveness, unbounded proof, hardware power-loss or fsync proof.',
            'Actual effects are only fresh local SQLite INSERTs; no Hepta FinalUse API was invoked.',
            'SQLite receiver and revoker share one write serialization domain; asynchronous epoch replicas do not satisfy this assumption.',
            'Revoked scope stays closed; no re-grant or gate reopening is authorized by CURRENT publication.',
            'Verified withdrawal authorization, actual FinalUse authorization, initial trust and cryptographic identity are explicit assumptions, not implemented caller booleans.',
            'Hepta Revoke-to-signed-CURRENT publication and actual recipient effect fence remain open production work.',
            'A cached receipt after withdrawal is historical evidence and performs no new effect.',
            'External chain rollback cannot roll back durable local epoch or dedup in the correct model.',
        ]
        receipt = store('result.json', result)
        print(json.dumps({'task_id': TASK, 'status': result['status'], 'result': receipt,
                          'elapsed_seconds': result['elapsed_seconds'], 'peak_rss_kib': result['peak_rss_kib'],
                          'production_gap_closed': False}, sort_keys=True), flush=True)
    return 0 if result['status'] == 'FINITE_MODEL_AND_LOCAL_JOURNAL_CONTROLS_PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
