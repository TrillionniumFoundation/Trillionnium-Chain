"""Four separately funded operators, one role each per term, with no cash sharing."""
from collections import Counter
from functools import lru_cache
from itertools import permutations, product

from capital import PERIOD, FEE, P, WIDTHS, periodic_float, last_observation


@lru_cache(None)
def account(width, roles, group):
    """One operator's roles in four terms of one repeating cycle."""
    events = []
    for term, i in enumerate(roles):
        s = PERIOD*term
        receipt = s + 16 + 2*i//width
        credit = s + (last_observation(width)+1 if group else 16 + (2*i+1)//width + 7)
        events.extend(((receipt, -FEE), (credit, 400 if i == 3 else P)))
    return periodic_float(events, 4*PERIOD)


def table_rows():
    # Term rows give role numbers by provider. Label providers by their initial role.
    first = (0, 1, 2, 3)
    for other in product(tuple(permutations(first)), repeat=3):
        yield (first, *other)


def summary():
    rows, viable, equal = 0, 0, 0
    winners = {}
    for table in table_rows():
        rows += 1
        providers = tuple(zip(*table))
        if any(roles.count(3) != 1 for roles in providers):
            continue
        viable += 1
        balanced = all(len(set(roles)) == 4 for roles in providers)
        equal += int(balanced)
        if not balanced:
            continue
        for w, group in product(WIDTHS, (False, True)):
            funding = tuple(account(w, roles, group) for roles in providers)
            key = f"{w}-" + ("group" if group else "individual")
            bucket = winners.setdefault(key, Counter())
            bucket[(sum(funding), max(funding), funding, table)] += 1
    ranked = {}
    for key, choices in winners.items():
        total, largest, funds, table = min(choices)
        ranked[key] = dict(min_sum=total, max_sum=max(choices)[0],
                           least_largest_at_min_sum=largest,
                           optimal_totals=sum(v for row, v in choices.items() if row[0] == total),
                           openings=funds, term_roles_by_provider=table)
    return dict(canonical_tables=rows, all_nonnegative=viable, each_role_once=equal,
                equal_roles_per_provider=ranked)
