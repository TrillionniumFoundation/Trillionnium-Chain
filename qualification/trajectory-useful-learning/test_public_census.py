"""Enumerate coupled outcomes, then exercise the real native witness on disposable fixtures."""
from collections import Counter
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys
import unittest

import capacity_v3 as history
import capacity_v3_finite as finite
from capacity_v3_owner import _request
from capacity_v3_owner_experiment import OWNER, fresh, operation, refused, root
from checkpoint_owner import PERMISSIONS
from checkpoint_transport import decode, decode_checkpoint
import public_census as census
import public_inputs_owner as catalogue
import public_inputs_v1 as guard
from test_capacity_v3 import ALPHA
from test_capacity_v3_finite import fixture
from test_public_inputs_intent import contents, wire
from test_public_inputs_owner import catalog, wrapped
import useful_learning_gate as gate


HERE = Path(__file__).resolve().parent
M = gate.SCALE


def exhaustive():
    """Independent oracle via every possible completion, using shared binary losses."""
    pairs = sorted({(p-c, r-c) for c, p, r in product((0, M), repeat=3)})
    outcomes = {}
    for path in product(pairs, repeat=4):
        # N=2 per stratum, retain floor -50,000 ppm. Use no prefix implementation here.
        net = min(path[i][ref] + path[i + 2][ref] + i * 100_000
                  for i in (0, 1) for ref in (0, 1))
        for t in range(5):
            outcomes.setdefault(path[:t], []).append(net)
    counts = [Counter() for _ in range(5)]
    for path, tails in outcomes.items():
        fixed = finite.PairedPrefix(2, ALPHA, finite.FIXED)
        for pair in path:
            fixed.observe(*pair)
        value = census._bounds(fixed)
        predicted = value["decision"]
        answers = {x > 0 for x in tails}
        expected = "unresolved" if len(answers) > 1 else ("certified" if True in answers else "ruled_out")
        gate.require(value["margin_sum_bounds_ppm"] == [min(tails), max(tails)]
                     and predicted == expected, "incorrect completion interval")
        counts[len(path)][predicted] += 1
    return dict(pairs=len(pairs), complete_orders=len(outcomes[()]), prefixes=len(outcomes),
                completions_compared=sum(map(len, outcomes.values())), counts=counts)


def roster(events):
    # Reconstruct the prior native experiment's exact registration, including its
    # three listed but unclaimed negative controls. Compare the resulting heads.
    data = json.loads((HERE / "public_inputs_v1.json").read_bytes())
    extra = (root("other file"),)
    controls = (guard.Origin(root("teacher variant"), data["telecom_tasks"][0], extra),
                guard.Origin(root("derived"), root("derived"), (data["assets"]["bitext"][0],)),
                guard.Origin(root("alias"), events[2].groups[1].exposure_root, extra))
    return tuple(sorted(catalog(events) + controls, key=lambda r: r.identity))


def positive_fixture():
    events, batch, _ = fixture()
    positive = tuple(replace(item, row=gate.Observation(item.row.group_root, 0, (M, M)))
                     for item in batch)
    roots = tuple(finite.commitment(item.row, item.nonce) for item in positive)
    return (*events[:2], replace(events[2], outcome_roots=roots)), positive, None


def run(binary, mode, endpoints, *, positive=False, abort=False, reference=None):
    events, batch, draws = positive_fixture() if positive else fixture(mode)
    rows = roster(events)
    registered = catalogue.inventory(OWNER, rows)
    candidate = events[1].proposal.candidate_root
    controls, checkpoints = [], []
    with fresh(binary) as (directory, plain):
        head, cursor = None, 0
        wire(binary, directory, rows, registered, {}, "enroll")

        def read(**overrides):
            args = dict(rows=rows, registered=registered, expected_checkpoint=head, candidate=candidate)
            args.update(overrides)
            before = contents(directory)
            try:
                return census.review(plain.client, plain.objects, directory / "witness", **args)
            finally:
                gate.require(contents(directory) == before, "census changed the fixture")

        def reject(reason, **kwargs):
            with refused(ValueError, reason):
                read(**kwargs)
            controls.append(reason)

        def submit(event, slot=None, interrupt=False):
            nonlocal cursor, head
            req = _request(operation(cursor), head, event, slot)
            if interrupt:
                wire(binary, directory, rows, registered, req, "exit-before-export", 81)
                reject("unconfirmed history")
            reply = wire(binary, directory, rows, registered, req)
            if interrupt:
                gate.require(reply["route"] == "target-verified", "writer did not recover")
            head = reply["receipt"]["current_checkpoint"]
            cursor += 1

        for event in events:
            submit(event)
        reject("no current observed attempt")
        previous = 0
        for until in endpoints:
            old = head
            submit(finite.Observe(batch[previous:until]), draws[until-1] if draws else None,
                   interrupt=reference is not None and previous == 0)
            reject("wrong current head", expected_checkpoint=old)
            value = read()
            gate.require(value["observed_groups"] == until and value["status"] == "observing",
                         "wrong observation prefix")
            checkpoints.append({k: value[k] for k in (
                "checkpoint", "event_count", "observed_groups", "decision", "margin_sum_bounds_ppm",
                "first_forced_group", "first_forced_record", "recorded_signal",
                "recorded_first_joint_group")})
            previous = until
        reject("unexpected candidate", candidate=root("other"))
        reject("different issuer catalogue", registered=root("changed registration"))
        if reference is not None:
            # The reader must also check the real state, even with a complete witness.
            confirmed = decode((directory / "witness" / f"{cursor}.confirm").read_bytes())
            checked = wrapped(plain, rows)
            target = decode_checkpoint(bytes.fromhex(confirmed["target"]), checked.scope, checked.profile)
            path = directory / "objects" / (target.state_root + ".json")
            path.rename(directory / "held")
            with refused(FileNotFoundError):
                read()
            controls.append("missing immutable state")
            (directory / "held").rename(path)
        if abort:
            submit(history.Abort("consent_withdrawn", root("withdrawal record")))
            submit(history.Close())
            reject("no current observed attempt")
            ledger = wrapped(plain, rows).status()["report"]
            gate.require(ledger["last_attempt"]["status"] == "aborted"
                         and ledger["spent_attempts"] == 1 and ledger["exposed_identities"] == 423,
                         "aborted accounting")
            return dict(prefixes=checkpoints, refused=controls, spent=ledger["spent_attempts"],
                        exposed=ledger["exposed_identities"], after_withdrawal="refused")
        submit(history.Stop())
        stopped = read()
        submit(history.Close())
        final = read()
        gate.require(final["status"] == "stopped" and stopped["status"] == "stopped"
                     and all(stopped[k] == value[k] == final[k] for k in checkpoints[-1]
                             if k not in ("event_count", "checkpoint")), "changed stop history")
        gate.require(final["spent_attempts"] == 1 and final["exposed_identities"] == 423
                     and all(final[k] is False for k in (*PERMISSIONS, "credit_authorized",
                              "adoption_authorized", "uniformity_authenticated")), "unexpected rights")
        if reference is not None:
            gate.require(final["checkpoint"] == reference["checkpoint"]
                         and final["catalogue"] == reference["catalogue"]
                         and final["recorded_mode"] == reference["mode"]
                         and final["recorded_first_joint_group"] == reference["first_joint_group"]
                         and final["recorded_signal"] == reference["terminal"]
                         and final["event_count"] == reference["final"]["confirmed"],
                         "wrong prior native endpoint")
        return dict(prefixes=checkpoints, final=final, refused=controls,
                    matches_prior_native_endpoint=True if reference is not None else None)


def experiment(binary):
    previous = json.loads((HERE / "public_inputs_intent_results.json").read_bytes())
    baselines = {s["mode"]: s for s in previous["runs"]}
    full = [run(binary, mode, (16, 32), reference=baselines[mode])
            for mode in (finite.FIXED, finite.RANDOM)]
    stopped = run(binary, finite.RANDOM, (14,))
    positive = run(binary, finite.FIXED, (16, 17), positive=True)
    withdrawn = run(binary, finite.FIXED, (17,), positive=True, abort=True)
    gate.require(full[1]["prefixes"][0]["recorded_signal"] == "statistical_only"
                 and stopped["final"]["recorded_first_joint_group"] == 14
                 and stopped["final"]["decision"] == "unresolved"
                 and positive["final"]["decision"] == "certified", "unexpected synthetic result")
    return dict(schema=census.NS, enumeration=exhaustive(), native=full, biased_stop=stopped,
                favorable_stop=positive, withdrawn=withdrawn)


class CensusTests(unittest.TestCase):
    def test_all_coupled_binary_completions(self):
        record = exhaustive()
        self.assertEqual((record["pairs"], record["complete_orders"], record["prefixes"],
                          record["completions_compared"]), (7, 2401, 2801, 12005))
        self.assertEqual(record["counts"][-1]["unresolved"], 0)

    def test_strict_floors_and_incompatible_arms(self):
        for gain, retain, expected in [(0, M, "ruled_out"), (M, -50_000, "ruled_out"),
                                       (1, -49_999, "certified")]:
            prefix = finite.PairedPrefix(1, ALPHA)
            prefix.observe(gain, gain)
            prefix.observe(retain, retain)
            self.assertEqual(census._bounds(prefix)["decision"], expected)
        with self.assertRaises(ValueError):
            finite.PairedPrefix(2, ALPHA).observe(-M, M)
        with self.assertRaisesRegex(ValueError, "deterministic"):
            census._bounds(finite.PairedPrefix(2, ALPHA, finite.RANDOM))

    def test_saved_replay(self):
        saved = json.loads((HERE / "public_census_results.json").read_bytes())
        previous = json.loads((HERE / "public_inputs_intent_results.json").read_bytes())
        self.assertEqual(saved["schema"], census.NS)
        self.assertEqual(saved["enumeration"], exhaustive())
        for actual, prior in zip(saved["native"], previous["runs"], strict=True):
            self.assertEqual(actual["final"]["checkpoint"], prior["checkpoint"])
            self.assertTrue(actual["matches_prior_native_endpoint"])
            early, late = actual["prefixes"]
            self.assertEqual(early["decision"], "unresolved")
            self.assertIsNone(early["first_forced_record"])
            self.assertEqual(late["margin_sum_bounds_ppm"], [0, 0])
            self.assertEqual(late["decision"], "ruled_out")
            self.assertEqual(late["first_forced_group"], 31)
            self.assertEqual(late["first_forced_record"], dict(event_count=5, observed_groups=32))
            self.assertIn("unconfirmed history", actual["refused"])
            self.assertIn("missing immutable state", actual["refused"])
        early = saved["biased_stop"]["final"]
        self.assertEqual(early["recorded_signal"], "statistical_only")
        self.assertEqual(early["decision"], "unresolved")
        self.assertEqual(early["margin_sum_bounds_ppm"], [-2*M, 16*M])
        self.assertIsNone(early["first_forced_group"])
        positive = saved["favorable_stop"]["final"]
        self.assertEqual(positive["decision"], "certified")
        self.assertEqual(positive["margin_sum_bounds_ppm"], [800_000, 16*M])
        self.assertEqual(positive["first_forced_group"], 17)
        self.assertEqual(saved["withdrawn"]["after_withdrawal"], "refused")
        for run in (*saved["native"], saved["biased_stop"], saved["favorable_stop"]):
            for key in (*PERMISSIONS, "adoption_authorized", "credit_authorized"):
                self.assertIs(run["final"][key], False)


if __name__ == "__main__":
    print(json.dumps(experiment(Path(sys.argv[1]).resolve(strict=True)), sort_keys=True, indent=2))
