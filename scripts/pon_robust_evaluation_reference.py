"""Exact finite arithmetic for an abstract bounded-score contamination model.

No repository code, nodes, network, attack fixtures or model execution. The
conditional observation bound is assumed, never estimated by this program.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

def qtext(x):
    return str(x.numerator) + "/" + str(x.denominator)

def crossing_dp(horizon, epsilon, stake, alpha, corrected):
    # Null honest score is symmetric +/-1; contaminating score is +1.
    # This is one explicit extremal-null distribution, not a network model.
    plus_probability = (1 + epsilon) / 2
    center = epsilon if corrected else F(0)
    scale = 1 + epsilon if corrected else F(1)
    plus_factor = 1 + stake * (1 - center) / scale
    minus_factor = 1 + stake * (-1 - center) / scale
    if not (F(0) < plus_factor and F(0) < minus_factor):
        raise ArithmeticError("strictly positive finite-example factors required")
    expected_factor = plus_probability * plus_factor + (1 - plus_probability) * minus_factor
    if corrected and expected_factor != 1:
        raise ArithmeticError("boundary null must have unit expected factor")
    threshold = 1 / alpha
    live = {0: F(1)}
    crossed = F(0)
    mass_checks = 0
    plus_powers = [F(1)]
    minus_powers = [F(1)]
    for i in range(1, horizon + 1):
        plus_powers.append(plus_powers[-1] * plus_factor)
        minus_powers.append(minus_powers[-1] * minus_factor)
        following = {}
        for heads, probability in live.items():
            for outcome, probability_of_outcome in ((1, plus_probability), (0, 1 - plus_probability)):
                k = heads + outcome
                new_probability = probability * probability_of_outcome
                wealth = plus_powers[k] * minus_powers[i - k]
                if wealth >= threshold:
                    crossed += new_probability
                else:
                    following[k] = following.get(k, F(0)) + new_probability
        live = following
        if crossed + sum(live.values(), F(0)) != 1:
            raise ArithmeticError("exact probability mass not conserved")
        mass_checks += 1
    if corrected and crossed > alpha:
        raise ArithmeticError("conditional finite arithmetic exceeded stated bound")
    return {"horizon": horizon, "epsilon": qtext(epsilon), "stake": qtext(stake),
            "alpha": qtext(alpha), "corrected": corrected,
            "observed_plus_probability": qtext(plus_probability),
            "plus_factor": qtext(plus_factor), "minus_factor": qtext(minus_factor),
            "expected_null_factor": qtext(expected_factor),
            "crossing_probability": qtext(crossed), "crossing_decimal": float(crossed),
            "exceeds_alpha": crossed > alpha, "exact_mass_checks": mass_checks}

def main():
    rows = [crossing_dp(h, e, stake, F(1, 20), corrected)
            for e in (F(0), F(1, 10), F(1, 4))
            for stake in (F(1, 4), F(1, 2))
            for h in (8, 24, 64, 128)
            for corrected in (True, False)]
    indistinguishable = []
    for e in (F(1, 10), F(1, 4)):
        null_plus = (1 - e) * F(1, 2) + e
        positive_honest_plus = (1 + e) / 2
        if null_plus != positive_honest_plus:
            raise ArithmeticError("abstract observation laws must match")
        indistinguishable.append({"epsilon_in_null_world": qtext(e),
            "honest_null_mean": "0/1", "all_honest_alternative_mean": qtext(e),
            "shared_observed_plus_probability": qtext(null_plus),
            "equal_independent_sequence_laws": True})
    result = {"schema": "trnm.abstract.bounded-observation-risk.v1",
        "status": "EXACT_FINITE_ARITHMETIC_PASS_CONDITIONAL_MODEL_ONLY",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "rows": rows, "identifiability_examples": indistinguishable,
        "epsilon_calibrated_from_real_network": False,
        "repository_or_model_executed": False,
        "project_evaluation_or_security_qualified": False,
        "conditional_bound": "E[(1+lambda*(Y-epsilon)/(1+epsilon))|F_previous] <= 1",
        "correction_required_by_assumed_model": True}
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
