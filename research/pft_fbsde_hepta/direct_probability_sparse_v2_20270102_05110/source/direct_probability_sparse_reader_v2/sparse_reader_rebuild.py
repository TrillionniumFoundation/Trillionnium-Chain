"""Rebuild collision statistics, floor KKT and finite plan without producer code."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qcmp


def _sum(values, b):
    out = Fraction(0)
    for value in values:
        out = qadd(out, value, b)
    return out


def _lcm(a, c, b):
    x, y = a, c
    while y:
        _, remainder = b.divmod(x, y)
        x, y = y, remainder
    quotient, remainder = b.divmod(a, x)
    b.require(remainder == 0, "reader_lcm", "Qt", "exact gcd division")
    result = b.mul(quotient, c)
    b.require(result.bit_length() <= 8192, "reader_derived_bits", "Qt", "8192-bit artifact")
    return result


def _scaled(q, denominator, b):
    quotient, remainder = b.divmod(denominator, q.denominator)
    b.require(remainder == 0, "reader_target_divisibility", "Qt", "common denominator")
    value = b.mul(q.numerator, quotient)
    b.require(abs(value).bit_length() <= 8192,
              "reader_derived_bits", "Cq", "8192-bit artifact")
    return value


def _groups(rows, b):
    states, weights, counts, mapping, support = [], [], [], [], set()
    indices = {}
    for _, state, label, weight in rows:
        b.integer(weight, "raw_weight")
        if weight == 0:
            mapping.append(None)
            continue
        b.start("reader_state_lookup")
        index = indices.get(state)
        b.finish("reader_state_lookup", -1 if index is None else index)
        if index is None:
            b.require(len(states) < 16, "reader_state_count", "groups", "at most 16")
            index = len(states)
            indices[state] = index
            states.append(state)
            weights.append(0)
            counts.append({})
        if label not in support:
            b.require(len(support) < 32, "reader_active_count", "support", "at most 32")
            support.add(label)
        weights[index] = b.add(weights[index], weight)
        counts[index][label] = b.add(counts[index].get(label, 0), weight)
        mapping.append(index)
    total_weight = b.total(weights)
    b.require(total_weight > 0, "reader_zero_weight", "dataset", "positive global W")
    b.start("reader_support_sort")
    labels = tuple(sorted(support))
    b.finish("reader_support_sort", len(labels))
    rectangular = tuple(tuple(row.get(label, 0) for label in labels) for row in counts)
    return {"states": tuple(states), "weights": tuple(weights), "counts": rectangular,
            "raw_to_group": tuple(mapping), "labels": labels, "W": total_weight}


def _floor_kkt(counts, weight, delta, vocabulary, b):
    q = tuple(b.ratio(count, weight) for count in counts)
    free = [i for i, count in enumerate(counts) if count > 0]
    b.require(bool(free), "reader_positive_group", "KKT", "positive group weight")
    for _ in range(len(free) + 1):
        free_mass = qsub(Fraction(1),
                        qmul(Fraction(vocabulary - len(free)), delta, b), b)
        b.require(free_mass.numerator > 0, "reader_floor_mass", "KKT", "V*delta<1")
        multiplier = qdiv(_sum((q[i] for i in free), b), free_mass, b)
        threshold = qmul(delta, multiplier, b)
        kept = [i for i in free if qcmp(q[i], threshold, b) > 0]
        if len(kept) == len(free):
            break
        b.require(bool(kept), "reader_kkt_active_set", "KKT", "at least one free class")
        free = kept
    else:
        b.fail("reader_kkt_iterations", "KKT", "finite support elimination bound")
    free_set = set(free)
    optimum = tuple(qdiv(q[i], multiplier, b) if i in free_set else delta
                    for i in range(len(q)))
    full_mass = qadd(_sum(optimum, b),
                    qmul(Fraction(vocabulary - len(q)), delta, b), b)
    b.require(full_mass == 1, "reader_kkt_mass", "KKT", "full-V simplex")
    for probability, frequency in zip(optimum, q):
        b.require(qcmp(probability, delta, b) >= 0, "reader_kkt_floor", "KKT", "floor")
        slope = qdiv(frequency, probability, b)
        b.require(qcmp(slope, multiplier, b) <= 0,
                  "reader_kkt_dual", "KKT", "stationarity inequality")
        if qcmp(probability, delta, b) > 0:
            b.require(slope == multiplier, "reader_kkt_free", "KKT", "free stationarity")
    return optimum, multiplier


def _distance(left, right, b):
    return _sum((qmul(qsub(x, y, b), qsub(x, y, b), b)
                 for x, y in zip(left, right)), b)


def _span(rows, column, b):
    low = high = rows[0][column]
    for row in rows[1:]:
        if qcmp(row[column], low, b) < 0:
            low = row[column]
        if qcmp(row[column], high, b) > 0:
            high = row[column]
    return qsub(high, low, b)


def _finite_plan(task, groups, targets, beta, b):
    plan, delta, epsilon, v = task["plan"], task["delta"], task["epsilon"], task["V"]
    tau, tolerance = plan["tau"], plan["t"]
    b.require(qcmp(tau, Fraction(1, 2), b) <= 0 and
              qcmp(tau, qdiv(epsilon, Fraction(4), b), b) <= 0,
              "reader_plan_tau", "tau", "tau<=min(1/2,epsilon/4)")
    margin = qmul(tau, qsub(Fraction(1, v), delta, b), b)
    b.require(qcmp(tolerance, qdiv(margin, Fraction(2), b), b) <= 0 and
              qcmp(tolerance, qdiv(qmul(delta, epsilon, b), Fraction(2), b), b) <= 0,
              "reader_plan_t", "t", "positive-margin and risk plan")
    p = plan["readout_scale_bits"]
    exponents = delta.denominator.bit_length() - 1 + tau.denominator.bit_length() - 1
    b.require(p >= exponents, "reader_grid_alignment", "p", "delta/tau dyadic exponents")
    qb = b.mul(v, b.power_two(p))
    floor = qmul(Fraction(qb), delta, b)
    baseline = qmul(Fraction(qb), beta, b)
    b.require(floor.denominator == 1 and baseline.denominator == 1,
              "reader_grid_alignment", "QB", "floor and inactive baseline integral")
    b.require(qcmp(b.ratio(1, qb), qdiv(tolerance, Fraction(3), b), b) <= 0,
              "reader_plan_rounding", "QB", "1/QB<=t/3")
    planned_risk = qadd(qmul(Fraction(2), tau, b), qdiv(tolerance, delta, b), b)
    b.require(qcmp(planned_risk, epsilon, b) <= 0,
              "reader_plan_risk", "plan", "2tau+t/delta<=epsilon")
    qg = b.power_two(plan["gate_bits"])
    n = len(groups["states"])
    if n == 1:
        b.require(plan["k"] == 0 and plan["neumann_order"] == 0,
                  "reader_constant_plan", "N=1", "k=L=0")
        return {"QB": qb, "Qg": qg, "z0": baseline.numerator,
                "floor_numerator": floor.numerator, "scale": Fraction(1),
                "separation_squared": None, "margin": margin, "e_suff": Fraction(0),
                "planned_risk_upper": planned_risk}
    b.require(plan["k"] >= 1, "reader_separation_k", "N>1", "positive k")
    separation = None
    for i, left in enumerate(groups["states"]):
        for right in groups["states"][:i]:
            distance = _distance(left, right, b)
            b.require(distance.numerator > 0, "reader_distinct_states", "Delta2", "positive")
            if separation is None or qcmp(distance, separation, b) < 0:
                separation = distance
    scale = qdiv(Fraction(plan["k"]), separation, b)
    b.require(all(abs(q.numerator).bit_length() <= 8192 and
                  q.denominator.bit_length() <= 8192 for q in (scale, separation)),
              "reader_derived_bits", "geometry", "8192-bit artifact rationals")
    h = Fraction(0)
    for j in range(len(groups["labels"])):
        span = _span(targets, j, b)
        if qcmp(span, h, b) > 0:
            h = span
    tail = b.ratio(n - 1, b.power_two(plan["k"]))
    close_limit = qdiv(margin, qadd(qmul(Fraction(2), h, b), margin, b), b)
    b.require(qcmp(tail, Fraction(1, 7), b) <= 0 and qcmp(tail, close_limit, b) <= 0,
              "reader_near_identity_plan", "barM", "positive target margin")
    eta = qdiv(qmul(Fraction(2), tail, b), qadd(Fraction(1), tail, b), b)
    g0 = qsub(Fraction(1), eta, b)
    e_suff = qadd(b.ratio(n - 1, b.power_two(plan["exp_bits"])),
                 b.ratio(n, qg), b)
    bounds = (qdiv(g0, Fraction(2), b),
              qdiv(qmul(g0, tolerance, b), Fraction(6), b), Fraction(1, 12))
    b.require(all(qcmp(e_suff, bound, b) <= 0 for bound in bounds),
              "reader_gate_plan", "e_suff", "fixed sufficient source plan")
    power = 1
    for _ in range(plan["neumann_order"] + 1):
        power = b.mul(power, 3)
    b.require(qcmp(Fraction(power), qdiv(Fraction(3), tolerance, b), b) >= 0,
              "reader_neumann_order", "L", "3^(L+1)>=3/t")
    return {"QB": qb, "Qg": qg, "z0": baseline.numerator,
            "floor_numerator": floor.numerator, "scale": scale,
            "separation_squared": separation, "margin": margin, "e_suff": e_suff,
            "planned_risk_upper": planned_risk}


def rebuild_sources(parsed, b):
    task = parsed["task"]
    delta, v, tau = task["delta"], task["V"], task["plan"]["tau"]
    b.require(qcmp(qmul(Fraction(v), delta, b), Fraction(1), b) < 0,
              "reader_floor_domain", "delta", "0<V*delta<1")
    groups = _groups(parsed["rows"], b)
    c = len(groups["labels"])
    baseline = qadd(qmul(qsub(Fraction(1), tau, b), delta, b), qdiv(tau, Fraction(v), b), b)
    optima, targets, multipliers = [], [], []
    for row, weight in zip(groups["counts"], groups["weights"]):
        optimum, multiplier = _floor_kkt(row, weight, delta, v, b)
        target = tuple(qadd(qmul(qsub(Fraction(1), tau, b), p, b),
                            qdiv(tau, Fraction(v), b), b) for p in optimum)
        optima.append(optimum); targets.append(target); multipliers.append(multiplier)
    qt = 1
    for row in targets:
        for q in row:
            qt = _lcm(qt, q.denominator, b)
    if c < v:
        qt = _lcm(qt, baseline.denominator, b)
    cq = tuple(tuple(_scaled(q, qt, b) for q in row) for row in targets)
    inactive = _scaled(baseline, qt, b) if c < v else None
    finite = _finite_plan(task, groups, targets, baseline, b)
    return dict(groups, p_star=tuple(optima), targets=tuple(targets),
                multipliers=tuple(multipliers), beta=baseline, Qt=qt, Cq=cq,
                inactive_target_numerator=inactive, inactive_count=v-c, **finite)
