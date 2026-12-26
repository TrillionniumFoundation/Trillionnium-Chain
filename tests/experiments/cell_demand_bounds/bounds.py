"""Finite FCFS accounting model for complete TCQ3 offers. No transport is run."""
from bisect import bisect_left
from collections import deque
from dataclasses import dataclass
from fractions import Fraction
from math import ceil, floor
import json

COST = 263119
BUDGET = 789357
SLOTS = BUDGET // COST
POLICIES = ("fixed", "reissue_before", "reissue_late")
MAX_WINDOWS = 256
MAX_DEMAND = 4096


@dataclass
class Job:
    identity: int
    arrival: int
    pin: int
    # One-based position in the queue when this request initially arrived.
    rank: int


def require(flag, message):
    if not flag:
        raise ValueError(message)


def suffix_max(prefix):
    """Maximum suffix of the increments of a prefix-sum array, including empty."""
    return prefix[-1] - min(prefix)


def simulate(arrivals, changes, policy):
    require(policy in POLICIES, "policy")
    require(1 <= len(arrivals) <= MAX_WINDOWS and len(arrivals) == len(changes), "horizon")
    require(all(type(v) is int and v >= 0 for v in arrivals) and sum(arrivals) <= MAX_DEMAND,
            "non-negative integer arrivals, bounded total")
    require(all(type(v) is bool for v in changes), "boolean cutovers")
    queue = deque()
    jobs, deliveries, trace = [], [], []
    version = issued = invalid = wasted = obsolete = charged = 0
    supply = [0]
    net = [0]
    for window, (new, change) in enumerate(zip(arrivals, changes)):
        for _ in range(new):
            job = Job(len(jobs), window, version, len(queue) + 1)
            queue.append(job)
            jobs.append(job)
        issued += new
        selected = min(SLOTS, len(queue))
        lost = change and policy == "reissue_late"
        # The before-policy rebinds the entire queue before sending. Under
        # the late policy the selected transmissions precede the rebind.
        if lost:
            charged += selected * COST
            wasted += selected
        if change:
            version += 1
            if policy != "fixed":
                for job in queue:
                    require(job.pin == version - 1, "unexpected active generation")
                    invalid += 1
                    issued += 1
                    job.pin = version
        if not lost:
            charged += selected * COST
            for _ in range(selected):
                job = queue.popleft()
                require(job.identity == len(deliveries), "FCFS order or duplicate")
                if job.pin != version:
                    require(policy == "fixed", "stale acceptance")
                    obsolete += 1
                deliveries.append(window)
        available = 0 if lost else SLOTS
        supply.append(supply[-1] + available)
        net.append(net[-1] + new - available)
        require(len(queue) == suffix_max(net), "backlog disagrees with prefix sums")
        require(len(jobs) == len(deliveries) + len(queue), "demand conservation")
        require(issued == invalid + len(deliveries) + len(queue), "attempt conservation")
        require(charged == COST * (wasted + len(deliveries)) and wasted <= invalid,
                "transfer conservation")
        require(selected * COST <= BUDGET, "window response budget")
        trace.append({
            "arrival_count": new, "cutover": change, "generation": version,
            "sent": selected, "delivered": 0 if lost else selected,
            "lost_transfers": selected if lost else 0, "pending": len(queue),
        })
    # The rank-based completion check also covers right-censored jobs.
    for job in jobs:
        deadline = supply[job.arrival] + job.rank
        end = bisect_left(supply, deadline, lo=job.arrival + 1) - 1
        observed = deliveries[job.identity] if job.identity < len(deliveries) else len(trace)
        require(end == observed, "FCFS completion window")
    waits = [end + 1 - job.arrival for end, job in zip(deliveries, jobs)]
    summary = {
        "policy": policy, "windows": len(trace), "demands": len(jobs),
        "delivered": len(deliveries), "old_pin_deliveries": obsolete,
        "pending": len(queue), "peak_pending": max(x["pending"] for x in trace),
        "attempts_issued": issued, "invalidated_attempts": invalid,
        "discarded_transfers": wasted, "discarded_response_bytes": wasted * COST,
        "sent_response_bytes": charged, "unused_response_bytes": len(trace)*BUDGET - charged,
        "max_completed_windows_inclusive": max(waits, default=None),
        "oldest_pending_windows_inclusive": len(trace)-queue[0].arrival if queue else None,
    }
    return summary, trace


def certify(trace, policy, sigma, rho, eta, frequency):
    """Check every contiguous interval, using exact integer or rational inputs."""
    require(policy in POLICIES and 1 <= len(trace) <= MAX_WINDOWS, "policy or horizon")
    _, reference = simulate([x["arrival_count"] for x in trace], [x["cutover"] for x in trace], policy)
    require(trace == reference, "trace or stated policy does not match")
    values = (sigma, rho, eta, frequency)
    require(all(type(x) in (int, Fraction) and x >= 0 for x in values)
            and frequency <= 1, "envelope parameters")
    late = policy == "reissue_late"
    if not late:
        eta = frequency = 0
    net_rate = SLOTS * (1 - frequency)
    upper = floor(sigma + SLOTS*eta + max(0, rho-net_rate) * len(trace))
    for i in range(len(trace)):
        arrivals = outages = 0
        for j in range(i, len(trace)):
            length = j + 1 - i
            arrivals += trace[j]["arrival_count"]
            outages += int(late and trace[j]["cutover"])
            require(arrivals <= sigma + rho*length, "arrival envelope exceeded")
            require(outages <= eta + frequency*length, "outage envelope exceeded")
    require(max(row["pending"] for row in trace) <= upper, "backlog certificate")
    # Queue rank is at most the certified pending bound plus the largest burst.
    # A job near the horizon may not have this many future windows to observe.
    largest_offer = max(row["arrival_count"] for row in trace)
    delay = None
    if net_rate and largest_offer:
        delay = ceil(Fraction(upper + largest_offer + SLOTS*eta, net_rate))
        for start in range(len(trace) - delay + 1):
            need = (trace[start-1]["pending"] if start else 0) + trace[start]["arrival_count"]
            done = sum(x["delivered"] for x in trace[start:start+delay])
            require(done >= need, "FCFS delay certificate")
    return {"peak_pending_upper_bound": upper, "inclusive_windows_if_available": delay}


def scenarios():
    periodic = [i % 4 == 1 for i in range(24)]
    for pattern, arrivals, changes, params in (
        ("two", [2]*24, periodic, (0, 2, Fraction(3,4), Fraction(1,4))),
        ("three", [3]*24, periodic, (0, 3, Fraction(3,4), Fraction(1,4))),
        ("four", [4]*24, periodic, (0, 4, Fraction(3,4), Fraction(1,4))),
        ("bursts", [6,0,2,0]*6, periodic, (4, 2, Fraction(3,4), Fraction(1,4))),
        ("every_window", [1]*24, [True]*24, (0, 1, 0, 1)),
    ):
        for policy in POLICIES:
            summary, trace = simulate(arrivals, changes, policy)
            yield {"pattern": pattern, **summary, **certify(trace, policy, *params)}


def report():
    return {
        "scope": "Finite deterministic model only. No observed transfer times or live service.",
        "cost_per_full_response": COST, "budget_per_window": BUDGET, "slots": SLOTS,
        "results": list(scenarios()),
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
