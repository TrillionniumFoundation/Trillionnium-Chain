"""Conditional time to a caller-checked receipt in a single retained view per recipient."""
import json
from pathlib import Path
import sys

DEPTH = 6
MULTIPLIER = 6
CLOCK_ALLOWANCE_SECONDS = 120
STAGES = ("prepare", "clock_wait", "install", "poll", "rpc", "review")
PREMISES = ("common_time_basis", "same_retained_prefix", "successful_current_reads")


def number(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"integer >= {minimum} required")
    return value


def fields(obj, names):
    if type(obj) is not dict or set(obj) != set(names):
        raise ValueError(f"expected fields {names}")


def progress_tick(counts, work, inclusion_weight):
    """Earliest covered tick for the two lower curves on the same prefix."""
    required = MULTIPLIER * number(inclusion_weight, 1)
    if counts is None or work is None:
        return None
    if not counts or len(counts) != len(work):
        raise ValueError("one pair of bounds per tick required")
    first = None
    last_count = last_work = 0
    for tick, (n, w) in enumerate(zip(counts, work, strict=True)):
        if number(n) < last_count or number(w) < last_work:
            raise ValueError("nondecreasing progress bounds required")
        last_count, last_work = n, w
        if first is None and n >= DEPTH and w >= required:
            first = tick
    return first


def clock_floor(header_seconds):
    """Least caller second satisfying the future bound for this supplied non-genesis ancestry."""
    if not header_seconds:
        raise ValueError("provide all non-genesis header timestamps")
    return max(0, max(map(number, header_seconds)) - CLOCK_ALLOWANCE_SECONDS)


def receiver_ticks(service):
    """Preparation and clock wait start together. The remaining stages run in order."""
    fields(service, STAGES)
    for value in service.values():
        if value is not None:
            number(value)
    if None in service.values():
        return None
    return max(service["prepare"], service["clock_wait"]) + sum(service[k] for k in STAGES[2:])


def estimate(plan):
    fields(plan, ("premises", "include", "inclusion_weight", "successor_count_lower",
                  "successor_work_lower", "receivers"))
    premises = plan["premises"]
    fields(premises, PREMISES)
    if any(x is not None and type(x) is not bool for x in premises.values()):
        raise ValueError("premises must be true, false or null")
    if plan["include"] is not None:
        number(plan["include"])
    gate = progress_tick(plan["successor_count_lower"], plan["successor_work_lower"],
                         plan["inclusion_weight"])
    if not isinstance(plan["receivers"], list) or not plan["receivers"]:
        raise ValueError("at least one planned receiver required")
    terms = [receiver_ticks(row) for row in plan["receivers"]]
    missing = [k for k in PREMISES if premises[k] is not True]
    if plan["include"] is None:
        missing.append("include")
    if gate is None:
        missing.append("joint_progress_within_horizon")
    missing.extend(f"receiver[{i}]" for i, term in enumerate(terms) if term is None)
    duration = None if missing else plan["include"] + gate + max(terms)
    return {"joint_progress_tick": gate, "receiver_ticks": terms,
            "conditional_delay_ticks": duration, "unmet_or_unknown": missing}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 -B confirmation_delay.py example.json")
    print(json.dumps(estimate(json.loads(Path(sys.argv[1]).read_bytes())), indent=2))
