#!/usr/bin/env python3
"""Exact finite checks for a conditional renewal/resource bridge.

This is a finite mathematical experiment, not a PoN miner, network simulator,
native test, security qualifier, or implementation of an attack.  All rates and
laws below are explicitly hypothetical.  Output never grants native security.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction as F
from functools import lru_cache
import hashlib
from itertools import product
import json
from math import comb
from pathlib import Path
import time


def need(condition: bool, message: str) -> None:
    if not condition:
        raise ArithmeticError(message)


def wire(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if isinstance(value, dict):
        return {key: wire(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(item) for item in value]
    return value


@dataclass(frozen=True)
class Model:
    honest_probability: F
    credited_probability: F
    dead_slots: int
    pace_slots: int
    honest_exponential_base: F
    credit_exponential_base: F

    def validate(self) -> tuple[F, F]:
        p, q = self.honest_probability, self.credited_probability
        z, y = self.honest_exponential_base, self.credit_exponential_base
        need(type(p) is F and 0 < p <= 1, "honest probability")
        need(type(q) is F and 0 <= q <= 1, "credited probability")
        need(type(self.dead_slots) is int and self.dead_slots >= 0, "dead slots")
        need(type(self.pace_slots) is int and self.pace_slots > 0, "pace slots")
        need(type(z) is F and z > 1 and type(y) is F and y > 1, "bases")
        need((1-p)*z < 1, "geometric moment diverges")
        renewal = z ** (self.dead_slots-self.pace_slots) * p*z/(1-(1-p)*z)
        gamma = 1+q*(y-1)
        need(renewal <= 1, "renewal progress premise fails")
        need(gamma ** self.pace_slots <= y, "resource/progress rate premise fails")
        return renewal, gamma


def bound(model: Model, deficit: int) -> dict:
    """Conservative infinite-horizon bound, optimized over integer slot buffers.

    B = b * pace_slots and one credited unit per pacer. V_0=1 and resource
    burst=0 only in this declared model. No runtime input is read.
    """
    model.validate()
    need(type(deficit) is int and deficit > 0, "positive deficit required")
    z, y, a = (model.honest_exponential_base,
               model.credit_exponential_base, model.pace_slots)
    candidates = []
    # For b >= deficit-1 the resource term alone is >= 1, so no such later
    # integer can improve a clipped probability bound.
    for b in range(deficit):
        honest = z ** (-a*b)
        credited = y ** (-(deficit-b-1))
        candidates.append((min(F(1), honest+credited), b, honest, credited))
    total, b, honest, credited = min(candidates)
    return {"bound": total, "buffer_slots": a*b,
            "honest_tail": honest, "resource_tail": credited}


def outcomes(model: Model, timer: int, overlap: F):
    """Joint Bernoulli law; A is observed before the same-tick pacer event."""
    p, q = model.honest_probability, model.credited_probability
    if timer:
        return ((1-q, 0, 0, timer-1), (q, 1, 0, timer-1))
    return ((1-p-q+overlap, 0, 0, 0),
            (q-overlap, 1, 0, 0),
            (p-overlap, 0, 1, model.dead_slots),
            (overlap, 1, 1, model.dead_slots))


def worst_finite_crossing(model: Model, horizon: int, deficit: int) -> F:
    """Exact Bellman maximization over every adaptive coupling in its interval.

    Marginals are fixed by the declared model. Expectation is affine in the
    overlap, so an interval endpoint attains the maximum at each causal state.
    A before H counts crossings even if the same timestamp later earns H.
    """
    model.validate()
    overlaps = (max(F(0), model.honest_probability+model.credited_probability-1),
                min(model.honest_probability, model.credited_probability))

    @lru_cache(None)
    def value(remaining: int, timer: int, gap: int) -> F:
        if remaining == 0:
            return F(0)
        choices = []
        for overlap in overlaps if timer == 0 else (F(0),):
            total = F(0)
            for probability, credited, paced, next_timer in outcomes(model, timer, overlap):
                need(probability >= 0, "negative coupling mass")
                total += probability * (1 if credited >= gap else
                    value(remaining-1, next_timer, gap-credited+paced))
            choices.append(total)
        return max(choices)

    return value(horizon, model.dead_slots, deficit)


def fixed_finite_crossing(model: Model, horizon: int, deficit: int, overlap: F) -> F:
    """Independent forward propagation for one fixed coupling."""
    active, absorbed = {(model.dead_slots, 0): F(1)}, F(0)
    for _ in range(horizon):
        following = {}
        for (timer, net), mass in active.items():
            for probability, credited, paced, next_timer in outcomes(model, timer, overlap):
                portion = mass*probability
                if net+credited >= deficit:
                    absorbed += portion
                else:
                    state = (next_timer, net+credited-paced)
                    following[state] = following.get(state, F(0))+portion
        active = following
        need(absorbed+sum(active.values(), F(0)) == 1, "forward mass")
    return absorbed


def enumerate_small_policies(model: Model, horizon: int, deficit: int) -> tuple[F, int]:
    """Independent enumeration of every small deterministic Markov policy.

    Build its time/state roster first, enumerate all endpoint assignments, and
    propagate probabilities forward. This neither calls the Bellman recursion
    nor its outcome builder. Randomization cannot improve an affine objective.
    """
    p, q, ell = model.honest_probability, model.credited_probability, model.dead_slots
    overlaps = (max(F(0), p+q-1), min(p, q))

    def transitions(timer, overlap):
        if timer:
            return [(timer-1, 0, 0, 1-q), (timer-1, 1, 0, q)]
        table = {(0,0): 1-p-q+overlap, (1,0): q-overlap,
                 (0,1): p-overlap, (1,1): overlap}
        return [(ell if h else 0, a, h, chance)
                for (a,h), chance in table.items() if chance]

    states, reachable = [], {(ell, 0)}
    for tick in range(horizon):
        states.extend((tick, timer, net) for timer, net in sorted(reachable) if timer == 0)
        following = set()
        for timer, net in reachable:
            for overlap in overlaps:
                for next_timer, credited, paced, _ in transitions(timer, overlap):
                    if net+credited < deficit:
                        following.add((next_timer, net+credited-paced))
        reachable = following
    need(len(states) <= 16, "explicit policy enumeration bound")
    best, count = F(0), 0
    for assignment in product(overlaps, repeat=len(states)):
        policy = dict(zip(states, assignment))
        active, absorbed = {(ell,0): F(1)}, F(0)
        for tick in range(horizon):
            following = {}
            for (timer, net), mass in active.items():
                overlap = policy[(tick,timer,net)] if timer == 0 else F(0)
                for next_timer, credited, paced, chance in transitions(timer, overlap):
                    if net+credited >= deficit:
                        absorbed += mass*chance
                    else:
                        state = (next_timer, net+credited-paced)
                        following[state] = following.get(state,F(0))+mass*chance
            active = following
        need(absorbed+sum(active.values(),F(0)) == 1, "enumerated policy mass")
        best = max(best, absorbed)
        count += 1
    return best, count


def renewal_marginal_checks(model: Model, horizon: int) -> int:
    """Timer-state propagation vs a separate exact negative-binomial formula."""
    p, ell = model.honest_probability, model.dead_slots
    mass, count = {(ell, 0): F(1)}, 0
    for tick in range(1, horizon+1):
        following = {}
        for (timer, paced), probability in mass.items():
            rows = ((timer-1, paced, F(1)),) if timer else (
                (0, paced, 1-p), (ell, paced+1, p))
            for next_timer, next_paced, chance in rows:
                state = (next_timer, next_paced)
                following[state] = following.get(state, F(0))+probability*chance
        mass = following
        need(sum(mass.values(), F(0)) == 1, "renewal mass")
        for k in range(1, tick//(ell+1)+2):
            observed = sum((value for (_, n), value in mass.items() if n >= k), F(0))
            trials = tick-k*ell
            expected = (sum((F(comb(trials, j))*p**j*(1-p)**(trials-j)
                             for j in range(k, trials+1)), F(0))
                        if trials >= k else F(0))
            need(observed == expected, "renewal marginal differs from negative binomial")
            count += 1
    return count


def pathwise_cut_checks() -> dict:
    """Enumerate causal before/after cuts independently of probabilistic laws."""
    accepted = rejected = cuts = 0
    for ell in (0, 2, 4):
        a = ell+6
        for n in range(1, 6):
            for gaps in product((ell+1, ell+5, ell+9), repeat=n):
                times, total = [], 0
                for gap in gaps:
                    total += gap
                    times.append(total)
                for b in (0, a, 2*a):
                    if max(t-a*(k+1) for k, t in enumerate(times)) >= b:
                        rejected += 1
                        continue
                    accepted += 1
                    for tick in range(total+1):
                        for inclusive in (False, True):
                            # At a completion's physical timestamp the causal
                            # cut may still precede that event.
                            n_paced = sum(t < tick or (inclusive and t == tick) for t in times)
                            need(a*n_paced >= tick-b-a, "all-cut pacer bridge")
                            cuts += 1
    return {"accepted_finite_schedules": accepted, "outside_envelope_schedules": rejected,
            "checked_before_after_cuts": cuts,
            "scope": "through the last supplied completion only"}


def refusal_checks() -> list[str]:
    cases = [
        (Model(F(1,4), F(1,16), 2, 5, F(9,8), F(2)), "renewal progress premise fails"),
        (Model(F(1,4), F(1,16), 6, 12, F(9,8), F(2)), "resource/progress rate premise fails"),
        (Model(F(1,4), F(1,16), 2, 8, F(2), F(2)), "geometric moment diverges"),
    ]
    checked = []
    for model, expected in cases:
        try:
            model.validate()
        except ArithmeticError as error:
            need(str(error) == expected, "wrong refusal")
            checked.append(expected)
        else:
            raise ArithmeticError("invalid premise accepted")
    return checked


def continuous_calibration() -> dict:
    """Exact premise arithmetic plus high-precision displays of formula (14)."""
    x = F(9,25)
    exp_lower = 1+x+x*x/2+x*x*x/6
    need(exp_lower > F(10,7), "continuous moment premise")
    need(F(1,50) < F(1,2)*F(2,25), "continuous resource slack")
    rows = []
    with localcontext() as context:
        context.prec = 60
        theta, eta, nu = Decimal(2).ln(), Decimal(3)/100, Decimal(2)/25
        a = theta*nu
        for deficit in (6,32,64,96):
            coefficient = (-theta*Decimal(deficit)+theta).exp()
            buffer = max(Decimal(0),(eta/(a*coefficient)).ln()/(a+eta))
            honest, resource = (-eta*buffer).exp(), coefficient*(a*buffer).exp()
            rows.append({"deficit":deficit,"buffer_seconds":str(buffer),
                         "honest_tail":str(honest),"resource_tail":str(resource),
                         "sum":str(honest+resource)})
    return {"scope":"hypothetical parameters; decimal evaluation, not outward-rounded certification",
            "exp_9_over_25_cubic_lower_bound":exp_lower,
            "required_exp_lower_bound":F(10,7),"cases":rows}


def run() -> dict:
    started = time.perf_counter()
    rows, marginals = [], []
    for ell in (0, 2, 4):
        model = Model(F(1,4), F(1,16), ell, ell+6, F(9,8), F(2))
        renewal, gamma = model.validate()
        marginals.append({"dead_slots": ell, "cases": renewal_marginal_checks(model, 48)})
        for horizon in (8, 24, 48):
            for deficit in (2, 4, 8, 12):
                upper = bound(model, deficit)
                probability = worst_finite_crossing(model, horizon, deficit)
                low = fixed_finite_crossing(model, horizon, deficit, F(0))
                high = fixed_finite_crossing(model, horizon, deficit, model.credited_probability)
                need(probability >= max(low, high), "adaptive maximum below a fixed coupling")
                need(probability <= upper["bound"], "finite crossing exceeds all-time theorem")
                rows.append({"dead_slots": ell, "pace_slots": ell+6, "horizon": horizon,
                             "deficit": deficit, "renewal_exponential_factor": renewal,
                             "resource_exponential_factor_per_tick": gamma,
                             "worst_adaptive_coupling_probability": probability,
                             "fixed_minimum_overlap_probability": low,
                             "fixed_maximum_overlap_probability": high, **upper})
    schedules = pathwise_cut_checks()
    refusals = refusal_checks()
    policy_rows = []
    for ell,horizon,deficit in ((0,3,1),(0,3,2),(0,3,3),(2,5,2),(4,6,2)):
        model = Model(F(1,4),F(1,16),ell,ell+6,F(9,8),F(2))
        enumerated, count = enumerate_small_policies(model,horizon,deficit)
        computed = worst_finite_crossing(model,horizon,deficit)
        need(enumerated == computed, "Bellman differs from independent complete policy enumeration")
        policy_rows.append({"dead_slots":ell,"horizon":horizon,"deficit":deficit,
                            "enumerated_policies":count,"probability":enumerated})
    return wire({
        "schema": "trnm-conditional-pacer-resource-bridge-experiment-v1",
        "status": "EXACT_FINITE_ABSTRACT_CHECKS_PASS",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "elapsed_seconds": time.perf_counter()-started,
        "joint_cases": rows, "joint_case_count": len(rows),
        "independent_renewal_marginals": marginals,
        "pathwise_checks": schedules, "premise_refusals": refusals,
        "independent_complete_policy_enumeration":policy_rows,
        "continuous_calibration":continuous_calibration(),
        "qualification": "HOLD_NO_GO", "native_execution": False,
        "quantum_cost_model_calibrated": False, "physical_parameters_measured": False,
        "native_common_prefix_proved": False, "production_activation": False,
        "declared_honest_probability": F(1,4), "declared_credited_probability": F(1,16),
        "scope": "All adaptive couplings of stated Bernoulli marginals, finite horizons; theorem bound is conditional infinite-horizon mathematics only",
    })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(run(), sort_keys=True, indent=2)+"\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as target:
            target.write(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
