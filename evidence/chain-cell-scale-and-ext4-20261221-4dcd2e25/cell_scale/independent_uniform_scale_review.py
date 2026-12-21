#!/usr/bin/env python3
"""Read frozen inputs only; independent scalar/Fraction reconstruction.

No generator imports, RNG, NumPy, model, service, grant or network calls.
"""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import math
import platform
import sys

HERE = Path(__file__).resolve().parent
EXPECTED_RESULT = "4b419d732b576b6badde2e1cfba5970b7acca700109a0be85330ea8591c43201"
EXPECTED_PREREG = "b94f2fb0334177b9f82d683fb02d787f3aab587a8aa1c0133957d40320bd1ac2"
EXPECTED_GENERATOR = "f06de8e4e4d01ddc96d090e4ffecea206ec7131c7efda98e76317b7730a6f865"
F = Fraction
failures = []
largest_float_difference = 0.0
largest_normalized_difference = 0.0
largest_bound_excess = 0.0
continuous_exact_checks = 0
checks = 0


def require(condition, label):
    global checks
    checks += 1
    if not condition:
        failures.append(label)


def compare(got, saved, label, exact, tolerance):
    global largest_float_difference, largest_normalized_difference
    if exact:
        require(got == F(saved), label)
    else:
        difference = abs(got - float(saved))
        largest_float_difference = max(largest_float_difference, difference)
        largest_normalized_difference = max(largest_normalized_difference, difference / tolerance)
        require(math.isfinite(got) and math.isfinite(float(saved)) and difference <= tolerance, label)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def fdot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def chosen_scale(a, c, exact):
    zero, one = (F(0), F(1)) if exact else (0.0, 1.0)
    if c > zero:
        if a <= zero:
            return zero
        if a >= 2 * c:
            return one
        return a / (2 * c)
    return one if a - c > zero else zero


def is_positive_definite(h):
    # Exact Schur elimination, independent of the generator's Gram construction.
    a = [row[:] for row in h]
    while a:
        pivot = a[0][0]
        if pivot <= 0:
            return False
        a = [[a[i][j] - a[i][0] * a[0][j] / pivot
              for j in range(1, len(a))] for i in range(1, len(a))]
    return True


def exact_inputs(row):
    data = row["inputs"]
    h = [[F(v) for v in line] for line in data["h"]]
    b, w = [F(v) for v in data["b"]], [F(v) for v in data["w"]]
    parents = [[F(v) for v in line] for line in data["parents"]]
    updates = [[F(v) for v in line] for line in data["updates"]]
    n = len(w)
    label = (row["category"], row["case_id"])
    require(len(parents) == len(updates) == n, (label, "one update per block"))
    require(all(len(line) == n for line in h + parents + updates), (label, "dimensions"))
    require(all(h[i][j] == h[j][i] for i in range(n) for j in range(n)), (label, "symmetric Hessian"))
    require(all(not u[j] for i, u in enumerate(updates) for j in range(n) if j != i), (label, "disjoint supports"))
    if row["category"] == "convex_quadratic":
        require(is_positive_definite(h), (label, "positive definiteness"))
    if row["category"] == "indefinite_quadratic":
        require(any(h[i][i] > 0 for i in range(n)) and any(h[i][i] < 0 for i in range(n)), (label, "positive and negative Rayleigh quotients"))

    def delta(x, u):
        gradient = [b[i] + dot(h[i], x) for i in range(n)]
        return -dot(gradient, u) - dot(u, [dot(line, u) for line in h]) / 2

    total = [sum(u[j] for u in updates) for j in range(n)]
    old = [delta(v, u) for v, u in zip(parents, updates)]
    lengths = [abs(u[i]) for i, u in enumerate(updates)]
    matrix = [[abs(v) for v in line] for line in h]
    stale = sum(lengths[i] * sum(matrix[i][j] * abs(w[j] - parents[i][j]) for j in range(n)) for i in range(n))
    interaction = sum(matrix[i][j] * lengths[i] * lengths[j] for i in range(n) for j in range(i + 1, n))
    kappas = {"general": [-matrix[i][i] * lengths[i] ** 2 for i in range(n)],
              "directional": [dot(u, [dot(line, u) for line in h]) for u in updates]}
    gradient = [b[i] + dot(h[i], w) for i in range(n)]
    linear = -dot(gradient, total)
    quadratic = dot(total, [dot(line, total) for line in h]) / 2
    gain = lambda t: linear * t - quadratic * t * t
    return old, stale, interaction, kappas, gain, (linear, quadratic), None


def norm2x2(block):
    # Largest eigenvalue of B^T B, avoiding NumPy's SVD implementation.
    a, b = block[0]
    c, d = block[1]
    xx, yy, xy = a * a + c * c, b * b + d * d, a * b + c * d
    return math.sqrt(max(0.0, (xx + yy + math.hypot(xx - yy, 2 * xy)) / 2))


def logcosh(x):
    z = abs(x)
    return z + math.log1p(math.exp(-2 * z)) - math.log(2)


def nonlinear_inputs(row):
    data = row["inputs"]
    a, b, c, coeff = (data[k] for k in ("a", "b", "c", "coeff"))
    w, parents, updates = (data[k] for k in ("w", "parents", "updates"))
    n, q = 8, 4
    label = (row["category"], row["case_id"])
    require(len(w) == n and len(parents) == len(updates) == q, (label, "dimensions"))
    require(len(a) == len(b) == 10 and len(c) == len(coeff) == 6, (label, "model dimensions"))
    require(all(len(line) == n for line in a + c + parents + updates), (label, "vector dimensions"))
    require(all(u[j] == 0 for i, u in enumerate(updates) for j in range(n) if j // 2 != i), (label, "disjoint supports"))
    h = [[math.fsum(line[i] * line[j] for line in a) + (0.05 if i == j else 0.0)
          for j in range(n)] for i in range(n)]
    block_norm = lambda x, i: math.hypot(x[2 * i], x[2 * i + 1])
    matrix = [[norm2x2([[h[2 * i + k][2 * j + l] for l in range(2)] for k in range(2)])
               + math.fsum(abs(v) * block_norm(line, i) * block_norm(line, j) for v, line in zip(coeff, c))
               for j in range(q)] for i in range(q)]

    def delta(x, u):
        # Difference algebra avoids subtracting two complete least-squares losses.
        residual = [fdot(line, x) - target for line, target in zip(a, b)]
        au = [fdot(line, u) for line in a]
        terms = [-fdot(residual, au), -0.5 * fdot(au, au), -0.05 * fdot(x, u), -0.025 * fdot(u, u)]
        terms += [v * (logcosh(fdot(line, x)) - logcosh(fdot(line, x) + fdot(line, u)))
                  for v, line in zip(coeff, c)]
        return math.fsum(terms)

    total = [math.fsum(u[j] for u in updates) for j in range(n)]
    old = [delta(v, u) for v, u in zip(parents, updates)]
    lengths = [block_norm(u, i) for i, u in enumerate(updates)]
    stale = math.fsum(lengths[i] * math.fsum(matrix[i][j] * math.hypot(w[2 * j] - parents[i][2 * j], w[2 * j + 1] - parents[i][2 * j + 1]) for j in range(q)) for i in range(q))
    interaction = math.fsum(matrix[i][j] * lengths[i] * lengths[j] for i in range(q) for j in range(i + 1, q))
    directional = [math.fsum([math.fsum(fdot(line, u) ** 2 for line in a), 0.05 * fdot(u, u)]
                             + [v * fdot(line, u) ** 2 for v, line in zip(coeff, c) if v < 0]) for u in updates]
    kappas = {"general": [-matrix[i][i] * lengths[i] ** 2 for i in range(q)], "directional": directional}
    gain = lambda t: delta(w, [t * v for v in total])
    return old, stale, interaction, kappas, gain, None, matrix


def inspect(row, exact):
    global continuous_exact_checks, largest_bound_excess
    label = (row["category"], row["case_id"])
    old, stale, interaction, kappas, gain, polynomial, matrix = exact_inputs(row) if exact else nonlinear_inputs(row)
    number = F if exact else float
    total_old = sum(old) if exact else math.fsum(old)
    reference = row["constants"]
    scale_tol = 2e-11
    tolerance = 0 if exact else 2e-11 * (1 + abs(total_old) + stale + interaction + sum(abs(v) for values in kappas.values() for v in values))
    for index, value in enumerate(old):
        compare(value, reference["old_gains"][index], (label, "old gain", index), exact, tolerance)
    compare(stale, reference["stale"], (label, "stale"), exact, tolerance)
    compare(interaction, reference["interaction"], (label, "interaction"), exact, tolerance)
    if matrix is not None:
        for i, line in enumerate(matrix):
            for j, value in enumerate(line):
                compare(value, reference["hessian_block_bounds"][i][j], (label, "Hessian bound", i, j), False, tolerance)
    full = total_old - stale - interaction
    arms = {"full": {"scale": number(1), "bound": full, "gain": gain(number(1))}}
    formulas = {}
    for name, values in kappas.items():
        for i, value in enumerate(values):
            compare(value, reference["kappas"][name][i], (label, name, "kappa", i), exact, tolerance)
        k = sum(values) if exact else math.fsum(values)
        a, c = total_old - stale + k / 2, interaction + k / 2
        formulas[name] = (a, c, k)
        for key, value in zip(("a", "c", "kappa_sum"), (a, c, k)):
            compare(value, row["formulas"][name][key], (label, name, key), exact, tolerance)
        t = chosen_scale(a, c, exact)
        bound = a * t - c * t * t
        arms[name] = {"scale": t, "bound": bound, "gain": gain(t)}
        require(bound + tolerance >= max(full, 0), (label, name, "max dominates endpoints"))
        require(abs((a - c) - full) <= tolerance, (label, name, "endpoint equality"))
        if exact:
            linear, quadratic = polynomial
            # D(t)-Q(t)=t[(linear-a)+(c-quadratic)t].
            require(linear - a >= 0 and linear - a + c - quadratic >= 0, (label, name, "entire [0,1] certificate"))
            continuous_exact_checks += 1
    for i in range(len(old)):
        require(kappas["directional"][i] + tolerance >= kappas["general"][i], (label, "curvature refinement", i))
    require(arms["directional"]["bound"] + tolerance >= arms["general"]["bound"], (label, "max curvature monotonicity"))
    eta = number(0) if exact else 1e-9
    for name, arm in arms.items():
        saved = row["arms"][name]
        compare(arm["scale"], saved["scale"], (label, name, "selected scale"), exact, scale_tol)
        eps = 0 if exact else 2e-11 * (1 + abs(arm["gain"]) + abs(arm["bound"]) + abs(total_old) + stale + interaction + (abs(formulas[name][2]) if name != "full" else 0))
        compare(arm["bound"], saved["bound"], (label, name, "selected bound"), exact, eps)
        compare(arm["gain"], saved["gain"], (label, name, "selected gain"), exact, eps)
        largest_bound_excess = max(largest_bound_excess, float(arm["bound"] - arm["gain"]))
        require(arm["bound"] - arm["gain"] <= eps, (label, name, "selected guarantee"))
        arm["accepted"] = arm["bound"] > eta
        require(arm["accepted"] == saved["accepted"], (label, name, "acceptance"))
        require(not arm["accepted"] or arm["gain"] > 0, (label, name, "accepted positive gain"))
    target_grid = sorted(set([number(v) for v in ("0", "1/8", "1/4", "1/2", "3/4", "1")] if exact else [0.0, 0.125, 0.25, 0.5, 0.75, 1.0]) | {arms["general"]["scale"], arms["directional"]["scale"]})
    require(len(target_grid) == len(row["grid"]), (label, "grid count"))
    for t, saved in zip(target_grid, row["grid"]):
        compare(t, saved["scale"], (label, "grid scale"), exact, scale_tol)
        actual = gain(t)
        for name, (a, c, k) in formulas.items():
            bound = a * t - c * t * t
            eps = 0 if exact else 2e-11 * (1 + abs(actual) + abs(bound) + abs(total_old) + stale + interaction + abs(k))
            compare(actual, saved["gain"], (label, "grid actual", str(t)), exact, eps)
            compare(bound, saved["bounds"][name], (label, name, "grid bound", str(t)), exact, eps)
            require(bound - actual <= eps, (label, name, "grid guarantee", str(t)))
            require(bound <= arms[name]["bound"] + eps, (label, name, "grid below maximum", str(t)))
    require(row["failures"] == [], (label, "original failure list"))
    return {"category": row["category"], "case_id": row["case_id"], "arms": arms}


def aggregate(rows):
    result = {"cases": len(rows), "failures": 0}
    for name in ("full", "general", "directional"):
        selected = [r for r in rows if r["arms"][name]["accepted"]]
        arms = [r["arms"][name] for r in selected]
        result[name] = {
            "accepted": len(selected),
            "accepted_nonpositive_gain": sum(a["gain"] <= 0 for a in arms),
            "newly_accepted_relative_full": sum(not r["arms"]["full"]["accepted"] for r in selected),
            "interior_scale_accepted": sum(0 < a["scale"] < 1 for a in arms),
            "actual_gain_less_than_full_among_accepted": sum(r["arms"][name]["gain"] < r["arms"]["full"]["gain"] for r in selected),
            "actual_gain_greater_than_full_among_accepted": sum(r["arms"][name]["gain"] > r["arms"]["full"]["gain"] for r in selected),
            "sum_actual_gain_accepted_descriptive": float(sum(a["gain"] for a in arms)),
        }
    return result


def serializable(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {k: serializable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(v) for v in value]
    return value


def main():
    raw = (HERE / "uniform_scale_result.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == EXPECTED_RESULT, "frozen result digest")
    source = json.loads(raw)
    require(source["source_sha256"] == EXPECTED_GENERATOR, "generator identity")
    require(source["preregister_sha256"] == EXPECTED_PREREG, "preregister identity")
    require(hashlib.sha256((HERE / "preregister.json").read_bytes()).hexdigest() == EXPECTED_PREREG, "preregister actual bytes")
    all_rows = source["fixtures"] + source["exact_cases"] + source["nonlinear_cases"]
    require(len(all_rows) == 387, "all 387 cases retained")
    require(len({(r["category"], r["case_id"]) for r in all_rows}) == 387, "unique case identities")
    rebuilt = [inspect(row, row["category"] != "signed_logcosh") for row in all_rows]
    for name, expected in (("analytic_interaction", (F(1, 3), F(1))), ("analytic_stale", (F(0), F(0))), ("analytic_negative_curvature", (F(1), F(1, 2)))):
        arm = next(r for r in rebuilt if r["category"] == name)["arms"]["directional"]
        require((arm["scale"], arm["bound"], arm["gain"]) == (expected[0], expected[1], expected[1]), (name, "analytic fixture identity"))
    summaries = {}
    for category in ("convex_quadratic", "indefinite_quadratic", "signed_logcosh"):
        rows = [row for row in rebuilt if row["category"] == category]
        require(len(rows) == 128 and {r["case_id"] for r in rows} == set(range(128)), (category, "complete case IDs"))
        current = aggregate(rows)
        original = source["summaries"][category]
        for name in ("full", "general", "directional"):
            for key, value in current[name].items():
                old = original[name][key]
                if isinstance(value, int):
                    require(value == old, (category, name, key))
                else:
                    compare(value, old, (category, name, key), False, 2e-11 * (1 + abs(value)))
        summaries[category] = current
    require(source["violations"] == 0, "original total violations")
    report = {
        "schema": "cell-uniform-scale-independent-review-v1",
        "result_sha256": EXPECTED_RESULT,
        "reviewer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "preregister_sha256": EXPECTED_PREREG,
        "generator_sha256": EXPECTED_GENERATOR,
        "independence": "Saved input reconstruction only; no imports of generator, no RNG and no NumPy. Quadratic gain uses gradient identity, selector uses derivative cases; nonlinear gain uses differences, block norms use 2x2 closed form.",
        "counts": {"analytic": 3, "convex_quadratic": 128, "indefinite_quadratic": 128, "signed_logcosh": 128},
        "checks": checks,
        "continuous_exact_polynomial_checks": continuous_exact_checks,
        "largest_float_absolute_difference": largest_float_difference,
        "largest_difference_fraction_of_tolerance": largest_normalized_difference,
        "largest_bound_excess": largest_bound_excess,
        "summaries": summaries,
        "failures": failures,
        "recomputed_cases": rebuilt,
        "environment": {"python": sys.version, "platform": platform.platform(), "device": "local CPU"},
        "scope": "Finite synthetic diagnostics. No true-model qualification, coverage simulation or outward-rounded interval certificate. Continuous exact polynomial check applies to these saved quadratics only.",
    }
    out = HERE / "independent_uniform_scale_result.json"
    out.write_text(json.dumps(serializable(report), ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: report[k] for k in ("counts", "checks", "continuous_exact_polynomial_checks", "largest_float_absolute_difference", "largest_difference_fraction_of_tolerance", "largest_bound_excess", "summaries", "failures")}, ensure_ascii=False))
    print(json.dumps({"output": str(out), "bytes": out.stat().st_size, "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
