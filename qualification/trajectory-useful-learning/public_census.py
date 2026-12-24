"""Read-only finite-population margins on confirmed synthetic catalogue histories.

The caller must independently pin the current checkpoint, candidate and catalogue.
This reader never repairs a pending operation or allocates an attempt.
"""
from fractions import Fraction

import capacity_v3 as history
import capacity_v3_finite as finite
import capacity_v3_intent as intent
from checkpoint_owner import PERMISSIONS
from public_inputs_intent import CatalogueWitness
import useful_learning_gate as gate


NS = "trajectory-useful-learning/public-census-v1"


def _bounds(prefix):
    """Sharp range of the minimum floor-adjusted margin. Divide both endpoints by N."""
    gate.require(all(a.mode == finite.FIXED for a in prefix.arms), "deterministic bounds only")
    snapshot = prefix.snapshot()
    intervals = [[x - arm["target_sum_ppm"] for x in arm["final_sum_bounds_ppm"]]
                 for arm in snapshot["arms"]]
    lo, hi = map(min, zip(*intervals))
    decision = "certified" if lo > 0 else "ruled_out" if hi <= 0 else "unresolved"
    gate.require(snapshot["current"] == decision, "fixed arithmetic drift")
    return dict(decision=decision, observed_groups=snapshot["observed_groups"],
                population_per_stratum=prefix.arms[0].size, margin_sum_bounds_ppm=[lo, hi],
                first_forced_group=snapshot["first_decisive_group"])


def _last_attempt(events, report, candidate):
    """Select only the most recent attempt within the most recent study."""
    last = report["last_attempt"]
    gate.require(last is not None and last["study"] == report["studies"]
                 and last["status"] in ("observing", "stopped"), "no current observed attempt")
    reserved = max(i for i, event in enumerate(events) if type(event) is history.Reserve)
    request = events[reserved]
    gate.require(request.proposal.candidate_root == candidate, "unexpected candidate")
    manifest = events[reserved + 1]
    gate.require(type(manifest) is finite.Manifest, "manifest required")
    # Use the existing fixed arithmetic even if the study records draw slots.
    # Alpha is required by the constructor. No bets occur in fixed mode.
    prefix = finite.PairedPrefix(len(manifest.groups) // 2, Fraction(last["alpha"]), finite.FIXED)
    first_record = None
    for i, event in enumerate(events[reserved + 2:], reserved + 3):
        if type(event) is finite.Observe:
            for reveal in event.batch:
                row = reveal.row
                prefix.observe(*(loss - row.candidate_loss_ppm for loss in row.reference_losses_ppm))
            # Only an entire committed batch was available to a reader at this point.
            if prefix.first_decisive is not None and first_record is None:
                first_record = dict(event_count=i, observed_groups=prefix.seen_groups)
    result = _bounds(prefix)
    recorded = last["prefix"]
    gate.require(prefix.seen_groups == recorded["observed_groups"] == last["observed_groups"]
                 and prefix.first_decisive == recorded["first_decisive_group"], "prefix mismatch")
    for a, b in zip(prefix.snapshot()["arms"], recorded["arms"], strict=True):
        # No random evidence can influence a census endpoint.
        gate.require(a == dict(b, first_evidence=None), "recorded arm mismatch")
    return dict(**result, first_forced_record=first_record, status=last["status"],
                recorded_mode=last["mode"], recorded_signal=recorded["current"],
                recorded_first_joint_group=recorded["first_joint_group"],
                study=last["study"], trial=last["trial"])


def review(client, objects, directory, *, rows, registered, expected_checkpoint, candidate):
    """Recheck a current, confirmed head under the witness writer lock. No CAS or export."""
    gate.root(expected_checkpoint)
    gate.root(candidate)
    witness = CatalogueWitness(client, objects, directory, rows=rows, registered=registered)
    with intent._serialized(directory):
        count, confirmed, pending, exported = witness._history()
        gate.require(pending is None and exported == count and count > 0, "unconfirmed history")
        projection = witness.owner._load()
        gate.require(projection.head == expected_checkpoint
                     and projection.pin.count == count
                     and projection.checkpoint.raw.hex() == confirmed["target"], "wrong current head")
        report = projection.snapshot()
        result = _last_attempt(projection.events, report, candidate)
        return dict(schema=NS, checkpoint=expected_checkpoint, candidate=candidate,
                    catalogue=registered, event_count=count, spent_attempts=report["spent_attempts"],
                    exposed_identities=report["exposed_identities"],
                    allocated_alpha_ppm=report["allocated_alpha_ppm"],
                    replay_only=True, source_truth_authenticated=False, uniformity_authenticated=False,
                    freeze_order_authenticated=False, costs_measured=False, owner_authenticated=False,
                    credit_authorized=False, adoption_authorized=False, **PERMISSIONS, **result)
