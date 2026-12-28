"""Linear number of schedule comparisons at one given full-read probability."""
from fractions import Fraction

from transfer_selector import Plan, layout, options, require


def quote(data, probability, fee=0, retain=True):
    """Return the same point decision as select, without computing all bands."""
    p = Fraction(probability)
    require(0 <= p <= 1, "probability")
    require(type(fee) is int and fee >= 0, "nonnegative request fee")
    pieces, complete, mapping = layout(data)
    order = list(pieces)
    # The prefix either needs no map, a deferred map, or an immediate map.
    # Settle that one shared charge at the end of the suffix.
    suffix = [Plan(), Plan(extra=mapping, more=int(bool(mapping))),
              Plan(mapping, int(bool(mapping)))]
    back = []
    n, d = p.numerator, p.denominator

    def key(row):
        plan, action, _ = row
        a, b = plan.endpoints(fee)
        return ((d - n) * a + n * b, a, b, plan.upfront, plan.requests,
                plan.extra, action)

    for position in reversed(order):
        choices = (Plan(actions=("hit",)),) if position in complete else tuple(
            options(*pieces[position], retain))
        next_rows = []
        for state in range(3):
            candidates = []
            for item in choices:
                new = max(state, 2 if item.map_now else int(item.map_later))
                tail = suffix[new]
                cost = Plan(item.upfront + tail.upfront, item.requests + tail.requests,
                            item.extra + tail.extra, item.more + tail.more)
                candidates.append((cost, item.actions[0], new))
            # Each legal action has a distinct name at this position. For a tie,
            # the first label orders entire paths regardless of the suffix.
            next_rows.append(min(candidates, key=key))
        suffix = [row[0] for row in next_rows]
        back.append([(action, state) for _, action, state in next_rows])

    actions = []
    state = 0
    for row in reversed(back):
        action, state = row[state]
        actions.append(action)
    selected = suffix[0].report()
    selected["actions"] = actions
    return dict(order=order, selected=selected, metric="expected_cost",
                value=str(suffix[0].cost(fee, p)))
