#!/usr/bin/env python3
"""Bounded source/identity/math/SQLite controls, never contribution authority.

Existing Chain Python functions are called directly. Rust field projections are
checked against exact pinned source, not compiled here. SQLite probes test a
proposed local serialization primitive only. All records below are synthetic;
there is no signature, real grant, training run, native Node or payment.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import threading
import time


HERE = Path(__file__).resolve().parent
CHAIN = HERE.parents[1]


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def check_source(hepta, terminal):
    manifest = json.loads((HERE / "SOURCE_MAP.json").read_bytes())
    roots = dict(chain=CHAIN, hepta=hepta, hepta_terminal=terminal)
    for entry in manifest["sources"]:
        root = roots[entry["repository"]]
        raw = (root / entry["path"]).read_bytes()
        assert len(raw) == entry["bytes"], entry["path"]
        assert hashlib.sha256(raw).hexdigest() == entry["sha256"], entry["path"]
    return len(manifest["sources"])


def rust_function(path, name):
    source = path.read_text()
    start = source.index("fn " + name + "(")
    opening = source.index("{", start)
    depth = 1
    at = opening + 1
    # These selected functions contain no braces in string literals/comments.
    while depth:
        depth += (source[at] == "{") - (source[at] == "}")
        at += 1
    return source[start:at]


def moments(rows):
    """Exact integer miniature, independent of Rust/GPU/feature authority."""
    p, a = len(rows[0][0]) + 1, len(rows[0][1])
    gram, rhs = [[0] * p for _ in range(p)], [[0] * p for _ in range(a)]
    for features, label in rows:
        z = list(features) + [1]
        for i in range(p):
            for j in range(p):
                gram[i][j] += z[i] * z[j]
        for i in range(a):
            for j in range(p):
                rhs[i][j] += label[i] * z[j]
    return gram, rhs


def add(left, right):
    return [[a + b for a, b in zip(x, y, strict=True)]
            for x, y in zip(left, right, strict=True)]


class JournalProbe:
    """No authorization API. Models one local candidate journal's uniqueness.

    NEW means a committed diagnostic row only; it is never a dispatch ticket.
    Canonical event ID and content are assumed inputs, not authenticated here.
    """
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=2)

    @classmethod
    def create(cls, path, limit=2):
        obj = cls(path)
        obj.db.executescript("""
            PRAGMA journal_mode=DELETE;
            PRAGMA synchronous=FULL;
            CREATE TABLE audit_budget_v1(singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                spent INTEGER NOT NULL CHECK(spent>=0), limit_value INTEGER NOT NULL,
                root TEXT NOT NULL);
            CREATE TABLE audit_rows_v1(event_id TEXT PRIMARY KEY, content TEXT NOT NULL,
                sequence INTEGER NOT NULL UNIQUE);
        """)
        obj.db.execute("INSERT INTO audit_budget_v1 VALUES(1,0,?,?)", (limit, "0" * 64))
        obj.db.commit()
        return obj

    def reserve(self, event_id, content):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            prior = self.db.execute("SELECT content FROM audit_rows_v1 WHERE event_id=?",
                                    (event_id,)).fetchone()
            if prior is not None:
                if prior[0] != content:
                    raise ValueError("SAME_EVENT_CHANGED_CONTENT")
                self.db.commit()
                return "EXISTING"
            spent, limit, root = self.db.execute(
                "SELECT spent,limit_value,root FROM audit_budget_v1 WHERE singleton=1").fetchone()
            if spent == limit:
                raise ValueError("BUDGET_EXHAUSTED")
            sequence = spent + 1
            next_root = digest([root, sequence, event_id, content])
            self.db.execute("INSERT INTO audit_rows_v1 VALUES(?,?,?)",
                            (event_id, content, sequence))
            changed = self.db.execute(
                "UPDATE audit_budget_v1 SET spent=?,root=? WHERE singleton=1 AND spent=? AND root=?",
                (sequence, next_root, spent, root)).rowcount
            assert changed == 1
            self.db.commit()
            return "NEW_DIAGNOSTIC_ROW"
        except BaseException:
            self.db.rollback()
            raise

    def snapshot(self):
        return self.db.execute("SELECT spent,limit_value,root FROM audit_budget_v1").fetchone()

    def close(self):
        self.db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", required=True, type=Path)
    parser.add_argument("--terminal-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    started = time.monotonic_ns()
    results = []

    def result(name, scope, **facts):
        results.append(dict(name=name, result="PASS", scope=scope, **facts))

    count = check_source(args.hepta_root, args.terminal_root)
    result("exact-source-identities", "read-only source integrity", files=count)
    sys.path.insert(0, str(CHAIN / "scripts"))
    import cell_learning_business_economics as economics

    h = lambda n: bytes([n] * 32).hex()
    terms = dict(zip(economics.TERM_DIGESTS, [h(i) for i in range(1, 11)], strict=True))
    terms.update(budget=2000, delivery_deadline=12, dispute_deadline=20)
    context = dict(network=h(20), parameters=h(21), genesis=h(23))
    contract, task1 = economics._contract_identities(terms, context, h(22), 1)
    assert contract == "665bae88cf42e5a697ad91c84678cb439771d9b9eb9bf5524e8d85e46d805277"
    assert task1 == "4892e76755db0d7e0b4769dc52c8d8f70d641aa2450fb072676cb843f158acec"
    contract2, task2 = economics._contract_identities(terms, context, h(22), 2)
    assert contract == contract2 and task1 != task2
    result("funded-task-nonce-is-not-event-identity", "actual existing Python identity function",
           contract=contract, task_nonce_1=task1, task_nonce_2=task2,
           signed_reservation_created=False)

    protocol = CHAIN / "trillionnium/crates/trnm-protocol/src/qualified_work_task.rs"
    meter_source = rust_function(protocol, "derived_output_meter")
    fields = re.findall(r"&self\.([a-z_]+)", meter_source)
    assert fields == ["network", "parameters", "demand_id", "model", "layer", "input", "recipe", "matrix_task"]
    values = {key: bytes([i + 1] * 32) for i, key in enumerate(fields)}
    meter = lambda v: economics._native_hash(b"qualified-task-output-meter-v1", *(v[f] for f in fields))
    first = meter(values)
    changed = values | {"demand_id": bytes([99] * 32)}
    assert meter(changed) != first
    result("pq-output-meter-is-demand-scoped", "pinned Rust field projection plus actual Python wire hash",
           fields=fields, old_meter=first, changed_demand_meter=meter(changed),
           rust_compiled=False, material_input_unchanged=True)

    family = dict(feature_coordinate_contract="synthetic-fixed-coordinate-v1",
                  input_projection_recipe="synthetic-projection-v1", width=2,
                  ordered_actions=["action-a", "action-b"],
                  target_recipe="explicit-onehot-v1", objective="unit-weight-SUM-ridge",
                  numeric_contract="synthetic-exact-integer-control",
                  routing_semantics="synthetic-route-meaning-v1")
    cohort = dict(family=digest(family), encoder_artifact="synthetic-encoder",
                  parent_artifact="synthetic-parent-1", target_head="synthetic-common-head",
                  head_revision=1, feature_revision=1, lambda_value="1/2")
    row_a = dict(source_principal="synthetic-user-a", original_run="run-a", grant="grant-a",
                 origin_authority="synthetic-source-owner", original_event="event-1",
                 original_attempt="attempt-1",
                 record_index=0, content="content-1")
    row_b = row_a | dict(source_principal="synthetic-user-b", original_run="run-b",
                         grant="grant-b", original_event="event-2",
                         original_attempt="attempt-2", content="content-2")
    assert row_a != row_b and digest(row_a) != digest(row_b)
    assert cohort["family"] == digest(family)
    different_labels = copy.deepcopy(family)
    different_labels["ordered_actions"].reverse()
    assert digest(different_labels) != digest(family)
    assert digest(cohort | {"parent_artifact": "synthetic-parent-2"}) != digest(cohort)
    result("family-cohort-and-per-row-provenance-separate", "proposed schema algebra only",
           two_distinct_provenances_same_cohort=True, swapped_labels_change_family=True,
           different_parent_changes_cohort=True, actual_row_authorization=False)

    rows = [([1, 2], [1, 0]), ([-2, 1], [0, 1])]
    pooled = moments(rows)
    left, right = moments(rows[:1]), moments(rows[1:])
    assert pooled == (add(left[0], right[0]), add(left[1], right[1]))
    duplicated = moments([rows[0], rows[0]])
    assert duplicated == (add(left[0], left[0]), add(left[1], left[1]))
    swapped = moments([(x, list(reversed(y))) for x, y in rows])
    assert swapped[0] == pooled[0] and swapped[1] != pooled[1]
    result("fixed-coordinate-sufficient-statistics", "exact small integer arithmetic",
           partition_sum_equals_pool=True, repeated_event_doubles_moments=True,
           label_permutation_preserves_gram_but_changes_rhs=True)

    core = args.hepta_root / "codex-rs/hepta-neuron/src/cell_head_ridge_statistics_core.rs"
    merge = rust_function(core, "merge")
    assert ".binary_search_by_key(&row.row_id.into_array()" in merge
    assert "row.input_digest" not in merge
    wrapper = args.hepta_root / "codex-rs/hepta-neuron/src/cell_head_action_only_statistics.rs"
    text = rust_function(wrapper, "merge")
    for field in ("binding", "supervision", "head_scope"):
        assert f"self.{field} != other.{field}" in text
    result("existing-v1-boundaries-preserved", "pinned source inspection only",
           full_context_eq_retained=True, duplicate_key="row_id", source_authority_proven=False)

    terminal = args.terminal_root / "codex-rs/ext/hepta-governance/src/terminal_observation.rs"
    terminal_text = terminal.read_text()
    assert "let Some(written) = self.terminal_inserted_receipt(input).await?" in terminal_text
    assert "receipt.receipt != written" in terminal_text
    assert "ToolTerminalObservationAuthorityV1::DenyAll" in terminal_text
    result("terminal-attempt-insert-witness-boundary", "pinned candidate source inspection only",
           actual_insert_witness_required=True, exact_written_receipt_required=True,
           candidate_native_test_executed_here=False, grants_training_permission=False)

    event = lambda r: digest(["synthetic-origin-event-key-v1", r["origin_authority"],
                             r["original_event"], r["record_index"]])
    alias = row_a | {"caller_row_id": "new-id", "submission_run": "new-wrapper-run"}
    retry = row_a | {"original_attempt": "attempt-3"}
    assert event(row_a) == event(alias) == event(retry) and event(row_a) != event(row_b)
    assert digest(row_a) != digest(retry)
    result("origin-key-resists-wrapper-renaming", "proposed key algebra with assumed origin facts",
           caller_alias_or_retry_changes_no_origin_key=True,
           actual_attempt_provenance_changes_on_retry=True,
           issuer_alias_authentication_implemented=False)

    with tempfile.TemporaryDirectory(prefix="trnm-admission-control-") as directory:
        directory = Path(directory)
        path = directory / "shared.sqlite"
        journal = JournalProbe.create(path)
        journal.close()
        barrier = threading.Barrier(2)
        outcomes, errors = [], []

        def concurrent_insert():
            db = JournalProbe(path)
            try:
                barrier.wait(timeout=2)
                outcomes.append(db.reserve(event(row_a), row_a["content"]))
            except BaseException as error:
                errors.append(repr(error))
            finally:
                db.close()

        threads = [threading.Thread(target=concurrent_insert) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=3)
            assert not thread.is_alive()
        assert not errors, errors
        assert sorted(outcomes) == ["EXISTING", "NEW_DIAGNOSTIC_ROW"], outcomes
        result("concurrent-one-local-event", "real SQLite diagnostic primitive; no admission authority",
               outcomes=sorted(outcomes))

        journal = JournalProbe(path)
        before = journal.snapshot()
        assert before[0] == 1
        assert journal.reserve(event(alias), row_a["content"]) == "EXISTING"
        try:
            journal.reserve(event(alias), "different-content")
        except ValueError as error:
            assert str(error) == "SAME_EVENT_CHANGED_CONTENT"
        else:
            raise AssertionError("changed original content was accepted")
        assert journal.snapshot() == before
        # The caller intentionally discards this successful acknowledgement.
        journal.reserve(event(row_b), row_b["content"])
        journal.close()
        journal = JournalProbe(path)
        assert journal.reserve(event(row_b), row_b["content"]) == "EXISTING"
        assert journal.snapshot()[0] == 2
        try:
            journal.reserve("new-wrapper-user-run", "content-3")
        except ValueError as error:
            assert str(error) == "BUDGET_EXHAUSTED"
        else:
            raise AssertionError("reopen or rename reset budget")
        result("same-owner-reopen-unknown-ack-and-exhaustion", "real SQLite diagnostic primitive",
               retained_spend=journal.snapshot()[0], replay_grants_new_row=False,
               physical_dispatch_implemented=False)
        journal.close()

        original = JournalProbe.create(directory / "before-copy.sqlite", limit=1)
        for name in ("offline-a.sqlite", "offline-b.sqlite"):
            target = sqlite3.connect(directory / name)
            original.db.backup(target)
            target.close()
        original.close()
        copied = [JournalProbe(directory / name) for name in ("offline-a.sqlite", "offline-b.sqlite")]
        copied_results = [db.reserve(event(row_a), row_a["content"]) for db in copied]
        assert copied_results == ["NEW_DIAGNOSTIC_ROW", "NEW_DIAGNOSTIC_ROW"]
        assert sum(db.snapshot()[0] for db in copied) == 2
        for db in copied:
            db.close()
        result("whole-copy-budget-negative-control", "real SQLite copy counterexample",
               declared_limit_per_original_owner=1, total_local_new_rows=2,
               global_budget_closed=False)

    unchanged = economics.review_native_economics(None, expected_sha256=None, expected=None)
    assert unchanged["authority"] == "DENY_ALL"
    assert unchanged["current_permission"] == "NOT_EXPORTED"
    result("missing-native-economics-stays-denied", "actual existing read-only reader",
           authority=unchanged["authority"], current_permission=unchanged["current_permission"])
    output = dict(schema="trnm-cross-user-admission-controls-v1", result="PASS",
                  controls=results, control_count=len(results), elapsed_ns=time.monotonic_ns() - started,
                  source_map_sha256=hashlib.sha256((HERE / "SOURCE_MAP.json").read_bytes()).hexdigest(),
                  synthetic_inputs=True, actual_source_authentication=False,
                  actual_row_authorization=False, native_node_executed=False,
                  rust_compiled=False, global_budget_implemented=False,
                  authorized_reward=0, authority="DENY_ALL", production_activation=False)
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: output[key] for key in ("result", "control_count", "elapsed_ns", "authority")}))


if __name__ == "__main__":
    main()
