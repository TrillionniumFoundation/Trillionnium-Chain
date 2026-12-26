"""Accounting over four obligations. No native calls, signing or payment."""
from collections import defaultdict
from itertools import product

PRICES = (200, 323, 324, 325, 343, 344, 400)
WIDTHS = (1, 2, 4, 8)
DELAYS = (0, 1, 3, 6)
FEE = 343
SINGLE = (0, 0, 0, 0)
SPLIT = (0, 1, 2, 3)


def partitions(prefix=(0,)):
    """Unique assignments up to renaming. The last obligation covers the version."""
    if len(prefix) == 4:
        yield prefix
    else:
        for x in range(max(prefix) + 2):
            yield from partitions(prefix + (x,))


def ceiling(x, divisor):
    return -(-x // divisor)


def prices(price):
    return (price,) * 3 + (400,)


def net(owners, price):
    """Maximum additional cost each provider can bear, negative if already short."""
    totals = [0] * (max(owners) + 1)
    for j, v in zip(owners, prices(price)):
        totals[j] += v - FEE
    return tuple(totals)


def floor(owners, costs):
    """Smallest nonnegative common member denomination. None means infeasible."""
    if len(costs) != max(owners) + 1 or any(type(x) is not int or x < 0 for x in costs):
        raise ValueError("one nonnegative integer cost per provider")
    minimum = 0
    for j, cost in enumerate(costs):
        n, z = owners[:3].count(j), int(owners[3] == j)
        need = cost + (n + z) * FEE - 400 * z
        if n:
            minimum = max(minimum, ceiling(need, n))
        elif need > 0:
            return None
    return minimum


def packed(width):
    return tuple(16 + t // width for t in range(8))


def required(owners, price, calendar, policy, delay=0):
    """Fee float immediately before service-independent receipt costs."""
    if policy not in ("ordered", "prior_block", "confirmed"):
        raise ValueError("unknown credit policy")
    if type(delay) is not int or delay < 0:
        raise ValueError("nonnegative heights only")
    vals = prices(price)
    needs = [0] * (max(owners) + 1)
    for i, j in enumerate(owners):
        # Credit may fund a receipt only on the same account.
        earned = sum(vals[k] for k in range(i) if owners[k] == j and
                     (policy == "ordered" or calendar[2*k+1] +
                      (6 + delay if policy == "confirmed" else 0) < calendar[2*i]))
        needs[j] = max(needs[j], FEE * owners[:i+1].count(j) - earned)
    return tuple(needs)


def earliest(owners, price, width, opening, delay):
    """Earliest inclusions when each acceptance can be reused after observation."""
    if width not in WIDTHS or type(delay) is not int or delay < 0:
        raise ValueError("unsupported width or delay")
    if len(opening) != max(owners)+1 or any(type(x) is not int or x < 0 for x in opening):
        raise ValueError("one nonnegative integer opening per provider")
    pending = defaultdict(list)
    funds = list(opening)
    h, left = 16, width
    calendar = []
    for slot in range(8):
        i = slot // 2
        j = owners[i]
        if not left:
            h, left = h + 1, width
        if slot % 2:
            pending[j].append((h + 7 + delay, prices(price)[i]))
        else:
            while funds[j] < FEE:
                if not pending[j]:
                    return None
                ready, amount = pending[j].pop(0)
                if ready > h:
                    h, left = ready, width
                funds[j] += amount
            funds[j] -= FEE
        calendar.append(h)
        left -= 1
    return tuple(calendar)


def funded_height(q, spare, missing, delay):
    """Delay applies independently after each required funding confirmation wave."""
    lag = 6 + delay
    if missing <= spare:
        return ceiling(4 + missing, q) + lag
    return ceiling(4, q) + lag + ceiling(missing - spare, q) + lag


def frontier(price, width, delay):
    # Before fee k only a prefix j < k of the earlier member payments can be used.
    candidates = {k*FEE - j*price for k in range(1, 5) for j in range(k)}
    changes = []
    for money in sorted(n for n in candidates if n >= FEE):
        times = earliest(SINGLE, price, width, (money,), delay)
        if times is None or times[-1] >= 50:
            continue
        end = times[-1] + 6 + delay
        if not changes or end < changes[-1][1]:
            changes.append([money, end])
    return changes


def model():
    assignments = list(partitions())
    outcomes = {}
    for price in PRICES:
        counts = sum(min(net(a, price)) >= 0 for a in assignments)
        outcomes[price] = dict(nonnegative_all_before_cost=counts,
                               pooled=net(SINGLE, price)[0], separate=net(SPLIT, price),
                               pooled_ordered_float=required(SINGLE, price, packed(1), "ordered")[0])
    checks = {}
    for delay, width in product(DELAYS, WIDTHS):
        inclusive = within35 = in_time_min = 0
        for owners, price in product(assignments, PRICES):
            fast = packed(width)
            low = required(owners, price, fast, "ordered")
            high = required(owners, price, fast, "confirmed", delay)
            if sum(high) != 4*FEE or earliest(owners, price, width, high, delay) != fast:
                raise ValueError("packed float")
            times = earliest(owners, price, width, low, delay)
            if times is None or required(owners, price, times, "confirmed", delay) != low:
                raise ValueError("minimum allocation")
            inclusive += int(times[-1] < 50)
            within35 += int(times[-1] + 6 + delay <= 35)
            in_time_min += int(times == fast)
        checks[f"{delay}-{width}"] = dict(last_inclusion_before_50=inclusive,
            all_observed_by_35=within35, matches_packed_calendar=in_time_min)
    return dict(assignment_count=len(assignments), per_price=outcomes,
                price_assignment_pairs_per_row=len(assignments)*len(PRICES),
                ordered_min_opening_with_confirmed_reuse_by_delay_width=checks,
                pooled_324_fee_float_and_last_observation_if_included_before_50={
                    f"{d}-{w}": frontier(324, w, d) for d, w in product(DELAYS, WIDTHS)})
