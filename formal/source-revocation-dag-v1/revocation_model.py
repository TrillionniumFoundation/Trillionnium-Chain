"""Immutable, in-memory reference model for declared-source revocation.

This is research code with its own schemas. It is not a Hepta/Chain production
adapter, an authenticated authority, a persistence implementation, or a loader.
Hashes bind the actual canonical bytes below; they do not authenticate notices
or prove that a publisher declared every real training source.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
import hashlib
from itertools import islice
import json
import re
from types import MappingProxyType
from typing import Iterable, Mapping


PREFIX = "trnm.research.revocation"
MAX_MANIFESTS = 20_000
MAX_PARENTS = 64
MAX_SOURCES = 64
MAX_EVENTS = 20_000
DIGEST_RE = re.compile(r"[0-9a-f]{64}\Z")
OPERATION_RE = re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z")


class ModelError(ValueError):
    """Rejected reference-model input; no successor state is returned."""


class UnknownParent(ModelError):
    pass


class IncompleteIndex(ModelError):
    pass


class FrontierConflict(ModelError):
    pass


class AdmissionDenied(ModelError):
    pass


class StaleObservation(ModelError):
    pass


def canonical_bytes(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        allow_nan=False,
    ).encode("utf-8")


def digest_bytes(domain: str, data: bytes) -> str:
    """Hash actual supplied bytes with an unambiguous research-domain prefix."""
    if type(domain) is not str or not domain or "\0" in domain:
        raise ModelError("invalid hash domain")
    if type(data) is not bytes:
        raise ModelError("hash input must be bytes")
    return hashlib.sha256(domain.encode("ascii") + b"\0" + data).hexdigest()


def digest_record(domain: str, record: object) -> str:
    return digest_bytes(domain, canonical_bytes(record))


def _digest(value: object) -> str:
    if type(value) is not str or DIGEST_RE.fullmatch(value) is None:
        raise ModelError("expected a canonical SHA-256 hex digest")
    return value


def _keys(value: object, expected: set[str]) -> dict:
    if type(value) is not dict or set(value) != expected:
        raise ModelError("missing, extra, or invalid object fields")
    return value


def _id_list(value: object, maximum: int) -> tuple[str, ...]:
    if type(value) is not list:
        raise ModelError("expected a JSON array")
    result = tuple(_digest(item) for item in value)
    _canonical_ids(result, maximum)
    return result


def _canonical_ids(values: tuple[str, ...], maximum: int) -> None:
    if type(values) is not tuple or len(values) > maximum:
        raise ModelError("invalid identifier tuple or capacity exceeded")
    for value in values:
        _digest(value)
    if tuple(sorted(values)) != values or len(set(values)) != len(values):
        raise ModelError("identifier set must be sorted and duplicate-free")


def _bounded_input(values: Iterable, maximum: int) -> tuple:
    result = tuple(islice(values, maximum + 1))
    if len(result) > maximum:
        raise ModelError("input item capacity exceeded")
    return result


@dataclass(frozen=True, slots=True)
class Manifest:
    payload_digest: str
    source_digests: tuple[str, ...]
    parent_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        _digest(self.payload_digest)
        _canonical_ids(self.source_digests, MAX_SOURCES)
        _canonical_ids(self.parent_ids, MAX_PARENTS)

    @classmethod
    def create(
        cls, payload: bytes, source_digests: Iterable[str] = (),
        parent_ids: Iterable[str] = (),
    ) -> Manifest:
        # Sorting is canonicalization; duplicate declarations remain rejected.
        return cls(
            digest_bytes(PREFIX + ".payload.v1", payload),
            tuple(sorted(_bounded_input(source_digests, MAX_SOURCES))),
            tuple(sorted(_bounded_input(parent_ids, MAX_PARENTS))),
        )

    def body(self) -> dict:
        return {
            "schema": PREFIX + ".manifest.v1",
            "payload_digest": self.payload_digest,
            "source_digests": list(self.source_digests),
            "parent_ids": list(self.parent_ids),
        }

    @property
    def manifest_id(self) -> str:
        return digest_record(PREFIX + ".manifest-id.v1", self.body())

    def to_record(self) -> dict:
        return {**self.body(), "manifest_id": self.manifest_id}

    @classmethod
    def from_record(cls, record: object) -> Manifest:
        record = _keys(record, {
            "schema", "payload_digest", "source_digests", "parent_ids",
            "manifest_id",
        })
        if record["schema"] != PREFIX + ".manifest.v1":
            raise ModelError("unsupported research manifest schema")
        result = cls(
            _digest(record["payload_digest"]),
            _id_list(record["source_digests"], MAX_SOURCES),
            _id_list(record["parent_ids"], MAX_PARENTS),
        )
        if _digest(record["manifest_id"]) != result.manifest_id:
            raise ModelError("manifest identity differs from actual canonical bytes")
        return result


@dataclass(frozen=True, slots=True)
class IndexBundle:
    graph_root: str
    source_to_manifests: tuple[tuple[str, tuple[str, ...]], ...]
    parent_to_children: tuple[tuple[str, tuple[str, ...]], ...]

    def __post_init__(self) -> None:
        _digest(self.graph_root)
        for mapping in (self.source_to_manifests, self.parent_to_children):
            if type(mapping) is not tuple:
                raise IncompleteIndex("index must be an immutable tuple")
            keys = []
            for row in mapping:
                if type(row) is not tuple or len(row) != 2:
                    raise IncompleteIndex("invalid index row")
                key, members = row
                keys.append(_digest(key))
                _canonical_ids(members, MAX_MANIFESTS)
            if keys != sorted(keys) or len(set(keys)) != len(keys):
                raise IncompleteIndex("index keys must be sorted and unique")

    def to_record(self) -> dict:
        return {
            "schema": PREFIX + ".index.v1", "graph_root": self.graph_root,
            "source_to_manifests": {
                key: list(value) for key, value in self.source_to_manifests
            },
            "parent_to_children": {
                key: list(value) for key, value in self.parent_to_children
            },
        }

    @classmethod
    def from_record(cls, record: object) -> IndexBundle:
        if record is None:
            raise IncompleteIndex("a supplied snapshot requires its complete index")
        record = _keys(record, {
            "schema", "graph_root", "source_to_manifests", "parent_to_children",
        })
        if record["schema"] != PREFIX + ".index.v1":
            raise IncompleteIndex("unsupported research index schema")
        mappings = []
        for name in ("source_to_manifests", "parent_to_children"):
            value = record[name]
            if type(value) is not dict or len(value) > MAX_MANIFESTS * MAX_SOURCES:
                raise IncompleteIndex("invalid or oversized index object")
            mappings.append(tuple(
                (_digest(key), _id_list(members, MAX_MANIFESTS))
                for key, members in sorted(value.items())
            ))
        return cls(_digest(record["graph_root"]), mappings[0], mappings[1])


@dataclass(frozen=True, slots=True, init=False)
class ValidatedDAG:
    """Complete retained manifest set with eagerly verified exact indexes.

    Returned maps are read-only and their values are immutable. Completeness is
    relative to this pinned manifest set, not an assertion about an entire P2P
    network or undeclared training data. Python object-internals tampering is
    outside the model, just as a malicious process owner is outside an in-memory
    reference implementation's authority boundary.
    """

    _manifests: Mapping[str, Manifest]
    _sources: Mapping[str, tuple[str, ...]]
    _children: Mapping[str, tuple[str, ...]]
    _index: IndexBundle

    def __init__(self, manifests: Iterable[Manifest], index: IndexBundle | None):
        records, expected = self._derive(manifests)
        if index is None or index != expected:
            raise IncompleteIndex("missing, stale, extra, or incomplete index")
        object.__setattr__(self, "_manifests", MappingProxyType(records))
        object.__setattr__(self, "_sources", MappingProxyType(dict(index.source_to_manifests)))
        object.__setattr__(self, "_children", MappingProxyType(dict(index.parent_to_children)))
        object.__setattr__(self, "_index", index)

    @staticmethod
    def _derive(manifests: Iterable[Manifest]) -> tuple[dict[str, Manifest], IndexBundle]:
        records: dict[str, Manifest] = {}
        for manifest in manifests:
            if type(manifest) is not Manifest:
                raise ModelError("expected a validated immutable manifest")
            mid = manifest.manifest_id
            if mid in records:
                raise ModelError("duplicate manifest in complete graph inventory")
            if len(records) >= MAX_MANIFESTS:
                raise ModelError("manifest capacity exceeded")
            records[mid] = manifest
        sources: dict[str, set[str]] = defaultdict(set)
        children = {mid: set() for mid in records}
        indegree = {mid: len(m.parent_ids) for mid, m in records.items()}
        for mid, manifest in records.items():
            for source in manifest.source_digests:
                sources[source].add(mid)
            for parent in manifest.parent_ids:
                if parent not in records:
                    raise UnknownParent("complete graph omits a declared parent")
                children[parent].add(mid)
        queue = deque(mid for mid, degree in indegree.items() if degree == 0)
        visited = 0
        while queue:
            mid = queue.popleft()
            visited += 1
            for child in children[mid]:
                indegree[child] -= 1
                if indegree[child] == 0:
                    queue.append(child)
        if visited != len(records):
            raise ModelError("manifest dependency graph must be acyclic")
        root = digest_record(PREFIX + ".graph-root.v1", {
            "manifest_ids": sorted(records), "manifest_count": len(records),
        })
        index = IndexBundle(
            root,
            tuple((key, tuple(sorted(members))) for key, members in sorted(sources.items())),
            tuple((key, tuple(sorted(members))) for key, members in sorted(children.items())),
        )
        return records, index

    @classmethod
    def build(cls, manifests: Iterable[Manifest]) -> ValidatedDAG:
        manifests = _bounded_input(manifests, MAX_MANIFESTS)
        _, index = cls._derive(manifests)
        return cls(manifests, index)

    @property
    def manifests(self) -> Mapping[str, Manifest]:
        return self._manifests

    @property
    def sources(self) -> Mapping[str, tuple[str, ...]]:
        return self._sources

    @property
    def children(self) -> Mapping[str, tuple[str, ...]]:
        return self._children

    @property
    def index(self) -> IndexBundle:
        return self._index

    @property
    def graph_root(self) -> str:
        return self._index.graph_root


@dataclass(frozen=True, slots=True)
class PropagationResult:
    affected: frozenset[str]
    source_lookups: int
    seed_count: int
    vertex_visits: int
    child_edge_scans: int


def indexed_affected(graph: ValidatedDAG, withdrawn: Iterable[str]) -> PropagationResult:
    if type(graph) is not ValidatedDAG:
        raise IncompleteIndex("propagation requires an eagerly validated graph/index")
    datasets = frozenset(_digest(item) for item in _bounded_input(withdrawn, MAX_EVENTS))
    seeds = set()
    for dataset in datasets:
        seeds.update(graph.sources.get(dataset, ()))
    visited = set(seeds)
    queue = deque(seeds)
    edges = 0
    while queue:
        parent = queue.popleft()
        for child in graph.children[parent]:
            edges += 1
            if child not in visited:
                visited.add(child)
                queue.append(child)
    return PropagationResult(
        frozenset(visited), len(datasets), len(seeds), len(visited), edges,
    )


@dataclass(frozen=True, slots=True)
class Notice:
    operation_id: str
    dataset_digest: str
    evidence_digest: str

    def __post_init__(self) -> None:
        if type(self.operation_id) is not str or OPERATION_RE.fullmatch(self.operation_id) is None:
            raise ModelError("invalid reference operation id")
        _digest(self.dataset_digest)
        _digest(self.evidence_digest)

    def to_record(self) -> dict:
        return {
            "operation_id": self.operation_id, "dataset_digest": self.dataset_digest,
            "evidence_digest": self.evidence_digest,
        }

    @classmethod
    def from_record(cls, record: object) -> Notice:
        record = _keys(record, {"operation_id", "dataset_digest", "evidence_digest"})
        return cls(record["operation_id"], record["dataset_digest"], record["evidence_digest"])


@dataclass(frozen=True, slots=True)
class WithdrawalEvent:
    sequence: int
    predecessor_head: str
    notice: Notice

    def __post_init__(self) -> None:
        if type(self.sequence) is not int or self.sequence < 1:
            raise ModelError("invalid event sequence")
        _digest(self.predecessor_head)
        if type(self.notice) is not Notice:
            raise ModelError("expected a validated notice")

    def body(self) -> dict:
        return {
            "sequence": self.sequence, "predecessor_head": self.predecessor_head,
            "notice": self.notice.to_record(),
        }

    def head(self, scope_digest: str) -> str:
        return digest_record(PREFIX + ".withdrawal-event.v1", {
            "scope_digest": _digest(scope_digest), **self.body(),
        })


@dataclass(frozen=True, slots=True)
class WithdrawalFrontier:
    scope_digest: str
    events: tuple[WithdrawalEvent, ...] = ()

    def __post_init__(self) -> None:
        _digest(self.scope_digest)
        if type(self.events) is not tuple or len(self.events) > MAX_EVENTS:
            raise ModelError("invalid frontier or event capacity exceeded")
        previous = self.genesis
        operation_ids = set()
        for sequence, event in enumerate(self.events, 1):
            if type(event) is not WithdrawalEvent:
                raise ModelError("expected a withdrawal event")
            if event.sequence != sequence or event.predecessor_head != previous:
                raise FrontierConflict("event is not an exact prefix successor")
            if event.notice.operation_id in operation_ids:
                raise FrontierConflict("duplicate operation in frontier")
            operation_ids.add(event.notice.operation_id)
            previous = event.head(self.scope_digest)

    @property
    def genesis(self) -> str:
        return digest_record(PREFIX + ".withdrawal-genesis.v1", {
            "scope_digest": self.scope_digest,
        })

    @property
    def head(self) -> str:
        return self.events[-1].head(self.scope_digest) if self.events else self.genesis

    @property
    def withdrawn(self) -> frozenset[str]:
        return frozenset(event.notice.dataset_digest for event in self.events)

    def append(self, notice: Notice) -> WithdrawalFrontier:
        if type(notice) is not Notice:
            raise ModelError("expected a validated notice")
        for event in self.events:
            if event.notice.operation_id == notice.operation_id:
                if event.notice != notice:
                    raise FrontierConflict("operation identity has different semantics")
                return self
        return WithdrawalFrontier(self.scope_digest, self.events + (
            WithdrawalEvent(len(self.events) + 1, self.head, notice),
        ))

    def require_extension_of(self, floor: WithdrawalFrontier) -> None:
        if type(floor) is not WithdrawalFrontier:
            raise FrontierConflict("an explicit independently retained floor is required")
        if (self.scope_digest != floor.scope_digest
                or len(self.events) < len(floor.events)
                or self.events[:len(floor.events)] != floor.events):
            raise FrontierConflict("frontier rollback, scope drift, or conflicting fork")

    def to_record(self) -> dict:
        return {
            "schema": PREFIX + ".frontier.v1", "scope_digest": self.scope_digest,
            "events": [{**event.body(), "head": event.head(self.scope_digest)}
                       for event in self.events],
            "head": self.head,
        }

    @classmethod
    def from_record(cls, record: object) -> WithdrawalFrontier:
        record = _keys(record, {"schema", "scope_digest", "events", "head"})
        if record["schema"] != PREFIX + ".frontier.v1":
            raise ModelError("unsupported research frontier schema")
        if type(record["events"]) is not list or len(record["events"]) > MAX_EVENTS:
            raise ModelError("invalid frontier events")
        scope = _digest(record["scope_digest"])
        events = []
        for value in record["events"]:
            value = _keys(value, {"sequence", "predecessor_head", "notice", "head"})
            event = WithdrawalEvent(
                value["sequence"], value["predecessor_head"],
                Notice.from_record(value["notice"]),
            )
            if _digest(value["head"]) != event.head(scope):
                raise FrontierConflict("event hash differs from actual canonical bytes")
            events.append(event)
        result = cls(scope, tuple(events))
        if _digest(record["head"]) != result.head:
            raise FrontierConflict("frontier head mismatch")
        return result


@dataclass(frozen=True, slots=True)
class EligibilityObservation:
    manifest_id: str
    state_digest: str
    graph_root: str
    withdrawal_head: str
    visible_in_declared_chain_view: bool
    affected_by_declared_withdrawals: bool
    eligible_under_snapshot: bool
    authorizes_final_use: bool = field(default=False, init=False)


@dataclass(frozen=True, slots=True)
class ReferenceState:
    graph: ValidatedDAG
    frontier: WithdrawalFrontier
    visible_ids: frozenset[str]
    revoked_ids: frozenset[str] = field(init=False)

    def __post_init__(self) -> None:
        if type(self.graph) is not ValidatedDAG or type(self.frontier) is not WithdrawalFrontier:
            raise ModelError("state requires validated immutable inputs")
        if type(self.visible_ids) is not frozenset or not self.visible_ids <= self.graph.manifests.keys():
            raise ModelError("chain view contains an unknown manifest")
        for mid in self.visible_ids:
            if not set(self.graph.manifests[mid].parent_ids) <= self.visible_ids:
                raise ModelError("declared chain view must include every ancestor")
        object.__setattr__(self, "revoked_ids", indexed_affected(
            self.graph, self.frontier.withdrawn,
        ).affected)

    @classmethod
    def create(cls, graph: ValidatedDAG, frontier: WithdrawalFrontier) -> ReferenceState:
        return cls(graph, frontier, frozenset(graph.manifests))

    @property
    def state_digest(self) -> str:
        return digest_record(PREFIX + ".state-id.v1", {
            "graph_root": self.graph.graph_root, "frontier_head": self.frontier.head,
            "visible_ids": sorted(self.visible_ids), "revoked_ids": sorted(self.revoked_ids),
        })

    def with_frontier(self, successor: WithdrawalFrontier) -> ReferenceState:
        successor.require_extension_of(self.frontier)
        if successor == self.frontier:
            return self
        return ReferenceState(self.graph, successor, self.visible_ids)

    def withdraw(self, notice: Notice) -> ReferenceState:
        return self.with_frontier(self.frontier.append(notice))

    def admit(self, manifest: Manifest) -> ReferenceState:
        """Retain an eligible immutable candidate; does not select or execute it."""
        if type(manifest) is not Manifest:
            raise ModelError("expected a validated manifest")
        mid = manifest.manifest_id
        if mid in self.graph.manifests:
            # Idempotent retention is only an observation, not fresh admission.
            if mid in self.revoked_ids:
                raise AdmissionDenied("retained manifest is no longer eligible")
            return self
        if any(parent not in self.graph.manifests for parent in manifest.parent_ids):
            raise UnknownParent("admission omits a declared parent")
        if (set(manifest.source_digests) & self.frontier.withdrawn
                or set(manifest.parent_ids) & self.revoked_ids):
            raise AdmissionDenied("direct or inherited source is withdrawn")
        graph = ValidatedDAG.build((*self.graph.manifests.values(), manifest))
        return ReferenceState(graph, self.frontier, self.visible_ids)

    def with_chain_tips(self, tips: Iterable[str]) -> ReferenceState:
        """Change only a declared view; this is not PoN/PoW chain validation."""
        visible: set[str] = set()
        queue = list(_bounded_input(tips, MAX_MANIFESTS))
        for mid in queue:
            _digest(mid)
            if mid not in self.graph.manifests:
                raise UnknownParent("chain tip is not a retained manifest")
        while queue:
            mid = queue.pop()
            if mid not in visible:
                visible.add(mid)
                queue.extend(self.graph.manifests[mid].parent_ids)
        return ReferenceState(self.graph, self.frontier, frozenset(visible))

    def observe(self, manifest_id: str) -> EligibilityObservation:
        _digest(manifest_id)
        if manifest_id not in self.graph.manifests:
            raise UnknownParent("cannot observe an unknown manifest")
        visible = manifest_id in self.visible_ids
        affected = manifest_id in self.revoked_ids
        return EligibilityObservation(
            manifest_id, self.state_digest, self.graph.graph_root, self.frontier.head,
            visible, affected, visible and not affected,
        )

    def revalidate(self, observation: EligibilityObservation) -> None:
        """A snapshot comparison only. The return value is deliberately not a token."""
        if (type(observation) is not EligibilityObservation
                or self.observe(observation.manifest_id) != observation
                or not observation.eligible_under_snapshot):
            raise StaleObservation("observation is stale or currently ineligible")

    def to_record(self) -> dict:
        return {
            "schema": PREFIX + ".state.v1",
            "manifests": [self.graph.manifests[mid].to_record()
                          for mid in sorted(self.graph.manifests)],
            "index": self.graph.index.to_record(),
            "frontier": self.frontier.to_record(),
            "visible_ids": sorted(self.visible_ids),
            "revoked_ids": sorted(self.revoked_ids),
            "state_digest": self.state_digest,
        }

    @classmethod
    def from_record(
        cls, record: object, *, minimum_frontier: WithdrawalFrontier,
        required_graph_root: str,
    ) -> ReferenceState:
        record = _keys(record, {
            "schema", "manifests", "index", "frontier", "visible_ids",
            "revoked_ids", "state_digest",
        })
        if record["schema"] != PREFIX + ".state.v1":
            raise ModelError("unsupported research state schema")
        raw_manifests = record["manifests"]
        if type(raw_manifests) is not list or len(raw_manifests) > MAX_MANIFESTS:
            raise ModelError("invalid manifest inventory")
        manifests = tuple(Manifest.from_record(item) for item in raw_manifests)
        if [m.manifest_id for m in manifests] != sorted(m.manifest_id for m in manifests):
            raise ModelError("manifest inventory must be canonically ordered")
        graph = ValidatedDAG(manifests, IndexBundle.from_record(record["index"]))
        if graph.graph_root != _digest(required_graph_root):
            raise ModelError("graph differs from independently supplied inventory pin")
        frontier = WithdrawalFrontier.from_record(record["frontier"])
        frontier.require_extension_of(minimum_frontier)
        result = cls(graph, frontier, frozenset(_id_list(record["visible_ids"], MAX_MANIFESTS)))
        if frozenset(_id_list(record["revoked_ids"], MAX_MANIFESTS)) != result.revoked_ids:
            raise ModelError("serialized affected set differs from recomputed closure")
        if _digest(record["state_digest"]) != result.state_digest:
            raise ModelError("state hash differs from actual canonical state")
        return result
