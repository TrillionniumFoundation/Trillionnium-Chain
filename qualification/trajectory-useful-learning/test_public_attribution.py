"""Synthetic oracle checks and a separately pinned aggregate historical control."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from itertools import permutations, product
import json
from math import factorial
import sys
from threading import Barrier
import unittest

import capacity_v3_finite as finite
from capacity_v3_owner_experiment import operation, refused, root
import public_attribution as audit
from test_capacity_v3 import ALPHA
import useful_learning_gate as gate


sys.path.insert(0, str(audit.FORMAL))
try:
    import test_model_attribution as fixture
finally:
    sys.path.pop(0)


M = audit.M
SAVED = audit.HERE / "public_attribution_results.json"


def exact(value):
    return value, value


def paired_score(good):
    # Two strata of four paired groups each. Both controls have loss 1/2.
    paired = finite.PairedPrefix(4, ALPHA)
    for i in range(4):
        loss = 0 if i < good else M
        for _ in range(2):
            paired.observe(M // 2 - loss, M // 2 - loss)
    lo, hi = audit.census._bounds(paired)["margin_sum_bounds_ppm"]
    gate.require(lo == hi, "missing outcomes")
    return Fraction(lo, 4)


def ambiguity():
    # The only unobserved coalition is {B}. A is bit zero.
    known = (exact(paired_score(2)), exact(paired_score(2)), (-500_000, 500_000),
             exact(paired_score(3)))
    costs = tuple(exact(k.bit_count() * 25_000) for k in range(4))
    worlds = []
    for omitted in (1, 4):
        complete = (*known[:2], exact(paired_score(omitted)), known[3])
        worlds.append(audit.intervals(complete, 3, penalties=costs))
    return dict(description="synthetic four-group strata, assumed 25000 ppm per included group",
                hidden=audit.intervals(known, 3, penalties=costs), completions=worlds)


def exhaustive():
    # Independent oracle. Enumerate all corners of an asymmetric three-player
    # box, then average contributions over actual orders for each selected subset.
    bands = tuple((3*k-19, 5*k+11) for k in range(8))
    fees = tuple((k, k+1) for k in range(8))
    net = [(a-d, b-c) for (a,b), (c,d) in zip(bands, fees, strict=True)]
    checked = 0
    for mask in range(1, 8):
        players = [i for i in range(3) if mask & (1 << i)]
        actual = audit.intervals(bands, mask, penalties=fees)["conditional_net"]
        for row in actual["groups"]:
            i = row["bit"]
            loo, shapley = [], []
            for values in product(*net):
                loo.append(values[mask] - values[mask ^ (1 << i)])
                total = 0
                for order in permutations(players):
                    position = order.index(i)
                    before = sum(1 << p for p in order[:position])
                    total += values[before | (1 << i)] - values[before]
                shapley.append(Fraction(total, factorial(len(players))))
                checked += 1
            for key, series in (("leave_one_out", loo), ("shapley", shapley)):
                gate.require(row[key] == [str(min(series)), str(max(series))], "bad endpoint")
    return dict(players=3, selected_masks=7, corners=256, player_corner_checks=checked)


def setup_case(variants, sources, caps, *, partial=False, mask=None):
    model = audit.model
    rows = fixture.fixture_rows()
    if partial:
        for r in rows[3:]:
            r["x"][1] = 0
    parent = fixture.fixture_parent()
    contract = model.integer_linear_contract(parent)
    submissions, origins = [], {}
    for i, (coord, weight, alternate) in enumerate(variants):
        key = fixture.identity(str(i))
        adapter = fixture.adapter(contract, coord, weight, alternate)
        submissions.append(dict(id=key, adapter=adapter))
        origins[key] = root(["source", sources[i]])
    bundle = root("fixed synthetic panel")
    raw, digest = model.freeze_attribution_plan(
        parent=parent, evaluation_bundle=bundle, partition="evaluation", rows=rows,
        submissions=submissions, admitted_sources=origins,
        source_caps={s: c for s,c in zip(origins.values(), caps, strict=True)})
    plan = model.verify_attribution_plan(raw, digest)
    if mask is None:
        mask = (1 << len(plan["groups"])) - 1
    chosen = tuple(g["id"] for i, g in enumerate(plan["groups"]) if mask & (1 << i))
    selection = audit.adopted.Selection(
        digest, model.artifact_id(parent), bundle, model.artifact_id(model._subset_model(plan, mask)), chosen)
    reported = model.evaluate_attribution_plan(raw, digest, rows, candidate_mask=mask)
    active = tuple(sorted(set(origins.values())))
    return raw, selection, active, rows, reported


def duplicate_case():
    return setup_case(((0,5,False), (1,5,False), (0,5,True)), (0,1,2), (100,100,9))


def adapter_controls():
    raw, selection, active, rows, report = duplicate_case()
    session = audit.AdapterAudit(raw, selection, active=active, prediction_limit=288)
    first = session.verify(operation(0), rows, report)
    gate.require(session.verify(operation(0), rows, report) == first, "same operation charged twice")
    altered = deepcopy(report)
    altered["bounded_optimum"]["table"][1]["value"] = ["1", "3"]
    with refused(ValueError, "changed or refused request"):
        session.verify(operation(0), rows, altered)
    with refused(ValueError, "ATTRIBUTION_RESULT_BINDING"):
        session.verify(operation(1), rows, altered)
    with refused(ValueError, "changed or refused request"):
        session.verify(operation(1), rows, report)
    repeated = session.verify(operation(2), rows, report)
    with refused(ValueError, "budget spent"):
        session.verify(operation(3), rows, report)
    session.withdraw(root(["source", 2]))
    with refused(ValueError, "revoked table"):
        session.verify(operation(0), rows, report)
    with refused(ValueError, "revoked table"):
        session.verify(operation(3), rows, report)
    revoked = session.snapshot()
    gate.require(revoked["current"] is None and revoked["charged_prediction_rows"] == 288,
                 "withdrawal must suppress diagnostics without refund")
    raw, selection, active, rows, claim = setup_case(
        ((0,10,False), (1,-3,False)), (0,1), (100,100), partial=True)
    signed = audit.AdapterAudit(raw, selection, active=active, prediction_limit=96)
    negative = signed.verify(operation(4), rows, claim)
    return dict(duplicate=repeated, withdrawn=revoked, negative=negative)


def experiment(panel):
    return dict(**audit._scope(), public_history=audit.historical_panel(panel),
                census=audit.census_controls(), ambiguity=ambiguity(), adapter=adapter_controls(),
                oracle=exhaustive())


class MarginalTests(unittest.TestCase):
    def test_same_joint_different_sign(self):
        cases = ambiguity()
        for field, loo, shares in (
            ("gross", (500_000, -250_000), (250_000, -125_000)),
            ("conditional_net", (475_000, -275_000), (225_000, -150_000)),
        ):
            hidden = cases["hidden"][field]
            for idx, complete in enumerate(cases["completions"]):
                self.assertEqual(complete[field]["gain_vs_empty"], hidden["gain_vs_empty"])
                player = complete[field]["groups"][0]
                self.assertEqual(player["leave_one_out"], [str(loo[idx])]*2)
                self.assertEqual(player["shapley"], [str(shares[idx])]*2)
                for row, bounds in zip(complete[field]["groups"], hidden["groups"], strict=True):
                    for k in ("leave_one_out", "shapley"):
                        self.assertLessEqual(Fraction(bounds[k][0]), Fraction(row[k][0]))
                        self.assertGreaterEqual(Fraction(bounds[k][1]), Fraction(row[k][1]))
        known = cases["hidden"]["conditional_net"]
        self.assertEqual(known["groups"][0]["leave_one_out"], ["-275000", "725000"])
        self.assertEqual(known["groups"][0]["shapley"], ["-150000", "350000"])

    def test_every_three_player_corner(self):
        self.assertEqual(exhaustive()["player_corner_checks"], 3072)

    def test_bad_domains_and_incomplete_penalties(self):
        table = (exact(0), exact(1))
        self.assertIsNone(audit.intervals(table, 1)["conditional_net"])
        for wrong in (list(table), table + (exact(0),), ((1,0), exact(1)),
                      (exact(True), exact(1)), (exact(1.5), exact(0)), (exact(0), exact(M+1))):
            with self.assertRaises(ValueError):
                audit.intervals(wrong, 1)
        for mask in (0, True, 2):
            with self.assertRaises(ValueError):
                audit.intervals(table, mask)
        for wrong in ((exact(0),), (exact(-1), exact(0)), ((0,False), exact(1))):
            with self.assertRaises(ValueError):
                audit.intervals(table, 1, penalties=wrong)

    def test_historical_negative_control(self):
        record = json.loads(SAVED.read_bytes())["public_history"]
        self.assertEqual(record, audit.historical_summary(record["mean_accuracy_ppm"]))
        self.assertEqual((record["task_groups"], record["known_sources"]), (55, 109))
        self.assertEqual(record["historical_gate"], "Aborted")
        self.assertEqual(record["observed_removal_models"], 0)
        self.assertEqual(record["cost_fields_missing"], 6)
        self.assertIsNone(record["individual_values"])
        self.assertIsNone(record["conditional_net"])
        lo, hi = map(Fraction, record["conditional_removal_ppm"])
        self.assertTrue(lo < 0 < hi and hi-lo == M)
        self.assertGreater(Fraction(record["joint_margin_ppm"]), 0)
        shifted = deepcopy(record["mean_accuracy_ppm"])
        for role in shifted["gain"]:
            shifted["gain"][role] = str(Fraction(shifted["gain"][role]) + 1)
        with self.assertRaisesRegex(ValueError, "absolute accuracy"):
            audit.historical_summary(shifted)
        with self.assertRaises(ValueError):
            audit.historical_panel({})

    def test_census_does_not_authorize_attribution(self):
        span = audit.census_controls()
        positive = span["controls"][-1]
        self.assertEqual(positive["decision"], "certified")
        self.assertEqual(positive["conditional_removal_ppm"], ["-950000", "1000000"])
        self.assertIsNone(positive["individual_values"])
        self.assertEqual(span["withdrawn"], "refused")

    def test_original_table_replay_budget_copy_and_withdrawal(self):
        cases = adapter_controls()
        charged = cases["duplicate"]
        self.assertEqual(charged["attempts"], 3)
        self.assertEqual(charged["verified_requests"], 2)
        self.assertEqual(charged["distinct_verified_tables"], 1)
        self.assertEqual(charged["duplicate_verifications"], 1)
        self.assertEqual(charged["charged_prediction_rows"], 288)
        members = charged["current"]["gross"]["groups"]
        self.assertEqual(sorted(row["distinct_sources"] for row in members), [1,2])
        self.assertEqual(sorted(row["collapsed_aliases"] for row in members), [0,1])
        self.assertEqual(sorted(row["diagnostic_cap"] for row in members), [9,100])
        self.assertEqual([row["shapley"][0] for row in members], ["500000"]*2)
        self.assertIsNone(cases["withdrawn"]["current"])
        penalty = cases["negative"]["current"]["gross"]
        self.assertEqual(sorted(int(r["shapley"][0]) for r in penalty["groups"]), [-62500,937500])
        self.assertEqual(sorted(int(r["leave_one_out"][0]) for r in penalty["groups"]), [-125000,875000])

    def test_same_lineage_and_nonselected_dependencies(self):
        raw, selection, active, rows, claim = setup_case(
            ((0,5,False), (1,5,False)), (0,0), (13,13))
        session = audit.AdapterAudit(raw, selection, active=active, prediction_limit=48)
        answer = session.verify(operation(0), rows, claim)
        self.assertEqual(len(answer["current"]["gross"]["groups"]), 1)
        raw, selection, active, rows, claim = setup_case(
            ((0,5,False), (1,5,False)), (0,1), (13,13), mask=1)
        plan = audit.model.verify_attribution_plan(raw, selection.plan_digest)
        audit_session = audit.AdapterAudit(raw, selection, active=active, prediction_limit=96)
        audit_session.verify(operation(0), rows, claim)
        excluded = plan["groups"][1]["sources"][0]
        audit_session.withdraw(excluded)
        audit_session.withdraw(excluded)
        self.assertEqual(audit_session.snapshot()["withdrawn_sources"], 1)
        with self.assertRaisesRegex(ValueError, "revoked table"):
            audit_session.verify(operation(0), rows, claim)

    def test_concurrent_retries_and_withdrawal(self):
        raw, selection, active, rows, report = duplicate_case()
        session = audit.AdapterAudit(raw, selection, active=active, prediction_limit=192)
        start = Barrier(4, timeout=10)
        def retry(_):
            start.wait()
            return session.verify(operation(0), rows, report)
        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = list(pool.map(retry, range(4)))
            self.assertTrue(all(r == replies[0] for r in replies))
            self.assertEqual(session.snapshot()["charged_prediction_rows"], 96)
            together = Barrier(2, timeout=10)
            def revoke():
                together.wait()
                session.withdraw(active[0])
            def submit():
                together.wait()
                try:
                    session.verify(operation(1), rows, report)
                    return 192
                except ValueError as exc:
                    self.assertIn("revoked table", str(exc))
                    return 96
            a, b = pool.submit(revoke), pool.submit(submit)
            a.result()
            state = b.result()
        self.assertIsNone(session.snapshot()["current"])
        self.assertEqual(session.snapshot()["charged_prediction_rows"], state)
        with self.assertRaisesRegex(ValueError, "revoked table"):
            session.verify(operation(0), rows, report)

    def test_wrong_source_and_candidate(self):
        raw, selection, active, _, _ = duplicate_case()
        for wrong in (active[1:], active[::-1], list(active)):
            with self.assertRaises(ValueError):
                audit.AdapterAudit(raw, selection, active=wrong, prediction_limit=1000)
        with self.assertRaises(ValueError):
            audit.AdapterAudit(raw, replace(selection, candidate_artifact=root("wrong")),
                               active=active, prediction_limit=1000)

    def test_recompute_and_no_authority(self):
        data = json.loads(SAVED.read_bytes())
        self.assertEqual(data["ambiguity"], ambiguity())
        self.assertEqual(data["adapter"], adapter_controls())
        self.assertEqual(data["census"], audit.census_controls())
        self.assertEqual(data["oracle"], exhaustive())
        def visit(obj):
            if isinstance(obj, dict):
                if obj.get("schema") == audit.NS:
                    for key in (*audit.PERMISSIONS, "credit_authorized", "adoption_authorized",
                                "external_payment_executed", "costs_measured"):
                        self.assertIs(obj[key], False)
                for child in obj.values():
                    visit(child)
            if isinstance(obj, list):
                for child in obj:
                    visit(child)
        visit(data)


if __name__ == "__main__":
    panel = audit.panel_io.load_json(sys.argv[1])
    print(json.dumps(experiment(panel), sort_keys=True, indent=2))
