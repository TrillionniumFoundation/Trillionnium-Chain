"""Independent reverse-ancestry oracle for the finite reference experiments.

Does not read the source/child indexes, call indexed_affected, or reuse its
forward traversal. Each target independently walks its own ancestor closure.
"""

from dataclasses import dataclass
from typing import Iterable, Mapping


@dataclass(frozen=True)
class OracleResult:
    affected: frozenset[str]
    ancestor_vertex_reads: int
    parent_edge_reads: int


def ancestry_oracle(
    records: Mapping[str, tuple[tuple[str, ...], tuple[str, ...]]],
    withdrawn: Iterable[str],
) -> OracleResult:
    # records[mid] = (direct source identities, parent identities).
    withdrawn_set = set(withdrawn)
    affected = set()
    vertex_reads = 0
    edge_reads = 0
    for target in records:
        pending = [target]
        seen = set()
        while pending:
            ancestor = pending.pop()
            if ancestor in seen:
                continue
            if ancestor not in records:
                raise ValueError("oracle refuses an unknown parent")
            seen.add(ancestor)
            vertex_reads += 1
            direct_sources, parents = records[ancestor]
            if withdrawn_set.intersection(direct_sources):
                affected.add(target)
                break
            edge_reads += len(parents)
            pending.extend(parents)
    return OracleResult(frozenset(affected), vertex_reads, edge_reads)


def linear_parent_oracle(
    records: Mapping[str, tuple[tuple[str, ...], tuple[str, ...]]],
    withdrawn: Iterable[str],
) -> OracleResult:
    """Memoized iterative parent traversal: an independent O(V+E) baseline.

    It scans the whole graph rather than using either reverse index. Including
    it prevents mistaking the intentionally simple repeated-ancestry oracle for
    the strongest one-off implementation. Input order need not be topological.
    """
    withdrawn_set = set(withdrawn)
    affected_flags = {}
    vertex_reads = 0
    edge_reads = 0
    for target in records:
        if target in affected_flags:
            continue
        direct, parents = records[target]
        stack = [[target, iter(parents), bool(withdrawn_set.intersection(direct))]]
        active = {target}
        vertex_reads += 1
        while stack:
            frame = stack[-1]
            try:
                parent = next(frame[1])
            except StopIteration:
                mid, _, affected = stack.pop()
                active.remove(mid)
                affected_flags[mid] = affected
                if stack:
                    stack[-1][2] = stack[-1][2] or affected
                continue
            edge_reads += 1
            if parent not in records:
                raise ValueError("linear parent oracle refuses an unknown parent")
            if parent in active:
                raise ValueError("linear parent oracle refuses a dependency cycle")
            if parent in affected_flags:
                frame[2] = frame[2] or affected_flags[parent]
                continue
            direct, parents = records[parent]
            stack.append([parent, iter(parents), bool(withdrawn_set.intersection(direct))])
            active.add(parent)
            vertex_reads += 1
    return OracleResult(
        frozenset(mid for mid, affected in affected_flags.items() if affected),
        vertex_reads, edge_reads,
    )
