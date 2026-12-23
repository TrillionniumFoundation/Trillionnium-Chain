import argparse
import csv
import datetime
import decimal
import gzip
import hashlib
import io
import json
import math
import os
import platform
import random
import statistics
import time
import zipfile
from pathlib import Path


CONFIG = {
    "schema": "synthetic-joint-control-v1",
    "experiment": "one_stage_symmetric_four_atom_control",
    "eta": 1.0,
    "stop_value": -0.2,
    "q_grid_denominator": 40,
    "sample_sizes": [8, 32, 128, 512],
    "replications": 2048,
    "master_seed": 20261223,
    "replicate_seed_stride": 104729,
    "dataset_seed_stride": 10000,
    "numerical_seed": 1247993,
    "decimal_precision": 100,
    "initial_context_distribution": "uniform_on_frozen_41_point_q_grid",
    "tie_break": "STOP",
    "selection_inputs": ["training_counts", "known_atom_support", "eta", "stop_value"],
    "evaluation": "exact_true_distribution_after_policy_selection",
    "dependencies": "Python standard library only",
    "is_real_multimodal_training": False,
}
METHODS = ("oracle_joint", "empirical_joint", "marginal_product", "risk_neutral")
ATOM_SUMS = (-1.0, 0.0, 0.0, 1.0)
Z95 = 1.959963984540054
SCIENTIFIC_OUTPUTS = (
    "config.json", "seeds.json", "training_counts.csv.gz", "context_metrics.json",
    "root_distributions.json", "root_distributions.json.gz", "results_summary.json",
    "numerical_validation.json", "run_manifest.json", "experiment_bundle.zip",
)


def stable_logsumexp(log_terms):
    terms = tuple(log_terms)
    if not terms or any(math.isnan(value) for value in terms):
        raise ValueError("logsumexp requires a nonempty list without NaN")
    maximum = max(terms)
    if math.isinf(maximum):
        return maximum
    maximum_index = terms.index(maximum)
    tail = math.fsum(
        math.exp(value - maximum)
        for index, value in enumerate(terms)
        if index != maximum_index
    )
    return maximum + math.log1p(tail)


def entropic_ce(values, probabilities, eta=1.0):
    if len(values) != len(probabilities) or eta <= 0.0:
        raise ValueError("invalid entropic CE arguments")
    if any(weight < 0.0 or not math.isfinite(weight) for weight in probabilities):
        raise ValueError("invalid probability")
    total_weight = math.fsum(probabilities)
    if total_weight <= 0.0:
        raise ValueError("probabilities have no positive mass")
    log_terms = [
        math.log(weight / total_weight) - eta * value
        for value, weight in zip(values, probabilities)
        if weight > 0.0
    ]
    return -stable_logsumexp(log_terms) / eta


def policies_from_training_counts(counts, eta, stop_value):
    sample_size = sum(counts)
    if sample_size <= 0 or any(type(count) is not int or count < 0 for count in counts):
        raise ValueError("invalid four-atom training counts")
    probabilities = tuple(count / sample_size for count in counts)
    reward_positive = (counts[2] + counts[3]) / sample_size
    next_value_positive = (counts[1] + counts[3]) / sample_size
    joint_score = entropic_ce(ATOM_SUMS, probabilities, eta)
    product_score = entropic_ce(
        (-0.5, 0.5), (1.0 - reward_positive, reward_positive), eta
    ) + entropic_ce(
        (-0.5, 0.5), (1.0 - next_value_positive, next_value_positive), eta
    )
    mean_score = (counts[3] - counts[0]) / sample_size
    scores = {
        "empirical_joint": joint_score,
        "marginal_product": product_score,
        "risk_neutral": mean_score,
    }
    return {method: (score > stop_value, score) for method, score in scores.items()}


def sample_training_counts(correlation_probability, sample_size, dataset_seed):
    generator = random.Random(dataset_seed)
    lower_cut = correlation_probability / 2.0
    upper_cut = 1.0 - lower_cut
    counts = [0, 0, 0, 0]
    for _ in range(sample_size):
        draw = generator.random()
        if draw < lower_cut:
            counts[0] += 1
        elif draw < 0.5:
            counts[1] += 1
        elif draw < upper_cut:
            counts[2] += 1
        else:
            counts[3] += 1
    return counts


def distribution_summary(values):
    ordered = sorted(values)
    count = len(ordered)
    mean_value = statistics.fmean(ordered)
    standard_deviation = statistics.stdev(ordered) if count > 1 else 0.0
    standard_error = standard_deviation / math.sqrt(count)

    def quantile(probability):
        position = probability * (count - 1)
        lower_index = int(position)
        fraction = position - lower_index
        return ordered[lower_index] * (1.0 - fraction) + ordered[
            min(lower_index + 1, count - 1)
        ] * fraction

    return {
        "count": count,
        "mean": mean_value,
        "standard_deviation": standard_deviation,
        "standard_error": standard_error,
        "mean_normal_mc_ci95": [
            mean_value - Z95 * standard_error,
            mean_value + Z95 * standard_error,
        ],
        "minimum": ordered[0],
        "p05": quantile(0.05),
        "median": quantile(0.5),
        "p95": quantile(0.95),
        "maximum": ordered[-1],
    }


def wilson_interval(success_count, trial_count):
    proportion = success_count / trial_count
    denominator = 1.0 + Z95 * Z95 / trial_count
    center = (proportion + Z95 * Z95 / (2.0 * trial_count)) / denominator
    radius = Z95 * math.sqrt(
        proportion * (1.0 - proportion) / trial_count
        + Z95 * Z95 / (4.0 * trial_count * trial_count)
    ) / denominator
    return [max(0.0, center - radius), min(1.0, center + radius)]


def numerical_validation():
    test_vectors = {
        "equal_zero": [0.0, 0.0],
        "large_positive": [1000.0, 1001.0, 999.0],
        "large_negative": [-1000.0, -1001.0, -1002.0],
        "million_scale": [1000000.0, 999999.0],
        "small_tail_preserved": [0.0, -40.0],
        "underflow_tail": [0.0, -1000.0],
        "nearly_equal": [-1e-12, 0.0, 1e-12],
        "tiny_mass": [math.log(1e-300), -1000.0],
        "zero_mass": [-math.inf, -3.0, -math.inf],
    }
    cases = []
    with decimal.localcontext() as context:
        context.prec = CONFIG["decimal_precision"]
        for name, values in test_vectors.items():
            exact_inputs = [decimal.Decimal.from_float(value) for value in values]
            maximum = max(exact_inputs)
            reference = maximum + sum(
                (value - maximum).exp() for value in exact_inputs
            ).ln()
            observed = stable_logsumexp(values)
            absolute_error = abs(decimal.Decimal.from_float(observed) - reference)
            tolerance = max(2e-14, 4.0 * math.ulp(observed))
            passed = absolute_error <= decimal.Decimal.from_float(tolerance)
            cases.append({
                "case": name,
                "observed": observed,
                "decimal_reference": str(reference),
                "absolute_error": str(absolute_error),
                "tolerance": tolerance,
                "passed": passed,
            })
        analytic_errors = []
        for context_index in range(CONFIG["q_grid_denominator"] + 1):
            exact_q = decimal.Decimal(context_index) / CONFIG["q_grid_denominator"]
            exact_one = decimal.Decimal(1)
            exact_gain = (exact_one.exp() + (-exact_one).exp()) / 2 - 1
            reference = -(1 + exact_q * exact_gain).ln()
            observed = -math.log1p(float(exact_q) * (math.cosh(1.0) - 1.0))
            analytic_errors.append(float(abs(decimal.Decimal.from_float(observed) - reference)))
    generator = random.Random(CONFIG["numerical_seed"])
    maximum_gradient_error = 0.0
    maximum_lipschitz_excess = 0.0
    maximum_translation_error = 0.0
    probabilities = (0.1, 0.2, 0.3, 0.4)
    for _ in range(128):
        values = [generator.uniform(-4.0, 4.0) for _ in range(4)]
        perturbed = [value + generator.uniform(-0.2, 0.2) for value in values]
        certainty_equivalent = entropic_ce(values, probabilities)
        perturbed_ce = entropic_ce(perturbed, probabilities)
        max_distance = max(abs(left - right) for left, right in zip(values, perturbed))
        maximum_lipschitz_excess = max(
            maximum_lipschitz_excess, abs(perturbed_ce - certainty_equivalent) - max_distance
        )
        shifted_ce = entropic_ce([value + 1000.0 for value in values], probabilities)
        maximum_translation_error = max(
            maximum_translation_error, abs(shifted_ce - certainty_equivalent - 1000.0)
        )
        log_normalizer = stable_logsumexp(
            math.log(weight) - value for value, weight in zip(values, probabilities)
        )
        for coordinate in range(4):
            step = 1e-5
            plus_values = values.copy()
            minus_values = values.copy()
            plus_values[coordinate] += step
            minus_values[coordinate] -= step
            finite_difference = (
                entropic_ce(plus_values, probabilities)
                - entropic_ce(minus_values, probabilities)
            ) / (2.0 * step)
            derivative = math.exp(
                math.log(probabilities[coordinate]) - values[coordinate] - log_normalizer
            )
            maximum_gradient_error = max(
                maximum_gradient_error, abs(finite_difference - derivative)
            )
    pairing_examples = []
    for counts in ([16, 0, 0, 16], [0, 16, 16, 0]):
        decisions = policies_from_training_counts(counts, 1.0, -0.2)
        pairing_examples.append({"counts": counts, "decisions_and_scores": decisions})
    pairing_passed = (
        not pairing_examples[0]["decisions_and_scores"]["empirical_joint"][0]
        and pairing_examples[1]["decisions_and_scores"]["empirical_joint"][0]
        and not pairing_examples[1]["decisions_and_scores"]["marginal_product"][0]
    )
    passed = (
        all(case["passed"] for case in cases)
        and max(analytic_errors) < 2e-14
        and maximum_gradient_error < 2e-8
        and maximum_lipschitz_excess < 2e-12
        and maximum_translation_error < 2e-12
        and stable_logsumexp([-math.inf, -math.inf]) == -math.inf
        and stable_logsumexp([0.0, math.inf]) == math.inf
        and pairing_passed
    )
    return {
        "passed": passed,
        "decimal_precision": CONFIG["decimal_precision"],
        "logsumexp_cases": cases,
        "maximum_true_ce_decimal_error": max(analytic_errors),
        "gradient_cases": 128 * 4,
        "maximum_gradient_error": maximum_gradient_error,
        "maximum_lipschitz_excess": maximum_lipschitz_excess,
        "maximum_translation_error": maximum_translation_error,
        "pairing_examples": pairing_examples,
        "scope": "finite numerical validation, not a universal formal proof",
    }


def write_json(path, value, compact=False):
    serialized = (
        json.dumps(value, ensure_ascii=False, allow_nan=False,
                   indent=None if compact else 2, separators=(",", ":") if compact else None)
        + "\n"
    ).encode("utf-8")
    if path.suffix == ".gz":
        serialized = gzip.compress(serialized, mtime=0)
    with path.open("xb") as output:
        output.write(serialized)


def run_experiment(output_directory, smoke=False):
    started_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    output_directory.mkdir(parents=True, exist_ok=True)
    existing_outputs = [
        name for name in SCIENTIFIC_OUTPUTS
        if (output_directory / name).exists() or (output_directory / name).is_symlink()
    ]
    if existing_outputs:
        raise FileExistsError("refusing to overwrite scientific outputs: " + ", ".join(existing_outputs))
    source_bytes = Path(__file__).read_bytes()
    source_copy = output_directory / "experiment.py"
    if source_copy.exists() and source_copy.read_bytes() != source_bytes:
        raise FileExistsError("existing experiment.py differs from the executed source")
    config = dict(CONFIG)
    if smoke:
        config["replications"] = 2
    config["smoke_run"] = smoke
    validation = numerical_validation()
    if not validation["passed"]:
        raise ArithmeticError("numerical validation failed")
    q_grid = [index / config["q_grid_denominator"] for index in range(41)]
    context_count = len(q_grid)
    replications = config["replications"]
    replicate_seeds = [
        config["master_seed"] + config["replicate_seed_stride"] * index
        for index in range(replications)
    ]
    seed_schedule = {
        "replicate_seeds": replicate_seeds,
        "sample_sizes_in_order": config["sample_sizes"],
        "q_grid_in_order": q_grid,
        "dataset_seed_formula": "replicate_seed * 10000 + sample_size_index * 1000 + context_index",
        "generator": "random.Random(dataset_seed).random(), Python version recorded in run_manifest",
        "same_training_counts_used_by_all_learned_methods": True,
        "independent_pseudorandom_stream_seed_per_replicate_sample_size_context": True,
    }
    gain = math.cosh(1.0) - 1.0
    stop_value = config["stop_value"]
    stop_mgf = math.exp(-stop_value)
    true_continue_mgfs = [1.0 + correlation_probability * gain for correlation_probability in q_grid]
    true_continue_ces = [-math.log1p(correlation_probability * gain) for correlation_probability in q_grid]
    oracle_actions = [value > stop_value for value in true_continue_ces]
    oracle_conditional_ces = [max(value, stop_value) for value in true_continue_ces]
    oracle_root_ce = -math.log(statistics.fmean(
        continuation_mgf if action else stop_mgf
        for continuation_mgf, action in zip(true_continue_mgfs, oracle_actions)
    ))
    root_distributions = {}
    context_records = []
    training_counts_path = output_directory / "training_counts.csv.gz"
    with training_counts_path.open("xb") as raw_counts:
        with gzip.GzipFile(fileobj=raw_counts, mode="wb", mtime=0) as compressed_counts:
            with io.TextIOWrapper(compressed_counts, encoding="utf-8", newline="") as counts_stream:
                counts_writer = csv.writer(counts_stream, lineterminator="\n")
                counts_writer.writerow([
                    "replicate_index", "sample_size", "context_index", "dataset_seed",
                    "negative_negative", "negative_positive", "positive_negative", "positive_positive",
                ])
                for sample_size_index, sample_size in enumerate(config["sample_sizes"]):
                    continue_counts = {method: [0] * context_count for method in METHODS}
                    estimation = {
                        method: [[0.0, 0.0, 0.0] for _ in q_grid]
                        for method in ("empirical_joint", "marginal_product")
                    }
                    method_draws = {
                        method: {name: [] for name in (
                            "root_ce", "mean_conditional_ce", "root_regret",
                            "mean_conditional_regret", "wrong_context_fraction", "continue_bits",
                        )} for method in METHODS
                    }
                    for replicate_index, replicate_seed in enumerate(replicate_seeds):
                        policy_mgfs = {method: [] for method in METHODS}
                        policy_ces = {method: [] for method in METHODS}
                        policy_actions = {method: [] for method in METHODS}
                        for context_index, correlation_probability in enumerate(q_grid):
                            dataset_seed = (
                                replicate_seed * config["dataset_seed_stride"]
                                + sample_size_index * 1000 + context_index
                            )
                            counts = sample_training_counts(correlation_probability, sample_size, dataset_seed)
                            counts_writer.writerow([replicate_index, sample_size, context_index, dataset_seed, *counts])
                            decisions = policies_from_training_counts(counts, config["eta"], stop_value)
                            decisions["oracle_joint"] = (oracle_actions[context_index], true_continue_ces[context_index])
                            for method in METHODS:
                                continuation, score = decisions[method]
                                continue_counts[method][context_index] += int(continuation)
                                policy_actions[method].append(continuation)
                                policy_mgfs[method].append(
                                    true_continue_mgfs[context_index] if continuation else stop_mgf
                                )
                                policy_ces[method].append(
                                    true_continue_ces[context_index] if continuation else stop_value
                                )
                                if method in estimation:
                                    error = score - true_continue_ces[context_index]
                                    moments = estimation[method][context_index]
                                    moments[0] += error
                                    moments[1] += abs(error)
                                    moments[2] += error * error
                        for method in METHODS:
                            root_ce = -math.log(statistics.fmean(policy_mgfs[method]))
                            conditional_mean = statistics.fmean(policy_ces[method])
                            root_regret = oracle_root_ce - root_ce
                            if root_regret < -2e-14:
                                raise ArithmeticError("a learned policy exceeded the exact oracle")
                            draw = method_draws[method]
                            draw["root_ce"].append(root_ce)
                            draw["mean_conditional_ce"].append(conditional_mean)
                            draw["root_regret"].append(max(0.0, root_regret))
                            draw["mean_conditional_regret"].append(
                                statistics.fmean(oracle_conditional_ces) - conditional_mean
                            )
                            draw["wrong_context_fraction"].append(sum(
                                observed != optimal for observed, optimal
                                in zip(policy_actions[method], oracle_actions)
                            ) / context_count)
                            draw["continue_bits"].append("".join(
                                "1" if action else "0" for action in policy_actions[method]
                            ))
                    root_distributions[str(sample_size)] = method_draws
                    for method in METHODS:
                        for context_index, correlation_probability in enumerate(q_grid):
                            continuing = continue_counts[method][context_index]
                            wrong = replications - continuing if oracle_actions[context_index] else continuing
                            gap = abs(true_continue_ces[context_index] - stop_value)
                            error_interval = wilson_interval(wrong, replications)
                            record = {
                                "sample_size": sample_size, "q": correlation_probability,
                                "method": method, "replications": replications,
                                "true_continue_ce": true_continue_ces[context_index],
                                "oracle_action": "CONTINUE" if oracle_actions[context_index] else "STOP",
                                "continue_count": continuing, "wrong_count": wrong,
                                "wrong_action_rate": wrong / replications,
                                "wrong_action_wilson_ci95": error_interval,
                                "mean_true_regret": gap * wrong / replications,
                                "regret_ci95_from_wilson": [gap * bound for bound in error_interval],
                                "mean_selected_true_ce": (
                                    continuing * true_continue_ces[context_index]
                                    + (replications - continuing) * stop_value
                                ) / replications,
                            }
                            if method in estimation:
                                moments = estimation[method][context_index]
                                record.update({
                                    "continue_ce_estimator_bias": moments[0] / replications,
                                    "continue_ce_estimator_mae": moments[1] / replications,
                                    "continue_ce_estimator_rmse": math.sqrt(moments[2] / replications),
                                })
                            context_records.append(record)
    summaries = {}
    for sample_size, method_draws in root_distributions.items():
        summaries[sample_size] = {"methods": {}, "paired_root_ce_differences": {}}
        for method, draws in method_draws.items():
            summaries[sample_size]["methods"][method] = {
                name: distribution_summary(values)
                for name, values in draws.items() if name != "continue_bits"
            }
            summaries[sample_size]["methods"][method]["training_seed_mixture_root_ce"] = -stable_logsumexp(
                -value for value in draws["root_ce"]
            ) + math.log(replications)
        for comparator in ("oracle_joint", "marginal_product", "risk_neutral"):
            differences = [
                joint_value - comparator_value for joint_value, comparator_value in zip(
                    method_draws["empirical_joint"]["root_ce"], method_draws[comparator]["root_ce"]
                )
            ]
            summaries[sample_size]["paired_root_ce_differences"][
                "empirical_joint_minus_" + comparator
            ] = distribution_summary(differences)
    summary = {
        "schema": "synthetic-joint-control-results-v1",
        "scientific_question": "Does preserving sample pairing improve one-stage risk-sensitive control under identical population marginals?",
        "evaluation_scope": "one-stage synthetic control; no encoder or real multimodal training",
        "root_initial_law": "uniform over the frozen 41 discrete q contexts, separately for each trained seed policy",
        "root_ce_definition": "-log(mean_context(true_M_of_selected_action))",
        "conditional_ce_mean_is_not_root_ce": True,
        "arithmetic_mean_of_seed_root_ces_is_a_descriptive_statistic": True,
        "sample_sizes": config["sample_sizes"], "replications": replications,
        "context_count": context_count,
        "training_dataset_count": replications * len(config["sample_sizes"]) * context_count,
        "sampled_transitions": replications * sum(config["sample_sizes"]) * context_count,
        "q_action_threshold": math.expm1(0.2) / gain,
        "oracle_root_ce": oracle_root_ce,
        "oracle_mean_conditional_ce": statistics.fmean(oracle_conditional_ces),
        "population_marginal_product_policy": "STOP for all q",
        "population_marginal_product_root_ce": stop_value,
        "population_risk_neutral_policy": "CONTINUE for all q",
        "population_risk_neutral_root_ce": -math.log1p(statistics.fmean(q_grid) * gain),
        "mc_uncertainty": "independent training-stream repetitions; exact analytic evaluation has no evaluation Monte Carlo error",
        "results_by_sample_size": summaries,
    }
    if not source_copy.exists():
        with source_copy.open("xb") as output:
            output.write(source_bytes)
    write_json(output_directory / "config.json", config)
    write_json(output_directory / "seeds.json", seed_schedule)
    write_json(output_directory / "numerical_validation.json", validation)
    write_json(output_directory / "context_metrics.json", context_records, compact=True)
    write_json(output_directory / "root_distributions.json.gz", root_distributions, compact=True)
    write_json(output_directory / "results_summary.json", summary)
    artifact_names = [
        "experiment.py", "config.json", "seeds.json", "numerical_validation.json",
        "context_metrics.json", "root_distributions.json.gz", "results_summary.json", "training_counts.csv.gz",
    ]
    file_receipts = []
    for name in artifact_names:
        artifact_bytes = (output_directory / name).read_bytes()
        file_receipts.append({"path": name, "bytes": len(artifact_bytes),
                              "sha256": hashlib.sha256(artifact_bytes).hexdigest()})
    manifest = {
        "schema": "synthetic-joint-run-manifest-v1",
        "started_at_utc": started_at,
        "finished_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "wall_seconds": time.perf_counter() - wall_start,
        "cpu_seconds": time.process_time() - cpu_start,
        "python_version": platform.python_version(), "system": platform.system(),
        "machine": platform.machine(), "logical_cpu_count": os.cpu_count(),
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "smoke_run": smoke, "numerical_validation_passed": validation["passed"],
        "cloud_execution_requires_separate_provider_receipt": True,
        "files": file_receipts,
    }
    write_json(output_directory / "run_manifest.json", manifest)
    with zipfile.ZipFile(output_directory / "experiment_bundle.zip", "x", zipfile.ZIP_DEFLATED) as bundle:
        for name in [*artifact_names, "run_manifest.json"]:
            bundle.write(output_directory / name, arcname=name)
    print(json.dumps({
        "status": "completed", "smoke_run": smoke,
        "training_dataset_count": summary["training_dataset_count"],
        "sampled_transitions": summary["sampled_transitions"],
        "oracle_root_ce": oracle_root_ce, "wall_seconds": manifest["wall_seconds"],
        "source_sha256": manifest["source_sha256"],
        "artifact": "experiment_bundle.zip", "numerical_validation_passed": validation["passed"],
    }, allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description="One-stage synthetic paired-law control experiment")
    parser.add_argument("--output-dir", type=Path, default=Path("."))
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    arguments = parser.parse_args()
    if arguments.validate_only:
        validation = numerical_validation()
        print(json.dumps(validation, allow_nan=False))
        if not validation["passed"]:
            raise SystemExit(1)
        return
    run_experiment(arguments.output_dir, smoke=arguments.smoke)


if __name__ == "__main__":
    main()
