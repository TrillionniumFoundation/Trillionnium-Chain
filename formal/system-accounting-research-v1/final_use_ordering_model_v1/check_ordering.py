"""Finite abstract authorization/order calculation, no project or network calls."""
from dataclasses import dataclass, replace
from itertools import permutations
from pathlib import Path
import datetime
import hashlib
import json
import platform
import sys
import time


@dataclass(frozen=True)
class Record:
    operation: int
    binding: int
    sources: int
    first_position: int
    withdrawal_at_start: int


@dataclass(frozen=True)
class State:
    withdrawn: int = 0
    records: tuple = ()
    completed: frozenset = frozenset()


def revoke(state, dataset):
    return replace(state, withdrawn=state.withdrawn | (1 << dataset))


def start(state, operation, binding, sources, position):
    existing = next((r for r in state.records if r.operation == operation), None)
    if existing is not None:
        if (existing.binding, existing.sources) == (binding, sources):
            return state, 'prior-record-no-new-start'
        return state, 'binding-conflict'
    if sources & state.withdrawn:
        return state, 'withdrawn-denied'
    record = Record(operation, binding, sources, position, state.withdrawn)
    return replace(state, records=tuple(sorted((*state.records, record), key=lambda r: r.operation))), 'started'


def complete(state, operation):
    if any(r.operation == operation for r in state.records):
        return replace(state, completed=state.completed | {operation})
    return state


def projection(state):
    # Historical position/revision are intentionally excluded, never rewritten.
    return (state.withdrawn, tuple((r.operation, r.binding, r.sources) for r in state.records), state.completed)


def check_state(state):
    ids = [r.operation for r in state.records]
    assert len(ids) == len(set(ids))
    assert state.completed <= set(ids)
    for r in state.records:
        assert not r.sources & r.withdrawal_at_start


EVENTS = ('read0', 'read1', 'start0', 'start1', 'revoke0', 'revoke1', 'complete0', 'complete1')
SOURCES = (0b01, 0b11)


def independent_order_oracle(order):
    positions = {event: index for index, event in enumerate(order)}
    expected_started = set()
    expected_completed = set()
    for q, dependencies in enumerate(SOURCES):
        if all(positions[f'start{q}'] < positions[f'revoke{d}'] for d in (0, 1) if dependencies & (1 << d)):
            expected_started.add(q)
            if positions[f'start{q}'] < positions[f'complete{q}']:
                expected_completed.add(q)
    return expected_started, expected_completed


def run_trace(order, inject=False):
    state = State()
    local_views = [None, None]
    actual_new_starts = 0
    for position, event in enumerate(order):
        before = state
        q = int(event[-1])
        if event.startswith('read'):
            local_views[q] = state.withdrawn
        elif event.startswith('revoke'):
            state = revoke(state, q)
        elif event.startswith('start'):
            state, status = start(state, q, 100 + q, SOURCES[q], position)
            actual_new_starts += status == 'started'
        elif event.startswith('complete'):
            state = complete(state, q)
        else:
            raise AssertionError(event)
        assert before.withdrawn & state.withdrawn == before.withdrawn
        check_state(state)
        if inject and position == 2:
            # Abstract loss of volatile observations, not an actual process crash.
            saved = state
            local_views[:] = [None, None]
            assert state == saved
        if inject and position == 5:
            # A restored local view is not an authority update or a use capability.
            saved = state
            local_views[:] = [0, 0]
            assert state == saved
    if inject:
        for q in (0, 1):
            before = state
            state, status = start(state, q, 100 + q, SOURCES[q], 8 + q)
            assert status != 'started'
            assert state == before
            state, status = start(state, q, 200 + q, SOURCES[q], 10 + q)
            assert state == before
            if any(r.operation == q for r in state.records):
                assert status == 'binding-conflict'
    check_state(state)
    assert actual_new_starts == len(state.records)
    return state


def main():
    output = Path(sys.argv[1])
    assert not output.exists(), 'create-only result'
    begun = time.perf_counter()
    cpu_begun = time.process_time()
    counters = {'revoke_revoke': 0, 'start_revoke': 0, 'start_start_distinct': 0, 'related_fresh_noncommuting': 0, 'unrelated_commuting': 0, 'trace_orders': 0, 'trace_runs_including_injections': 0, 'oracle_comparisons': 0, 'projection_comparisons': 0, 'mismatches': 0}
    for withdrawn in range(16):
        state = State(withdrawn)
        for d in range(4):
            for e in range(4):
                assert projection(revoke(revoke(state, d), e)) == projection(revoke(revoke(state, e), d))
                counters['revoke_revoke'] += 1
        for sources in range(16):
            for d in range(4):
                a = revoke(start(state, 0, 100, sources, 0)[0], d)
                b = start(revoke(state, d), 0, 100, sources, 1)[0]
                equal = projection(a) == projection(b)
                expected_noncommuting = bool(sources & (1 << d)) and not bool(sources & withdrawn)
                assert equal == (not expected_noncommuting)
                counters['start_revoke'] += 1
                counters['related_fresh_noncommuting'] += expected_noncommuting
                counters['unrelated_commuting'] += not bool(sources & (1 << d))
            for other in range(16):
                a = start(start(state, 0, 100, sources, 0)[0], 1, 101, other, 1)[0]
                b = start(start(state, 1, 101, other, 0)[0], 0, 100, sources, 1)[0]
                assert projection(a) == projection(b)
                counters['start_start_distinct'] += 1
    distribution = {}
    for order in permutations(EVENTS):
        expected_started, expected_completed = independent_order_oracle(order)
        baseline = run_trace(order)
        inserted = run_trace(order, inject=True)
        for actual in (baseline, inserted):
            assert {r.operation for r in actual.records} == expected_started
            assert set(actual.completed) == expected_completed
            counters['oracle_comparisons'] += 1
        assert projection(baseline) == projection(inserted)
        counters['projection_comparisons'] += 1
        counters['trace_orders'] += 1
        counters['trace_runs_including_injections'] += 2
        label = f'started={len(expected_started)},completed={len(expected_completed)}'
        distribution[label] = distribution.get(label, 0) + 1
    assert counters['trace_orders'] == 40320
    source = Path(__file__).read_bytes()
    result = {'schema': 'TRNM-FINAL-USE-ORDERING-FINITE1', 'status': 'FINITE_ABSTRACT_MODEL_PASSED', 'ended_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'source_sha256': hashlib.sha256(source).hexdigest(), 'source_bytes': len(source), 'runtime': {'python': sys.version, 'platform': platform.platform(), 'wall_seconds': time.perf_counter() - begun, 'process_cpu_seconds': time.process_time() - cpu_begun}, 'counts': counters, 'trace_distribution': distribution, 'dataset_universe': 4, 'trace_dataset_universe': 2, 'trace_operation_ids': 2, 'equality_is_observational_projection_not_signed_history': True, 'source_binding_values_are_abstract_symbols': True, 'real_crashes_or_threads': 0, 'project_or_network_calls': 0, 'production_authority_implemented': False, 'Byzantine_or_PQ_qualification': False, 'top_level_blockers_closed': 0}
    with output.open('x') as f:
        json.dump(result, f, ensure_ascii=False, sort_keys=True, indent=2)
        f.write('\n')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
