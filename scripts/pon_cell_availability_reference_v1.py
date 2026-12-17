#!/usr/bin/env python3
"""Exact availability under explicit, unverified failure-domain assumptions.

No peers are contacted and no custody, consensus or model quality is qualified.
Domain labels do not establish independence. Sampling assumes a fixed missing
set chosen before unbiased sampling without replacement at one instant.
"""
from __future__ import annotations
import hashlib
import itertools
import json
import math
from fractions import Fraction


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def miss_probability(chunks: int, withheld: int, samples: int) -> Fraction:
    require(all(type(v) is int for v in (chunks, withheld, samples)), "integer counts required")
    require(chunks > 0 and 0 <= withheld <= chunks and 0 <= samples <= chunks, "invalid count")
    if samples > chunks - withheld:
        return Fraction(0)
    return Fraction(math.comb(chunks - withheld, samples), math.comb(chunks, samples))


def samples_for_detection(chunks: int, withheld: int, confidence: Fraction) -> int:
    require(type(confidence) is Fraction and 0 < confidence <= 1, "probability required")
    require(type(chunks) is int and type(withheld) is int and 0 < withheld <= chunks, "nonempty missing set required")
    lo, hi = 0, chunks
    while lo < hi:
        mid = (lo + hi) // 2
        if 1 - miss_probability(chunks, withheld, mid) >= confidence:
            hi = mid
        else:
            lo = mid + 1
    return lo


def stripe_availability(domain_shards: tuple[int, ...], online: Fraction, needed: int) -> Fraction:
    """Independent domains; all shards within a domain fail together."""
    require(type(online) is Fraction and 0 <= online <= 1, "probability required")
    require(bool(domain_shards) and all(type(n) is int and n > 0 for n in domain_shards), "positive domains required")
    require(type(needed) is int and 0 < needed <= sum(domain_shards), "invalid threshold")
    distribution = {0: Fraction(1)}
    for count in domain_shards:
        successor: dict[int, Fraction] = {}
        for available, probability in distribution.items():
            successor[available] = successor.get(available, Fraction(0)) + probability * (1 - online)
            successor[available + count] = successor.get(available + count, Fraction(0)) + probability * online
        distribution = successor
    require(sum(distribution.values()) == 1, "mass not conserved")
    return sum((p for n, p in distribution.items() if n >= needed), Fraction(0))


def release_availability(stripes: tuple[tuple[int, ...], ...], online: Fraction, needed: int) -> Fraction:
    """Enumerate shared outages; repeated domain IDs denote correlated shards."""
    require(type(needed) is int and bool(stripes) and all(len(row) >= needed > 0 for row in stripes), "invalid stripes")
    require(type(online) is Fraction and 0 <= online <= 1, "probability required")
    require(all(type(d) is int and d >= 0 for row in stripes for d in row), "nonnegative domain IDs required")
    domains = tuple(sorted({d for row in stripes for d in row}))
    require(len(domains) <= 16, "reference limited to 16 domains")
    result = Fraction(0)
    for bits in itertools.product((False, True), repeat=len(domains)):
        state = dict(zip(domains, bits))
        if all(sum(state[d] for d in row) >= needed for row in stripes):
            count = sum(bits)
            result += online**count * (1 - online)**(len(domains) - count)
    return result


def encoded(value: Fraction) -> dict:
    return {"numerator": value.numerator, "denominator": value.denominator, "decimal": float(value)}


def audit() -> dict:
    sampling_checks = 0
    for chunks in range(1, 9):
        for withheld in range(chunks + 1):
            missing = set(range(withheld))
            for samples in range(chunks + 1):
                choices = tuple(itertools.combinations(range(chunks), samples))
                misses = sum(not missing.intersection(choice) for choice in choices)
                require(miss_probability(chunks, withheld, samples) == Fraction(misses, len(choices)), "sampling disagreement")
                sampling_checks += 1
    online = Fraction(19, 20)
    placements = ((1, 1, 1, 1, 1, 1), (2, 2, 2), (3, 3), (6,))
    placement_rows = []
    for counts in placements:
        ids = tuple(d for d, count in enumerate(counts) for _ in range(count))
        probability = stripe_availability(counts, online, 4)
        require(probability == release_availability((ids,), online, 4), "domain enumeration disagreement")
        placement_rows.append({"shards_per_domain": counts, "complete_4_of_6": encoded(probability)})
    disjoint = release_availability((tuple(range(6)), tuple(range(6, 12))), online, 4)
    shared = release_availability((tuple(range(6)), tuple(range(6))), online, 4)
    single = stripe_availability(placements[0], online, 4)
    require(disjoint == single**2 and shared == single, "shared-fate disagreement")
    sampling = []
    for withheld in (1, 4, 41, 410):
        for confidence in (Fraction(99, 100), Fraction(999, 1000)):
            samples = samples_for_detection(4096, withheld, confidence)
            require(1 - miss_probability(4096, withheld, samples) >= confidence, "detection shortfall")
            require(samples == 0 or 1 - miss_probability(4096, withheld, samples - 1) < confidence, "not minimal")
            sampling.append({"chunks": 4096, "withheld": withheld, "confidence": encoded(confidence), "minimum_distinct_samples": samples})
    stable = {
        "schema": "trnm-cell-availability-conditional-reference-v1",
        "assumptions": ["independent domain Bernoulli states with p=19/20", "perfect reads from online domains", "static placement and any four of six valid shards suffice", "fixed missing set before unbiased distinct sampling", "one observation instant, no lifetime or repair guarantee"],
        "sampling_exact_checks": sampling_checks,
        "domain_dynamic_program_vs_enumeration_checks": len(placements),
        "placements": placement_rows,
        "two_stripe_shared_domains": encoded(shared),
        "two_stripe_disjoint_domains": encoded(disjoint),
        "hundred_stripes_disjoint_domains": encoded(single**100),
        "sampling": sampling,
        "qualification": {"independence_measured": False, "network_executed": False, "long_term_availability": False, "model_quality": False, "production_activation": False},
    }
    payload = json.dumps(stable, sort_keys=True, separators=(",", ":")).encode()
    return {"stable": stable, "stable_sha256": hashlib.sha256(payload).hexdigest()}


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))
