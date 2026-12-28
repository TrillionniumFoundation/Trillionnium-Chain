"""Offline TCH1 pricing for repeated unpaid TCV2 chunks.

Use only after owner approval. This module reads a history prefix and estimates
transport. It does not fetch, install, authorize or publish any content.
"""
from collections import defaultdict
from fractions import Fraction

from cell_transition import _project, require
from history_transfer import _known, _width
from transfer_quote import quote
from transfer_selector import LEAF, Plan, bands, layout, prune, select


def _menu(part, positions, pieces, resident):
    """One full transfer per content identity. Every initial leaf remains local."""
    row = dict(positions=positions, leaves=[], fill_from=None, remaining=[])
    if resident:
        return row, (Plan(actions=("hit",)),)

    now = 0
    offsets = set()
    for slot in positions:
        _, proof, wanted, _ = pieces[slot]
        for leaf in sorted(wanted):
            row["leaves"].append((*slot, leaf))
            now += min(LEAF, part.size - leaf * LEAF) + proof
            offsets.add(leaf)
    if not offsets:
        return row, (Plan(extra=part.size, more=1, actions=("later-block",)),)

    whole = Plan(part.size, 1, actions=("block",))
    remaining = sorted(set(range((part.size + LEAF - 1) // LEAF)) - offsets)
    if not remaining:
        # All offsets cost at least the full body, plus position proofs.
        return row, (whole,)

    # Only after the local requests may a completion use the union of offsets.
    # Reassemble and check the whole chunk before sharing it across destinations.
    donor = min(positions, key=lambda slot: (pieces[slot][1], slot))
    proof = pieces[donor][1]
    later = sum(min(LEAF, part.size - leaf * LEAF) + proof for leaf in remaining)
    row.update(fill_from=donor, remaining=remaining)
    n = len(row["leaves"])
    return row, (
        whole,
        Plan(now, n, later, len(remaining), True, True, ("leaves-rest",)),
        Plan(now, n, part.size, 1, True, False, ("leaves-block",)),
    )


def _settle(plan, mapping):
    # A later leaf is possible only after an initial leaf in this model.
    return plan + Plan(mapping, 1) if plan.map_now else plan


def _compact(menus, mapping, fee, p):
    """Fixed probability. Compare the additive optimum with a map-free plan."""
    def key(plan):
        return (plan.cost(fee, p), plan.endpoints(fee), plan.upfront,
                plan.requests, plan.extra, plan.actions)

    def combine(plans):
        return Plan(sum(s.upfront for s in plans), sum(s.requests for s in plans),
                    sum(s.extra for s in plans), sum(s.more for s in plans),
                    any(s.map_now for s in plans), any(s.map_later for s in plans),
                    tuple(s.actions[0] for s in plans))

    direct = combine([choices[0] for choices in menus])
    mixed = combine([min(choices, key=key) for choices in menus])
    return min((direct, _settle(mixed, mapping)), key=key)


def _choose(menus, mapping, fee, probability, interval, include_bands):
    if probability is not None:
        p = Fraction(probability)
        require(0 <= p <= 1, "probability")
        if not include_bands:
            chosen = _compact(menus, mapping, fee, p)
            return dict(metric="expected_cost", selected=chosen.report(),
                        value=str(chosen.cost(fee, p)))
    plans = [Plan()]
    for choices in menus:
        plans = list(prune((a + b for a in plans for b in choices), fee, True))
    plans = list(prune((_settle(plan, mapping) for plan in plans), fee, False))

    if probability is None:
        lo, hi = map(Fraction, interval)
        require(0 <= lo <= hi <= 1, "probability interval")
        low = min(s.cost(fee, lo) for s in plans)
        high = min(s.cost(fee, hi) for s in plans)

        def score(s):
            return max(s.cost(fee, lo) - low, s.cost(fee, hi) - high)

        metric = "max_regret"
    else:
        def score(s):
            return s.cost(fee, p)

        metric = "expected_cost"
    chosen = min(plans, key=lambda s: (score(s), s.endpoints(fee), s.upfront, s.actions))
    return dict(metric=metric, selected=chosen.report(), value=str(score(chosen)),
                bands=[[str(a), str(b), s.report()] for a, b, s in bands(plans, fee)])


def plan(history, prior, target, queries, *, fee=0, probability=None,
         interval=(0, 1), include_bands=True):
    """Price authorized half-open ranges with no held leaves or cached maps.

    The ordinary history_transfer report is preserved for distinct unpaid
    positions. For repeated unpaid content, transport.content_groups aligns
    with transport.order and every action list. Its slots use the locator
    order of this release. Only complete, checked chunks are shareable.
    """
    require(type(fee) is int and fee >= 0, "nonnegative request fee")
    require(type(include_bands) is bool and (include_bands or probability is not None),
            "compact report requires a probability")
    prior = tuple(prior)
    wire, pin = target
    members = _project(wire, pin)
    width = _width(members)
    locators = [m.locator for m in members]
    index = {locator: i for i, locator in enumerate(locators)}
    ranges = [[index[locator], a, b] for locator, a, b in queries]
    known = _known(history, prior)
    complete, groups = [], defaultdict(list)
    for f, member in enumerate(members):
        for i, part in enumerate(member.chunks):
            groups[part].append((f, i))
            if part in known:
                complete.append([f, i])
    spec = dict(width=width, sizes=[m.size for m in members], ranges=ranges,
                complete=complete)
    missing = groups.keys() - known
    if all(len(groups[part]) == 1 for part in missing):
        if include_bands:
            transport = select(spec, fee=fee, probability=probability, interval=interval)
        else:
            transport = quote(spec, probability, fee=fee)
    else:
        pieces, _, mapping = layout(spec)
        rows, menus = zip(*(_menu(part, slots, pieces, part in known)
                            for part, slots in groups.items()))
        transport = _choose(menus, mapping, fee, probability, interval, include_bands)
        transport.update(order=[r["positions"][0] for r in rows], content_groups=list(rows))

    return dict(pin=pin.hex(), prefix=len(prior), locators=[x.hex() for x in locators],
                effective_width=width, retained_positions=len(complete),
                full_new_parts=len(missing), full_new_bytes=sum(k.size for k in missing),
                full_new_wire_bytes=0 if any(p == pin for _, p in prior) else len(wire),
                transport=transport)
