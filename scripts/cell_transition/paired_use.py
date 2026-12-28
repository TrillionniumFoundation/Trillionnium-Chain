"""Offline paired next-use accounting. Input receipts must be verified upstream."""
from dataclasses import dataclass
from fractions import Fraction
from cell_transition import Receipt, require

MAX_PAIRS = 4096


@dataclass(frozen=True)
class Pair:
    task: str
    cluster: str


@dataclass(frozen=True)
class Trial:
    parent: bytes
    candidate: Receipt
    pairs: tuple[Pair, ...]
    comparisons: int
    elapsed_ns: int


@dataclass(frozen=True)
class Outcome:
    task: str
    parent: bytes
    candidate_pin: bytes
    revision: int
    status: str
    parent_correct: bool | None
    candidate_correct: bool | None
    # Both predictions must be made against the same held-out task.
    # The caller supplies a measured total, including failures and transfer.
    cost_units: int


@dataclass(frozen=True)
class Result:
    planned: int
    matched: int
    wins: int
    losses: int
    ties: int
    missing: tuple[str, ...]
    stops: tuple[tuple[str, str], ...]
    known_cost: int
    delta_interval: tuple[Fraction, Fraction]
    p_adjusted: Fraction | None
    paired_per_second: Fraction
    net_correct_per_cost: Fraction | None
    # No publication, payment or protocol authority follows from this result.


def exact_tail(wins: int, losses: int) -> Fraction:
    """One-sided paired exact test on discordant pairs under fair independent signs."""
    require(type(wins) is int and type(losses) is int and 0 <= wins and 0 <= losses
            and wins + losses <= MAX_PAIRS, "counts")
    n = wins + losses
    term = numerator = 1
    # Symmetry: sum(C(n,k), k=wins..n) = sum(C(n,k), k=0..losses).
    for k in range(1, losses + 1):
        term = term * (n - k + 1) // k
        numerator += term
    return Fraction(numerator, 1 << n)


def measure(plan: Trial, rows: tuple[Outcome, ...]) -> Result:
    """Summarize an externally fixed, single revision and task roster exactly once."""
    target = plan.candidate
    require(type(target) is Receipt and type(target.revision) is int and target.revision >= 2,
            "switch receipt required")
    require(all(type(x) is bytes and len(x) == 64 for x in (plan.parent, target.pin))
            and plan.parent != target.pin, "distinct TCV2 pins")
    require(type(target.previous_pin) is bytes and plan.parent == target.previous_pin,
            "parent must match the actual previous local version")
    require(type(plan.pairs) is tuple and 1 <= len(plan.pairs) <= MAX_PAIRS, "roster")
    require(type(rows) is tuple and len(rows) <= len(plan.pairs), "rows")
    require(type(plan.comparisons) is int and 1 <= plan.comparisons <= 1000000
            and type(plan.elapsed_ns) is int and plan.elapsed_ns > 0, "plan constants")
    tasks, clusters = set(), set()
    for pair in plan.pairs:
        require(type(pair) is Pair and all(type(x) is str and 1 <= len(x) <= 256
                for x in (pair.task, pair.cluster)), "task and cluster")
        require(pair.task not in tasks and pair.cluster not in clusters, "repeated unit")
        tasks.add(pair.task)
        clusters.add(pair.cluster)
    stops = []
    wins = losses = ties = cost = 0
    for row in rows:
        require(type(row) is Outcome and type(row.task) is str and row.task in tasks,
                "duplicate or unplanned task")
        tasks.remove(row.task)
        require(type(row.parent) is bytes and row.parent == plan.parent
                and type(row.candidate_pin) is bytes and row.candidate_pin == target.pin
                and type(row.revision) is int and row.revision == target.revision, "version")
        require(type(row.cost_units) is int and row.cost_units >= 0, "cost")
        cost += row.cost_units
        require(type(row.status) is str, "status")
        if row.status != "paired_use":
            require(row.status in {"deferred", "revoked", "unavailable", "timeout", "failed"}
                    and row.parent_correct is None and row.candidate_correct is None, "stop")
            stops.append((row.task, row.status))
            continue
        a, b = row.parent_correct, row.candidate_correct
        require(type(a) is bool and type(b) is bool, "paired outcomes")
        wins += b and not a
        losses += a and not b
        ties += a == b
    n = len(plan.pairs)
    matched = wins + losses + ties
    absent = n - matched
    diff = wins - losses
    bounds = (Fraction(diff - absent, n), Fraction(diff + absent, n))
    adjusted = None if absent else min(Fraction(1), plan.comparisons * exact_tail(wins, losses))
    efficiency = Fraction(diff, cost) if not absent and cost else None
    return Result(n, matched, wins, losses, ties, tuple(sorted(tasks)), tuple(sorted(stops)),
                  cost, bounds, adjusted, Fraction(matched * 10**9, plan.elapsed_ns), efficiency)
