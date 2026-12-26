"""Research-only marginal values for an externally pinned adapter subset.

The caller supplies a selection, never inferred from a winning mask. This
module has no registry, credential, adoption, credit or payment interface.
"""

from dataclasses import dataclass
from fractions import Fraction
from math import comb

from contract_wire import canonical
from evaluation_bundle import artifact_id, digest_text, require
import model_attribution as model


@dataclass(frozen=True)
class Selection:
    """External replay pins. A matching artifact cannot establish actual use."""

    plan_digest: str
    parent_artifact: str
    evaluation_bundle: str
    candidate_artifact: str
    group_ids: tuple[str, ...]


def _selected_plan(raw_plan, expected):
    require(type(expected) is Selection, "SELECTION_REQUIRED")
    for value in (expected.plan_digest, expected.parent_artifact,
                  expected.evaluation_bundle, expected.candidate_artifact):
        require(digest_text(value) != "0" * 64, "SELECTION_ZERO_ID")
    ids = expected.group_ids
    require(type(ids) is tuple and len(ids) <= model.MAX_GROUPS, "SELECTION_GROUPS")
    for value in ids:
        digest_text(value)
    require(tuple(sorted(set(ids))) == ids, "SELECTION_GROUP_ORDER")
    plan = model.verify_attribution_plan(
        raw_plan, expected.plan_digest, expected_parent=expected.parent_artifact,
        expected_bundle=expected.evaluation_bundle)
    groups = plan["groups"]
    require(len({g["id"] for g in groups}) == len(groups), "SELECTION_GROUP_COLLISION")
    mask = sum(1 << i for i, group in enumerate(groups) if group["id"] in ids)
    require(mask.bit_count() == len(ids), "SELECTION_UNKNOWN_GROUP")
    # Use exactly the finite verifier's insertion and numeric validation rules.
    candidate = model._subset_model(plan, mask)
    require(artifact_id(candidate) == expected.candidate_artifact, "SELECTION_ARTIFACT")
    return groups, mask


def _restricted_shapley(values, mask):
    """Exact Shapley on the selected coalition. Ignore every excluded group."""
    count = mask.bit_count()
    shares = []
    for i in range(len(values).bit_length() - 1):
        bit = 1 << i
        if not mask & bit:
            shares.append(Fraction())
            continue
        others = mask ^ bit
        subset = others
        share = Fraction()
        while True:
            weight = Fraction(1, count * comb(count - 1, subset.bit_count()))
            share += weight * (values[subset | bit] - values[subset])
            if not subset:
                break
            subset = (subset - 1) & others
        shares.append(share)
    require(sum(shares, Fraction()) == values[mask] - values[0], "SELECTION_EFFICIENCY")
    return shares


def describe_selection(raw_plan, expected, rows, reported):
    """Replay the original table. Return dimensionless diagnostics, never awards."""
    groups, mask = _selected_plan(raw_plan, expected)
    original = model.verify_attribution_result(
        raw_plan, expected.plan_digest, rows, reported, candidate_mask=mask,
        expected_parent=expected.parent_artifact, expected_bundle=expected.evaluation_bundle)
    table = original["bounded_optimum"]["table"]
    values = [Fraction(int(r["value"][0]), int(r["value"][1])) for r in table]
    require(len(values) == 1 << len(groups)
            and all(r["mask"] == i for i, r in enumerate(table)), "SELECTION_TABLE")
    shares = _restricted_shapley(values, mask)
    gain = values[mask] - values[0]
    positive_mass = sum((max(v, 0) for v in shares), Fraction())
    # The legacy local parent-only gate can lower the ceiling to zero. It never
    # supplies independent evidence. For this diagnostic only, old group caps
    # bound a dimensionless ppm display on the same arbitrary integer scale.
    ceiling = original["candidate_gate"]["exploratory_score"]
    require(0 <= ceiling <= max(0, gain * 1_000_000), "SELECTION_SCORE_BOUND")
    scores = []
    seen_sources = set()
    for i, (group, share) in enumerate(zip(groups, shares, strict=True)):
        sources = set(group["sources"])
        require(not sources & seen_sources, "SELECTION_REUSED_SOURCE")
        seen_sources.update(sources)
        cap = group["credit_cap"]
        score = min(cap, int(ceiling * share / positive_mass)) if share > 0 else 0
        scores.append(dict(
            group=group["id"], selected=bool(mask & (1 << i)),
            distinct_sources=len(sources), collapsed_aliases=group["collapsed_aliases"],
            signed_shapley=model.fraction_wire(share), diagnostic_cap=cap,
            diagnostic_score=score))
    used = sum(row["diagnostic_score"] for row in scores)
    require(0 <= used <= ceiling, "SELECTION_SCORE_TOTAL")
    return dict(
        schema="pon-research-selected-attribution-v1", plan=expected.plan_digest,
        parent=expected.parent_artifact, candidate=expected.candidate_artifact,
        evaluation_bundle=expected.evaluation_bundle, tasks=original["tasks"],
        candidate_mask=mask, selected_gain=model.fraction_wire(gain),
        all_groups_gain=original["joint_gain"], groups=scores,
        parent_gate_passed=original["candidate_gate"]["cluster_gate"],
        diagnostic_ceiling=ceiling, diagnostic_used=used, diagnostic_unused=ceiling - used,
        scope="descriptive-selected-coalition-only", adoption_authenticated=False,
        independent_evaluation_certified=False, source_independence_authenticated=False,
        model_adoption_authorized=False, public_reward_eligible=False,
        credit_authorized=False, reward_authorized=False, external_payment_executed=False,
        consensus_work_admitted=False, production_activation=False)


def verify_selection(raw_plan, expected, rows, reported, claimed):
    """Require the complete independently recomputed report, including refusals."""
    actual = describe_selection(raw_plan, expected, rows, reported)
    require(canonical(claimed) == canonical(actual), "SELECTION_REPORT_BINDING")
    return actual
