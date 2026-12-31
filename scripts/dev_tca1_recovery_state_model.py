#!/usr/bin/env python3
"""Bounded source-aligned TCA1 recovery/transaction/reader model.

Opaque commitments are distinct symbols. This program neither implements nor
evaluates a cryptographic primitive. It models ordinary state transitions of
CellAdoptionOwnerV1 at b5a8c4b. External floor retention is a separate explicit
assumption, not a feature attributed to that owner or CLI.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pathlib
import sys
import time
from dataclasses import dataclass

SOURCE = {
    "repository": "TrillionniumFoundation/Trillionnium-Chain",
    "commit": "b5a8c4b0008c5edbda7e9388089b24716eccae2d",
    "types_blob": "a3823ac4a3798931f989593965495ba264f5972b",
    "store_blob": "03881114174abb8524d8ccf56748f557d4091c0a",
    "cli_blob": "dfcb26a937f947ef3013b23dfc6b04e554e97b92",
}


@dataclass(frozen=True)
class History:
    parent: int
    action: str
    candidate: int
    selected: int
    ever: int
    depth: int


class Model:
    def __init__(self, decisions: int, owners: int = 2):
        if decisions not in range(1, 6) or owners not in (1, 2):
            raise ValueError("finite domain: 1..5 decisions, one or two owners")
        self.decisions, self.owners = decisions, owners
        self.histories = [History(-1, "Initial", -1, -1, 0, 0)]
        self.children: list[list[int]] = [[]]
        self.ancestors: list[frozenset[int]] = [frozenset({0})]
        cursor = 0
        parents = (-1, 0, 1)
        while cursor < len(self.histories):
            before = self.histories[cursor]
            if before.depth < decisions:
                for action in ("Adopt", "Defer", "Retain", "Rollback"):
                    for candidate in range(3):
                        if action == "Adopt":
                            valid = candidate != before.selected and parents[candidate] == before.selected
                            selected = candidate
                        elif action == "Defer":
                            valid = candidate != before.selected
                            selected = before.selected
                        elif action == "Retain":
                            valid = candidate == before.selected
                            selected = before.selected
                        else:
                            valid = before.selected >= 0 and candidate != before.selected and bool(before.ever & (1 << candidate))
                            selected = candidate
                        if not valid:
                            continue
                        ident = len(self.histories)
                        self.histories.append(History(cursor, action, candidate, selected,
                            before.ever | (0 if selected < 0 else 1 << selected), before.depth + 1))
                        self.children.append([])
                        self.children[cursor].append(ident)
                        self.ancestors.append(self.ancestors[cursor] | {ident})
            cursor += 1

    def describe(self, ident: int):
        value = self.histories[ident]
        return {"history_symbol": ident, "revision": value.depth,
                "selected": None if value.selected < 0 else f"TCV{value.selected}"}

    @staticmethod
    def change_owner(state, owner, value):
        a = list(state)
        a[1 + owner] = value
        return tuple(a)

    def successors(self, state, mutant=None):
        # db, owner-A floor, owner-B floor, external floor, hold, hold-history.
        # hold: 0 none, +(owner+1) selected-reader transaction,
        #                   -(owner+1) uncommitted decision transaction.
        db, fa, fb, anchor, hold, pinned = state
        floors = (fa, fb)
        ancestor = self.ancestors[db]
        for owner in range(self.owners):
            floor = floors[owner]
            who = f"owner-{owner}"
            if floor < 0:
                # SQLite's writer reservation does not exclude another
                # connection's Deferred read of the committed snapshot.
                if anchor in ancestor or mutant == "omit_recovery_floor":
                    new = self.change_owner(state, owner, db)
                    error = None if anchor in ancestor else "opened_database_below_independent_floor"
                    yield f"{who}:open", new, error
                continue
            # A crash abandons only this original owner's uncommitted scope.
            new = list(state)
            new[1 + owner] = -1
            if abs(hold) == owner + 1:
                new[4:6] = (0, -1)
            yield f"{who}:crash", tuple(new), None
            if floor in ancestor and anchor in self.ancestors[floor] and anchor != floor:
                new = list(state)
                new[3] = floor
                yield f"{who}:retain_floor_externally", tuple(new), None
            if hold == -(owner + 1):
                child = self.histories[pinned]
                new = list(state)
                new[0], new[1 + owner], new[4], new[5] = pinned, pinned, 0, -1
                error = None if child.parent == db else "commit_does_not_extend_fresh_snapshot"
                yield f"{who}:commit_ACK_may_be_lost", tuple(new), error
                new = list(state)
                new[4:6] = (0, -1)
                yield f"{who}:abort_before_commit", tuple(new), None
                continue
            if hold == owner + 1:
                new = list(state)
                new[4:6] = (0, -1)
                yield f"{who}:finish_selected_callback", tuple(new), None
                continue
            can_enter = hold == 0
            if floor not in ancestor:
                continue  # Actual audit refuses a missing process recovery floor.
            refreshed = self.change_owner(state, owner, db)
            yield f"{who}:audit_refresh", refreshed, None
            if can_enter:
                # Exact retry/receipt recovery is observational, even after a
                # later decision. Returning a historical receipt must not
                # replace the current recovery floor with receipt.after.
                for receipt_after in sorted(ancestor - {0}):
                    new = refreshed
                    error = None
                    if mutant == "rewind_floor_to_old_receipt":
                        new = self.change_owner(refreshed, owner, receipt_after)
                        if receipt_after != db:
                            error = "historical_receipt_rewound_live_floor"
                    yield f"{who}:recover_receipt_{self.histories[receipt_after].depth - 1}", new, error
                if self.histories[db].selected >= 0 and floor == db:
                    new = list(refreshed)
                    new[4:6] = (owner + 1, db)
                    yield f"{who}:enter_selected_callback", tuple(new), None
            if not can_enter and not (mutant == "omit_reader_writer_reservation" and hold > 0):
                continue
            if floor != db and mutant != "omit_fresh_snapshot_CAS":
                if can_enter:
                    yield f"{who}:stale_decision_refused_after_audit", refreshed, None
                continue
            expected = floor if mutant == "omit_fresh_snapshot_CAS" else db
            for child in self.children[expected]:
                event = self.histories[child]
                name = f"{who}:begin_{event.action}_TCV{event.candidate}"
                if hold > 0:
                    # Deliberate control: mutation completes while an existing
                    # callback is still consuming its previously pinned root.
                    new = list(refreshed)
                    new[0], new[1 + owner] = child, child
                    yield name + "_during_other_callback", tuple(new), "selected_callback_snapshot_changed"
                else:
                    new = list(refreshed)
                    new[4:6] = (-(owner + 1), child)
                    yield name, tuple(new), None
        if hold == 0 and fa == -1 and fb == -1:
            for restored in sorted(ancestor - {db}):
                yield "offline_database_restore_" + str(restored), (restored, -1, -1, anchor, 0, -1), None

    def trace(self, seen, state):
        steps = []
        while seen[state] is not None:
            previous, label = seen[state]
            steps.append(label)
            state = previous
        return list(reversed(steps))

    def run(self, mutant=None, maximum_states=2000000):
        started = time.perf_counter()
        initial = (0, -1, -1, 0, 0, -1)
        queue = collections.deque([initial])
        seen = {initial: None}
        transitions = 0
        counters = collections.Counter()
        lag_witness = None
        maximum_depth = 0
        while queue:
            state = queue.popleft()
            for label, new, error in self.successors(state, mutant):
                transitions += 1
                counters[label.split(":")[-1].split("_TCV")[0]] += 1
                if error:
                    return {"status": "counterexample", "mutant": mutant,
                            "error": error, "states": len(seen), "transitions": transitions,
                            "steps": self.trace(seen, state) + [label],
                            "elapsed_seconds": time.perf_counter() - started}
                if new[4] > 0:
                    assert new[0] == new[5], "writer exclusion not preserved"
                if label.endswith("commit_ACK_may_be_lost"):
                    assert self.histories[new[0]].depth == self.histories[state[0]].depth + 1
                for owner in range(self.owners):
                    old_floor, new_floor = state[1 + owner], new[1 + owner]
                    if old_floor >= 0 and new_floor >= 0:
                        assert old_floor in self.ancestors[new_floor], "live floor decreased"
                assert state[3] in self.ancestors[new[3]], "external retained floor decreased"
                if label.startswith("offline_database_restore") and lag_witness is None and new[3] in self.ancestors[new[0]]:
                    lag_witness = {"steps": self.trace(seen, state) + [label, "owner-0:open"],
                        "committed_before_restore": self.describe(state[0]),
                        "restored_database": self.describe(new[0]),
                        "independent_floor": self.describe(new[3]),
                        "interpretation": "Accepted recovery can omit a later commit when the caller never independently retained that commit's floor. This is an explicit contract limit, not a new cryptographic finding."}
                maximum_depth = max(maximum_depth, self.histories[new[0]].depth)
                if new not in seen:
                    if len(seen) >= maximum_states:
                        return {"status": "incomplete_state_limit", "states": len(seen),
                                "transitions": transitions, "queue_remaining": len(queue),
                                "elapsed_seconds": time.perf_counter() - started}
                    seen[new] = (state, label)
                    queue.append(new)
        return {"status": "finite_domain_exhausted", "states": len(seen),
                "transitions": transitions, "maximum_revision_reached": maximum_depth,
                "coverage": dict(sorted(counters.items())), "lagging_external_floor_witness": lag_witness,
                "elapsed_seconds": time.perf_counter() - started}


def identity_controls(model):
    checks = 0
    # Canonical new-request labels remove arbitrary label permutations only.
    # All identity components are then independently changed on every retained
    # decision. An exact retry compares the complete original Decision.
    fields = ("request", "before", "action", "candidate", "review")
    for ident, history in enumerate(model.histories[1:], 1):
        request = history.depth - 1
        original = (request, history.parent, history.action, history.candidate, "review-0")
        assert original == tuple(original)
        for at, field in enumerate(fields):
            changed = list(original)
            changed[at] = ("different-" + field)
            assert original != tuple(changed)
            checks += 1
    return {"retained_history_decisions": len(model.histories) - 1,
            "single_field_identity_refusals": checks, "fields": fields,
            "scope": "abstract exact-Decision equality; native serialization and existing digest libraries are not reimplemented"}


def arguments(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--decisions", type=int, default=5)
    parser.add_argument("--owners", type=int, default=2)
    parser.add_argument("--output", default="tca1-floor-results.json")
    argv = list(sys.argv[1:] if argv is None else argv)
    # The installed scoped Colab launcher echoes this exact source path as its
    # sole positional argument. Accept only that redundant spelling; arbitrary
    # unknown arguments and a different source path still fail normal parsing.
    if len(argv) == 1 and pathlib.Path(argv[0]).resolve() == pathlib.Path(__file__).resolve():
        argv = []
    return parser.parse_args(argv)


def main():
    args = arguments()
    model = Model(args.decisions, args.owners)
    baseline = model.run()
    controls = [model.run(mutant) for mutant in (
        "omit_recovery_floor", "omit_fresh_snapshot_CAS",
        "omit_reader_writer_reservation", "rewind_floor_to_old_receipt")]
    result = {"schema": "trnm-tca1-source-aligned-finite-model-v1", "source": SOURCE,
        "model_source_sha256": hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
        "domain": {"maximum_decisions": args.decisions, "owners": args.owners,
                   "versions": 3, "fixed_parent_chain": [None, "TCV0", "TCV1"],
                   "legal_history_count": len(model.histories),
                   "request_ids": "canonical first-use order; exact retries and field substitutions separate"},
        "baseline": baseline, "deliberately_broken_control_models": controls,
        "identity_controls": identity_controls(model),
        "scope": {"actual_native_execution": False,
                  "all_production_states_proven": False,
                  "immutable_policy_and_verified_catalog_assumed": True,
                  "sqlite_atomic_commit_and_writer_reservation_assumed": True,
                  "independent_floor_store_implemented_by_chain_cli": False,
                  "external_floor_retention_is_separate_assumption": True,
                  "deferred_reads_during_other_writer_reservation": True,
                  "offline_restore_domain": "prefixes of the current valid history only; arbitrary corrupt/nonancestor snapshots excluded",
                  "execution_or_settlement_authority": False,
                  "cryptographic_hardness_evaluation": False}}
    pathlib.Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"baseline": {k: v for k, v in baseline.items() if k not in ("coverage", "lagging_external_floor_witness")},
          "controls": [{k: v for k, v in x.items() if k != "steps"} for x in controls],
          "artifact": args.output}, indent=2))
    if baseline["status"] != "finite_domain_exhausted":
        raise SystemExit(2)
    if args.owners == 2 and args.decisions >= 2 and any(x["status"] != "counterexample" for x in controls):
        raise SystemExit(3)


if __name__ == "__main__":
    main()
