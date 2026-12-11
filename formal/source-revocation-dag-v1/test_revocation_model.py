from __future__ import annotations

import copy
from dataclasses import FrozenInstanceError
import hashlib
import itertools
import json
import random
import unittest

from oracle import ancestry_oracle, linear_parent_oracle
from revocation_model import (
    PREFIX, AdmissionDenied, FrontierConflict, IncompleteIndex, IndexBundle,
    Manifest, ModelError, Notice, ReferenceState, StaleObservation, UnknownParent,
    ValidatedDAG, WithdrawalFrontier, digest_bytes, indexed_affected,
)


RANDOM_DAGS = 128
RANDOM_SETS_PER_DAG = 12
RANDOM_SEED = 20261210
RANDOM_PROGRESS = []


def source(label: str) -> str:
    return digest_bytes(PREFIX + ".dataset.v1", label.encode())


def notice(label: str, dataset: str, evidence: str = "notice") -> Notice:
    return Notice(label, dataset, digest_bytes(PREFIX + ".evidence.v1", evidence.encode()))


def frontier() -> WithdrawalFrontier:
    return WithdrawalFrontier(digest_bytes(PREFIX + ".scope.v1", b"reference-scope"))


def records(graph: ValidatedDAG):
    return {mid: (m.source_digests, m.parent_ids) for mid, m in graph.manifests.items()}


def diamond():
    a = Manifest.create(b"root-a", [source("a")])
    b = Manifest.create(b"root-b", [source("b")])
    joined = Manifest.create(b"joined", [source("c")], [a.manifest_id, b.manifest_id])
    child = Manifest.create(b"child", (), [joined.manifest_id])
    unrelated = Manifest.create(b"unrelated", [source("d")])
    independent = Manifest.create(b"source-independent")
    return (a, b, joined, child, unrelated, independent)


class ReferenceModelTests(unittest.TestCase):
    def setUp(self):
        self.manifests = diamond()
        self.a, self.b, self.joined, self.child, self.unrelated, self.independent = self.manifests
        self.graph = ValidatedDAG.build(self.manifests)
        self.state = ReferenceState.create(self.graph, frontier())

    def test_manifest_identity_hashes_actual_canonical_bytes(self):
        encoded = json.dumps(self.a.body(), sort_keys=True, separators=(",", ":"),
                             ensure_ascii=True, allow_nan=False).encode()
        expected = hashlib.sha256((PREFIX + ".manifest-id.v1").encode() + b"\0" + encoded).hexdigest()
        self.assertEqual(self.a.manifest_id, expected)
        self.assertEqual(Manifest.from_record(self.a.to_record()), self.a)

    def test_all_public_graph_parts_are_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            self.a.parent_ids = ()
        with self.assertRaises(FrozenInstanceError):
            self.graph._index = None
        with self.assertRaises(TypeError):
            self.graph.manifests[self.a.manifest_id] = self.b
        with self.assertRaises(TypeError):
            self.graph.children[self.a.manifest_id] = ()

    def test_duplicate_sources_and_parents_are_rejected(self):
        with self.assertRaises(ModelError):
            Manifest.create(b"duplicate-source", [source("a"), source("a")])
        with self.assertRaises(ModelError):
            Manifest.create(b"duplicate-parent", (), [self.a.manifest_id, self.a.manifest_id])

    def test_manifest_identity_and_schema_drift_are_rejected(self):
        value = self.a.to_record()
        value["manifest_id"] = digest_bytes("different", b"actual different bytes")
        with self.assertRaises(ModelError):
            Manifest.from_record(value)
        value = self.a.to_record()
        value["extra"] = True
        with self.assertRaises(ModelError):
            Manifest.from_record(value)

    def test_unknown_parent_is_not_treated_as_a_root(self):
        absent = Manifest.create(b"not-retained")
        child = Manifest.create(b"orphan", (), [absent.manifest_id])
        with self.assertRaises(UnknownParent):
            ValidatedDAG.build([child])
        with self.assertRaises(UnknownParent):
            self.state.admit(child)

    def test_missing_index_is_rejected(self):
        with self.assertRaises(IncompleteIndex):
            ValidatedDAG(self.manifests, None)
        with self.assertRaises(IncompleteIndex):
            IndexBundle.from_record(None)

    def test_empty_graph_preserves_a_future_withdrawal(self):
        graph = ValidatedDAG.build([])
        state = ReferenceState.create(graph, frontier()).withdraw(notice("empty-a", source("a")))
        self.assertEqual(state.revoked_ids, frozenset())
        with self.assertRaises(AdmissionDenied):
            state.admit(Manifest.create(b"later-a", [source("a")]))

    def test_missing_source_membership_is_rejected(self):
        value = self.graph.index.to_record()
        value["source_to_manifests"].pop(source("a"))
        with self.assertRaises(IncompleteIndex):
            ValidatedDAG(self.manifests, IndexBundle.from_record(value))

    def test_missing_parent_edge_is_rejected(self):
        value = self.graph.index.to_record()
        value["parent_to_children"][self.b.manifest_id] = []
        with self.assertRaises(IncompleteIndex):
            ValidatedDAG(self.manifests, IndexBundle.from_record(value))

    def test_missing_leaf_index_row_is_rejected(self):
        value = self.graph.index.to_record()
        value["parent_to_children"].pop(self.child.manifest_id)
        with self.assertRaises(IncompleteIndex):
            ValidatedDAG(self.manifests, IndexBundle.from_record(value))

    def test_extra_source_membership_is_rejected(self):
        value = self.graph.index.to_record()
        value["source_to_manifests"][source("not-declared")] = [self.independent.manifest_id]
        with self.assertRaises(IncompleteIndex):
            ValidatedDAG(self.manifests, IndexBundle.from_record(value))

    def test_stale_index_graph_root_is_rejected(self):
        value = self.graph.index.to_record()
        value["graph_root"] = ValidatedDAG.build([self.a]).graph_root
        with self.assertRaises(IncompleteIndex):
            ValidatedDAG(self.manifests, IndexBundle.from_record(value))

    def test_each_parent_of_join_propagates_to_all_descendants(self):
        for dataset, root in [(source("a"), self.a), (source("b"), self.b)]:
            observed = indexed_affected(self.graph, [dataset]).affected
            self.assertEqual(observed, frozenset({root.manifest_id,
                                                self.joined.manifest_id, self.child.manifest_id}))

    def test_direct_source_at_join_propagates_without_revoking_ancestors(self):
        observed = indexed_affected(self.graph, [source("c")]).affected
        self.assertEqual(observed, frozenset({self.joined.manifest_id, self.child.manifest_id}))

    def test_all_small_source_subsets_match_independent_oracle(self):
        datasets = [source(x) for x in "abcd"]
        for size in range(len(datasets) + 1):
            for withdrawn in itertools.combinations(datasets, size):
                self.assertEqual(indexed_affected(self.graph, withdrawn).affected,
                                 ancestry_oracle(records(self.graph), withdrawn).affected)

    def test_source_independent_manifest_is_unaffected(self):
        state = self.state.withdraw(notice("withdraw-a", source("a")))
        self.assertTrue(state.observe(self.independent.manifest_id).eligible_under_snapshot)

    def test_unknown_dataset_tombstone_blocks_future_admission(self):
        dataset = source("future")
        state = self.state.withdraw(notice("withdraw-future", dataset))
        self.assertEqual(state.revoked_ids, frozenset())
        with self.assertRaises(AdmissionDenied):
            state.admit(Manifest.create(b"future-candidate", [dataset]))

    def test_new_descendant_of_revoked_parent_is_denied(self):
        state = self.state.withdraw(notice("withdraw-a", source("a")))
        with self.assertRaises(AdmissionDenied):
            state.admit(Manifest.create(b"later-descendant", [source("clean")],
                                        [self.child.manifest_id]))

    def test_clean_admission_retains_without_selecting(self):
        candidate = Manifest.create(b"new-clean", [source("new")], [self.unrelated.manifest_id])
        state = self.state.admit(candidate)
        observation = state.observe(candidate.manifest_id)
        self.assertFalse(observation.visible_in_declared_chain_view)
        self.assertFalse(observation.eligible_under_snapshot)
        selected = state.with_chain_tips([candidate.manifest_id])
        self.assertTrue(selected.observe(candidate.manifest_id).eligible_under_snapshot)

    def test_idempotent_admission_does_not_renew_revoked_candidate(self):
        self.assertIs(self.state.admit(self.a), self.state)
        state = self.state.withdraw(notice("withdraw-a", source("a")))
        with self.assertRaises(AdmissionDenied):
            state.admit(self.a)

    def test_withdrawal_is_monotonic_and_keeps_input_state_immutable(self):
        first = self.state.withdraw(notice("withdraw-a", source("a")))
        second = first.withdraw(notice("withdraw-b", source("b")))
        self.assertEqual(self.state.revoked_ids, frozenset())
        self.assertLessEqual(first.revoked_ids, second.revoked_ids)
        self.assertLessEqual(first.frontier.withdrawn, second.frontier.withdrawn)

    def test_notice_retry_is_idempotent_even_after_later_events(self):
        event_a = notice("withdraw-a", source("a"))
        state = self.state.withdraw(event_a).withdraw(notice("withdraw-b", source("b")))
        self.assertIs(state.withdraw(event_a), state)
        self.assertEqual(len(state.frontier.events), 2)

    def test_notice_identity_conflict_is_rejected(self):
        state = self.state.withdraw(notice("same-operation", source("a")))
        with self.assertRaises(FrontierConflict):
            state.withdraw(notice("same-operation", source("b")))
        with self.assertRaises(FrontierConflict):
            state.withdraw(notice("same-operation", source("a"), "different-evidence"))

    def test_same_dataset_new_notice_advances_head_without_shrinking_revocations(self):
        first = self.state.withdraw(notice("first", source("a")))
        second = first.withdraw(notice("second", source("a"), "another-real-record"))
        self.assertNotEqual(first.frontier.head, second.frontier.head)
        self.assertEqual(first.revoked_ids, second.revoked_ids)

    def test_frontier_rollback_and_conflicting_fork_are_rejected(self):
        state = self.state.withdraw(notice("a", source("a")))
        fork = frontier().append(notice("b", source("b")))
        with self.assertRaises(FrontierConflict):
            state.with_frontier(frontier())
        with self.assertRaises(FrontierConflict):
            state.with_frontier(fork)

    def test_frontier_scope_drift_is_rejected(self):
        other = WithdrawalFrontier(source("other-scope"))
        with self.assertRaises(FrontierConflict):
            self.state.with_frontier(other)

    def test_frontier_roundtrip_and_strict_integer_sequence(self):
        value = frontier().append(notice("a", source("a")))
        self.assertEqual(WithdrawalFrontier.from_record(value.to_record()), value)
        record = value.to_record()
        record["events"][0]["sequence"] = True
        with self.assertRaises(ModelError):
            WithdrawalFrontier.from_record(record)

    def test_reorg_changes_view_but_never_removes_withdrawals(self):
        state = self.state.withdraw(notice("a", source("a")))
        clean_view = state.with_chain_tips([self.unrelated.manifest_id])
        returned_view = clean_view.with_chain_tips([self.child.manifest_id])
        self.assertEqual(state.frontier, clean_view.frontier)
        self.assertEqual(state.frontier, returned_view.frontier)
        self.assertEqual(state.revoked_ids, returned_view.revoked_ids)
        self.assertFalse(returned_view.observe(self.child.manifest_id).eligible_under_snapshot)

    def test_empty_chain_view_does_not_drop_retained_dependency_inventory(self):
        state = self.state.withdraw(notice("a", source("a"))).with_chain_tips([])
        self.assertFalse(state.visible_ids)
        self.assertEqual(state.graph.graph_root, self.graph.graph_root)
        self.assertIn(self.child.manifest_id, state.revoked_ids)

    def test_current_snapshot_roundtrip_recomputes_indexes_and_affected_set(self):
        state = self.state.withdraw(notice("a", source("a")))
        raw = json.loads(json.dumps(state.to_record()))
        restored = ReferenceState.from_record(raw, minimum_frontier=state.frontier,
                                              required_graph_root=self.graph.graph_root)
        self.assertEqual(restored.to_record(), state.to_record())

    def test_old_snapshot_cannot_pass_new_independent_frontier_floor(self):
        state = self.state.withdraw(notice("a", source("a")))
        with self.assertRaises(FrontierConflict):
            ReferenceState.from_record(self.state.to_record(), minimum_frontier=state.frontier,
                                       required_graph_root=self.graph.graph_root)

    def test_recovery_requires_independent_inventory_pin(self):
        with self.assertRaises(ModelError):
            ReferenceState.from_record(self.state.to_record(), minimum_frontier=frontier(),
                                       required_graph_root=ValidatedDAG.build([self.a]).graph_root)

    def test_missing_import_index_and_wrong_derived_revocations_are_rejected(self):
        record = self.state.to_record()
        record["index"] = None
        with self.assertRaises(IncompleteIndex):
            ReferenceState.from_record(record, minimum_frontier=frontier(),
                                       required_graph_root=self.graph.graph_root)
        record = self.state.to_record()
        record["revoked_ids"] = [self.a.manifest_id]
        with self.assertRaises(ModelError):
            ReferenceState.from_record(record, minimum_frontier=frontier(),
                                       required_graph_root=self.graph.graph_root)

    def test_exported_record_mutation_does_not_mutate_live_state(self):
        original = self.state.state_digest
        record = copy.deepcopy(self.state.to_record())
        record["visible_ids"].clear()
        self.assertEqual(self.state.state_digest, original)
        self.assertEqual(len(self.state.visible_ids), len(self.manifests))

    def test_observations_are_not_final_use_authority(self):
        observation = self.state.observe(self.child.manifest_id)
        self.assertTrue(observation.eligible_under_snapshot)
        self.assertFalse(observation.authorizes_final_use)
        self.assertIsNone(self.state.revalidate(observation))

    def test_new_withdrawal_invalidates_previously_eligible_observation(self):
        observation = self.state.observe(self.child.manifest_id)
        changed = self.state.withdraw(notice("a", source("a")))
        with self.assertRaises(StaleObservation):
            changed.revalidate(observation)
        # Old snapshots remain historical descriptions, never current authority.
        self.assertTrue(self.state.observe(self.child.manifest_id).eligible_under_snapshot)

    def test_view_change_invalidates_observation_even_without_withdrawal(self):
        observation = self.state.observe(self.child.manifest_id)
        changed = self.state.with_chain_tips([self.unrelated.manifest_id])
        with self.assertRaises(StaleObservation):
            changed.revalidate(observation)

    def test_unrelated_frontier_advance_stales_old_observation(self):
        observation = self.state.observe(self.child.manifest_id)
        changed = self.state.withdraw(notice("unrelated-d", source("d")))
        self.assertTrue(changed.observe(self.child.manifest_id).eligible_under_snapshot)
        with self.assertRaises(StaleObservation):
            changed.revalidate(observation)

    def test_random_dags_against_independent_ancestry_oracle(self):
        rng = random.Random(RANDOM_SEED)
        datasets = [source(f"random-dataset-{i}") for i in range(12)]
        for graph_number in range(RANDOM_DAGS):
            manifests = []
            for node in range(rng.randint(8, 96)):
                parents = rng.sample(manifests, rng.randint(0, min(4, len(manifests))))
                direct = rng.sample(datasets, rng.randint(0, 2))
                manifests.append(Manifest.create(
                    f"graph-{graph_number}-node-{node}".encode(), direct,
                    [parent.manifest_id for parent in parents],
                ))
            graph = ValidatedDAG.build(manifests)
            oracle_records = dict(reversed(list(records(graph).items())))
            progress = {
                "graph_number": graph_number, "node_count": len(manifests),
                "edge_count": sum(len(m.parent_ids) for m in manifests),
                "graph_root": graph.graph_root, "comparisons_attempted": 0,
                "comparisons_matched": 0, "monotonic_steps_attempted": 0,
                "monotonic_steps_matched": 0, "linear_comparisons_attempted": 0,
                "linear_comparisons_matched": 0,
            }
            RANDOM_PROGRESS.append(progress)
            for size in range(RANDOM_SETS_PER_DAG):
                withdrawn = rng.sample(datasets, size)
                actual = indexed_affected(graph, withdrawn)
                expected = ancestry_oracle(oracle_records, withdrawn)
                linear = linear_parent_oracle(oracle_records, withdrawn)
                progress["comparisons_attempted"] += 1
                progress["comparisons_matched"] += int(actual.affected == expected.affected)
                progress["linear_comparisons_attempted"] += 1
                progress["linear_comparisons_matched"] += int(actual.affected == linear.affected)
                self.assertEqual(actual.affected, expected.affected,
                                 (graph_number, size, graph.graph_root))
                self.assertEqual(actual.affected, linear.affected,
                                 (graph_number, size, graph.graph_root, "linear oracle"))
                self.assertLessEqual(actual.vertex_visits, len(manifests))
                self.assertEqual(actual.vertex_visits, len(actual.affected))
            previous = frozenset()
            cumulative = set()
            for dataset in rng.sample(datasets, len(datasets)):
                cumulative.add(dataset)
                current = indexed_affected(graph, cumulative).affected
                progress["monotonic_steps_attempted"] += 1
                progress["monotonic_steps_matched"] += int(previous <= current)
                self.assertLessEqual(previous, current)
                previous = current


if __name__ == "__main__":
    unittest.main(verbosity=2)
