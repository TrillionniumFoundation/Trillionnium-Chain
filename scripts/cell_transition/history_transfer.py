"""Price a small, owner-approved TCV2 target against a TCH1 history prefix.

This is an offline estimate. It neither obtains bytes nor changes the archive.
"""
from cell_transition import _project, require
from transfer_selector import LEAF, select
from transfer_quote import quote


def _width(members):
    # A multi-piece member reveals its step. Single-piece members are
    # cost-equivalent at any common step large enough to contain them.
    widths = {m.chunks[0].size for m in members if len(m.chunks) > 1}
    require(len(widths) <= 1, "one effective piece width")
    if widths:
        step = next(iter(widths))
    else:
        step = max(LEAF, 1 << (max(m.size for m in members) - 1).bit_length())
    for member in members:
        require(len(member.chunks) == (member.size + step - 1) // step,
                "member must fit common layout")
    return step


def _known(history, prior):
    if not prior:
        return set()
    requests = [(i, pin) for i, (_, pin) in enumerate(prior, 1)]
    views = history.read_many(requests)
    known = set()
    for (wire, pin), view in zip(prior, views, strict=True):
        members = _project(wire, pin)
        require(view.pin == pin and set(view.files) == {m.locator for m in members},
                "retained files")
        known.update(part for m in members for part in m.chunks)
    return known


def plan(history, prior, target, queries, *, fee=0, probability=None, interval=(0, 1),
         include_bands=True):
    """Estimate cold transport with no previously held leaves or cached mappings.

    The caller supplies the approved prefix and target as (wire, pin) pairs.
    Each half-open query is keyed by the target's member locator. No content
    outside this prefix is credited, even if the archive later grew.
    """
    prior = tuple(prior)
    wire, pin = target
    members = _project(wire, pin)
    width = _width(members)
    locators = [m.locator for m in members]
    position = {locator: i for i, locator in enumerate(locators)}
    ranges = [[position[locator], start, stop] for locator, start, stop in queries]
    known = _known(history, prior)
    complete, missing = [], set()
    for i, member in enumerate(members):
        for j, part in enumerate(member.chunks):
            if part in known:
                complete.append([i, j])
            else:
                # The selector prices transfer by piece position. Aliasing
                # between unpaid positions needs a different objective.
                require(part not in missing, "unpaid pieces must have distinct content")
                missing.add(part)
    spec = dict(width=width, sizes=[m.size for m in members],
                ranges=ranges, complete=complete)
    if include_bands:
        result = select(spec, fee=fee, probability=probability, interval=interval)
    else:
        require(probability is not None, "point estimates require a probability")
        result = quote(spec, probability, fee=fee)
    return dict(pin=pin.hex(), prefix=len(prior), locators=[x.hex() for x in locators],
                effective_width=width, retained_positions=len(complete),
                full_new_parts=len(missing), full_new_bytes=sum(k.size for k in missing),
                full_new_wire_bytes=0 if any(p == pin for _, p in prior) else len(wire),
                transport=result)
