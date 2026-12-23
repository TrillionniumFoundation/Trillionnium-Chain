import argparse
import csv
import datetime
import gzip
import hashlib
import io
import json
import math
import stat
import sys
import zipfile
from pathlib import Path


BASE_DIRECTORY = Path(__file__).resolve().parent
SOURCE_SHA256 = "7543e1af197752a61ef3a8b3addf3c0db521b2cdd8795d3994836821832f302d"
ABSOLUTE_TOLERANCE = 1e-11
ZIP_LIMIT = 32 * 1024 * 1024
COUNTS_LIMIT = 32 * 1024 * 1024
ROOT_LIMIT = 16 * 1024 * 1024
MEMBER_LIMITS = {
    "experiment.py": 64 * 1024,
    "config.json": 16 * 1024,
    "seeds.json": 128 * 1024,
    "numerical_validation.json": 128 * 1024,
    "context_metrics.json": 1024 * 1024,
    "root_distributions.json.gz": 8 * 1024 * 1024,
    "results_summary.json": 512 * 1024,
    "training_counts.csv.gz": 16 * 1024 * 1024,
    "run_manifest.json": 16 * 1024,
}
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
    "smoke_run": False,
}
METHODS = ("oracle_joint", "empirical_joint", "marginal_product", "risk_neutral")
METRICS = (
    "root_ce", "mean_conditional_ce", "root_regret", "mean_conditional_regret",
    "wrong_context_fraction", "continue_bits",
)
COUNTS_HEADER = [
    "replicate_index", "sample_size", "context_index", "dataset_seed",
    "negative_negative", "negative_positive", "positive_negative", "positive_positive",
]
NORMAL_975 = 1.959963984540054


class AuditError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise AuditError(message)


def timestamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(contents):
    return hashlib.sha256(contents).hexdigest()


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, "duplicate JSON key: " + name)
        result[name] = value
    return result


def reject_constant(value):
    raise AuditError("nonfinite JSON constant: " + value)


def load_json(contents):
    try:
        return json.loads(contents, object_pairs_hook=unique_object, parse_constant=reject_constant)
    except (UnicodeError, ValueError, RecursionError) as error:
        raise AuditError("invalid JSON: " + str(error)) from error


def compare(observed, expected, location, differences, tolerance=ABSOLUTE_TOLERANCE):
    if isinstance(expected, dict):
        require(type(observed) is dict and observed.keys() == expected.keys(), location + ": object keys differ")
        for name, value in expected.items():
            compare(observed[name], value, location + "." + name, differences, tolerance)
    elif isinstance(expected, list):
        require(type(observed) is list and len(observed) == len(expected), location + ": list length differs")
        for index, value in enumerate(expected):
            compare(observed[index], value, f"{location}[{index}]", differences, tolerance)
    elif type(expected) is float:
        require(type(observed) in (int, float) and math.isfinite(observed), location + ": nonfinite or nonnumeric")
        discrepancy = abs(observed - expected)
        differences["numeric_comparisons"] += 1
        if discrepancy > differences["maximum_absolute_difference"]:
            differences["maximum_absolute_difference"] = discrepancy
            differences["maximum_difference_location"] = location
        require(discrepancy <= tolerance, f"{location}: {observed!r} != {expected!r}; difference {discrepancy}")
    else:
        require(type(observed) is type(expected) and observed == expected, location + ": exact value differs")


def read_archive(bundle_path):
    require(bundle_path.is_file(), "bundle is not a regular input file")
    require(0 < bundle_path.stat().st_size <= ZIP_LIMIT, "ZIP file size exceeds limit")
    with bundle_path.open("rb") as stream:
        archive_bytes = stream.read(ZIP_LIMIT + 1)
    require(len(archive_bytes) <= ZIP_LIMIT, "ZIP grew beyond limit")
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        members = archive.infolist()
        names = [member.filename for member in members]
        require(len(names) == len(MEMBER_LIMITS) and set(names) == set(MEMBER_LIMITS), "ZIP member set or multiplicity differs")
        require(sum(member.file_size for member in members) <= ZIP_LIMIT, "ZIP expanded total exceeds limit")
        payloads = {}
        for member in members:
            require(member.orig_filename == member.filename, "ZIP filename normalization detected")
            require(not member.is_dir() and not member.flag_bits & 1, "directory or encrypted ZIP member")
            require(stat.S_IFMT(member.external_attr >> 16) in (0, stat.S_IFREG), "nonregular ZIP member")
            require(member.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "unsupported ZIP compression")
            limit = MEMBER_LIMITS[member.filename]
            require(0 < member.file_size <= limit and 0 <= member.compress_size <= ZIP_LIMIT, "ZIP member size exceeds limit: " + member.filename)
            with archive.open(member, "r") as stream:
                contents = stream.read(limit + 1)
            require(len(contents) == member.file_size, "ZIP declared size differs: " + member.filename)
            payloads[member.filename] = contents
    return payloads, {"bytes": len(archive_bytes), "sha256": digest(archive_bytes)}


def inflate(contents, limit, label):
    with gzip.GzipFile(fileobj=io.BytesIO(contents), mode="rb") as stream:
        expanded = stream.read(limit + 1)
    require(len(expanded) <= limit, label + ": nested gzip expansion exceeds limit")
    return expanded


def verify_manifest(payloads):
    manifest = load_json(payloads["run_manifest.json"])
    expected_keys = {
        "schema", "started_at_utc", "finished_at_utc", "wall_seconds", "cpu_seconds",
        "python_version", "system", "machine", "logical_cpu_count", "source_sha256",
        "smoke_run", "numerical_validation_passed", "cloud_execution_requires_separate_provider_receipt", "files",
    }
    require(type(manifest) is dict and manifest.keys() == expected_keys, "manifest key set differs")
    require(manifest["schema"] == "synthetic-joint-run-manifest-v1", "manifest schema differs")
    require(manifest["smoke_run"] is False, "smoke run cannot qualify as full experiment")
    require(manifest["numerical_validation_passed"] is True, "producer numerical validation did not pass")
    require(manifest["cloud_execution_requires_separate_provider_receipt"] is True, "platform evidence boundary differs")
    require(manifest["source_sha256"] == SOURCE_SHA256 == digest(payloads["experiment.py"]), "source hash differs from reviewed source")
    started = datetime.datetime.fromisoformat(manifest["started_at_utc"])
    finished = datetime.datetime.fromisoformat(manifest["finished_at_utc"])
    require(started.utcoffset() == finished.utcoffset() == datetime.timedelta(0) and finished >= started, "invalid declared UTC chronology")
    for field in ("wall_seconds", "cpu_seconds"):
        require(type(manifest[field]) in (int, float) and math.isfinite(manifest[field]) and manifest[field] >= 0, "invalid manifest duration")
    for field in ("python_version", "system", "machine"):
        require(type(manifest[field]) is str and 0 < len(manifest[field]) <= 256, "invalid manifest platform string")
    require(manifest["logical_cpu_count"] is None or type(manifest["logical_cpu_count"]) is int and manifest["logical_cpu_count"] > 0, "invalid CPU count declaration")
    receipts = manifest["files"]
    expected_names = set(payloads) - {"run_manifest.json"}
    require(type(receipts) is list and len(receipts) == len(expected_names), "manifest receipt count differs")
    seen_names = set()
    for receipt in receipts:
        require(type(receipt) is dict and receipt.keys() == {"path", "bytes", "sha256"}, "invalid file receipt keys")
        name = receipt["path"]
        require(type(name) is str and name in expected_names and name not in seen_names, "manifest path set or multiplicity differs")
        require(type(receipt["bytes"]) is int and receipt["bytes"] == len(payloads[name]), "manifest byte count differs: " + name)
        require(receipt["sha256"] == digest(payloads[name]), "manifest SHA-256 differs: " + name)
        seen_names.add(name)
    require(seen_names == expected_names, "manifest file set incomplete")
    return manifest


def verify_count_row(fields, ordinal, config):
    require(len(fields) == 8 and all(field.isascii() and field.isdigit() and len(field) <= 16 for field in fields), f"counts row {ordinal}: invalid integer fields")
    numbers = [int(field) for field in fields]
    require(all(str(number) == field for number, field in zip(numbers, fields)), "noncanonical counts integer")
    sample_index, within_sample = divmod(ordinal, config["replications"] * 41)
    require(sample_index < len(config["sample_sizes"]), "extra counts row")
    replicate_index, context_index = divmod(within_sample, 41)
    sample_size = config["sample_sizes"][sample_index]
    replicate_seed = config["master_seed"] + config["replicate_seed_stride"] * replicate_index
    dataset_seed = replicate_seed * config["dataset_seed_stride"] + sample_index * 1000 + context_index
    require(numbers[:4] == [replicate_index, sample_size, context_index, dataset_seed], f"counts row {ordinal}: record identity/order/seed formula differs")
    counts = numbers[4:]
    require(sum(counts) == sample_size, f"counts row {ordinal}: counts do not sum to N")
    require(context_index != 0 or counts[0] == counts[3] == 0, "positive count outside q=0 support")
    require(context_index != 40 or counts[1] == counts[2] == 0, "positive count outside q=1 support")
    return sample_size, replicate_index, context_index, counts


def training_scores(counts, eta=1.0):
    sample_size = sum(counts)
    require(len(counts) == 4 and sample_size > 0 and all(type(count) is int and count >= 0 for count in counts), "invalid training counts")
    joint_moment = math.fsum(count * math.exp(-eta * payoff) for count, payoff in zip(counts, (-1.0, 0.0, 0.0, 1.0))) / sample_size
    reward_moment = ((counts[0] + counts[1]) * math.exp(eta / 2) + (counts[2] + counts[3]) * math.exp(-eta / 2)) / sample_size
    next_moment = ((counts[0] + counts[2]) * math.exp(eta / 2) + (counts[1] + counts[3]) * math.exp(-eta / 2)) / sample_size
    return {
        "empirical_joint": -math.log(joint_moment) / eta,
        "marginal_product": -math.log(reward_moment * next_moment) / eta,
        "risk_neutral": (counts[3] - counts[0]) / sample_size,
    }


def wilson(success_count, trial_count):
    adjusted_count = success_count + NORMAL_975 ** 2 / 2
    denominator = trial_count + NORMAL_975 ** 2
    radius = NORMAL_975 * math.sqrt(success_count * (trial_count - success_count) / trial_count + NORMAL_975 ** 2 / 4)
    return [max(0.0, (adjusted_count - radius) / denominator), min(1.0, (adjusted_count + radius) / denominator)]


def distribution(values):
    ordered = sorted(values)
    count = len(ordered)
    average = math.fsum(ordered) / count
    deviation = math.sqrt(math.fsum((value - average) ** 2 for value in ordered) / (count - 1)) if count > 1 else 0.0
    standard_error = deviation / math.sqrt(count)
    quantiles = {}
    for name, probability in (("p05", 0.05), ("median", 0.5), ("p95", 0.95)):
        position = probability * (count - 1)
        lower_index = math.floor(position)
        quantiles[name] = ordered[lower_index] + (position - lower_index) * (ordered[min(lower_index + 1, count - 1)] - ordered[lower_index])
    return {
        "count": count, "mean": average, "standard_deviation": deviation,
        "standard_error": standard_error,
        "mean_normal_mc_ci95": [average - NORMAL_975 * standard_error, average + NORMAL_975 * standard_error],
        "minimum": ordered[0], **quantiles, "maximum": ordered[-1],
    }


def reconstruct(counts_bytes, config):
    replications = config["replications"]
    stop_value = config["stop_value"]
    stop_moment = math.exp(-config["eta"] * stop_value)
    context_grid = [context_index / 40 for context_index in range(41)]
    true_moments = [
        math.fsum(probability * math.exp(-payoff) for probability, payoff in zip(
            (correlation / 2, (1 - correlation) / 2, (1 - correlation) / 2, correlation / 2),
            (-1.0, 0.0, 0.0, 1.0),
        )) for correlation in context_grid
    ]
    true_values = [-math.log(moment) for moment in true_moments]
    oracle_actions = [value > stop_value for value in true_values]
    oracle_values = [max(stop_value, value) for value in true_values]
    oracle_root = -math.log(math.fsum(min(stop_moment, moment) for moment in true_moments) / 41)
    oracle_conditional = math.fsum(oracle_values) / 41
    roots = {str(sample_size): {method: {metric: [] for metric in METRICS} for method in METHODS} for sample_size in config["sample_sizes"]}
    root_moments = {sample_size: {method: [] for method in METHODS} for sample_size in config["sample_sizes"]}
    continuing = {(sample_size, method): [0] * 41 for sample_size in config["sample_sizes"] for method in METHODS}
    estimation = {(sample_size, method): [[0.0, 0.0, 0.0] for context_index in range(41)] for sample_size in config["sample_sizes"] for method in ("empirical_joint", "marginal_product")}
    csv.field_size_limit(64)
    reader = csv.reader(io.StringIO(counts_bytes.decode("utf-8"), newline=""), strict=True)
    require(next(reader, None) == COUNTS_HEADER, "counts header differs")
    row_count = 0
    sampled_transitions = 0
    for ordinal, fields in enumerate(reader):
        sample_size, replicate_index, context_index, counts = verify_count_row(fields, ordinal, config)
        row_count += 1
        sampled_transitions += sum(counts)
        scores = training_scores(counts, config["eta"])
        scores["oracle_joint"] = true_values[context_index]
        if context_index == 0:
            group_actions = {method: [] for method in METHODS}
        for method, score in scores.items():
            action = score > stop_value
            continuing[sample_size, method][context_index] += int(action)
            group_actions[method].append(action)
            if (sample_size, method) in estimation:
                error = score - true_values[context_index]
                accumulator = estimation[sample_size, method][context_index]
                accumulator[0] += error
                accumulator[1] += abs(error)
                accumulator[2] += error * error
        if context_index == 40:
            for method in METHODS:
                actions = group_actions[method]
                root_moment = math.fsum(moment if action else stop_moment for moment, action in zip(true_moments, actions)) / 41
                root_value = -math.log(root_moment)
                conditional_value = math.fsum(value if action else stop_value for value, action in zip(true_values, actions)) / 41
                require(root_value <= oracle_root + ABSOLUTE_TOLERANCE, "policy exceeds the known-law oracle")
                record = roots[str(sample_size)][method]
                record["root_ce"].append(root_value)
                record["mean_conditional_ce"].append(conditional_value)
                record["root_regret"].append(max(0.0, oracle_root - root_value))
                record["mean_conditional_regret"].append(oracle_conditional - conditional_value)
                record["wrong_context_fraction"].append(sum(action != optimal for action, optimal in zip(actions, oracle_actions)) / 41)
                record["continue_bits"].append("".join("1" if action else "0" for action in actions))
                root_moments[sample_size][method].append(root_moment)
    expected_rows = replications * len(config["sample_sizes"]) * 41
    require(row_count == expected_rows, f"counts record set incomplete: {row_count} != {expected_rows}")
    require(sampled_transitions == replications * sum(config["sample_sizes"]) * 41, "sample total differs")
    contexts = []
    for sample_size in config["sample_sizes"]:
        for method in METHODS:
            for context_index, correlation in enumerate(context_grid):
                continue_count = continuing[sample_size, method][context_index]
                wrong_count = replications - continue_count if oracle_actions[context_index] else continue_count
                gap = abs(true_values[context_index] - stop_value)
                interval = wilson(wrong_count, replications)
                context = {
                    "sample_size": sample_size, "q": correlation, "method": method,
                    "replications": replications, "true_continue_ce": true_values[context_index],
                    "oracle_action": "CONTINUE" if oracle_actions[context_index] else "STOP",
                    "continue_count": continue_count, "wrong_count": wrong_count,
                    "wrong_action_rate": wrong_count / replications,
                    "wrong_action_wilson_ci95": interval,
                    "mean_true_regret": gap * wrong_count / replications,
                    "regret_ci95_from_wilson": [gap * endpoint for endpoint in interval],
                    "mean_selected_true_ce": (continue_count * true_values[context_index] + (replications - continue_count) * stop_value) / replications,
                }
                if (sample_size, method) in estimation:
                    error_sum, absolute_sum, squared_sum = estimation[sample_size, method][context_index]
                    context.update({
                        "continue_ce_estimator_bias": error_sum / replications,
                        "continue_ce_estimator_mae": absolute_sum / replications,
                        "continue_ce_estimator_rmse": math.sqrt(squared_sum / replications),
                    })
                contexts.append(context)
    summaries = {}
    for sample_size in config["sample_sizes"]:
        method_summary = {}
        for method, records in roots[str(sample_size)].items():
            method_summary[method] = {metric: distribution(values) for metric, values in records.items() if metric != "continue_bits"}
            method_summary[method]["training_seed_mixture_root_ce"] = -math.log(math.fsum(root_moments[sample_size][method]) / replications)
        paired = {}
        for comparator in ("oracle_joint", "marginal_product", "risk_neutral"):
            paired["empirical_joint_minus_" + comparator] = distribution([
                joint_value - comparator_value for joint_value, comparator_value in zip(
                    roots[str(sample_size)]["empirical_joint"]["root_ce"], roots[str(sample_size)][comparator]["root_ce"],
                )
            ])
        summaries[str(sample_size)] = {"methods": method_summary, "paired_root_ce_differences": paired}
    summary = {
        "schema": "synthetic-joint-control-results-v1",
        "scientific_question": "Does preserving sample pairing improve one-stage risk-sensitive control under identical population marginals?",
        "evaluation_scope": "one-stage synthetic control; no encoder or real multimodal training",
        "root_initial_law": "uniform over the frozen 41 discrete q contexts, separately for each trained seed policy",
        "root_ce_definition": "-log(mean_context(true_M_of_selected_action))",
        "conditional_ce_mean_is_not_root_ce": True,
        "arithmetic_mean_of_seed_root_ces_is_a_descriptive_statistic": True,
        "sample_sizes": config["sample_sizes"], "replications": replications, "context_count": 41,
        "training_dataset_count": row_count, "sampled_transitions": sampled_transitions,
        "q_action_threshold": (stop_moment - 1) / (true_moments[-1] - 1),
        "oracle_root_ce": oracle_root, "oracle_mean_conditional_ce": oracle_conditional,
        "population_marginal_product_policy": "STOP for all q",
        "population_marginal_product_root_ce": stop_value,
        "population_risk_neutral_policy": "CONTINUE for all q",
        "population_risk_neutral_root_ce": -math.log(math.fsum(true_moments) / 41),
        "mc_uncertainty": "independent training-stream repetitions; exact analytic evaluation has no evaluation Monte Carlo error",
        "results_by_sample_size": summaries,
    }
    return roots, contexts, summary, root_moments


def expected_seeds(config):
    return {
        "replicate_seeds": [config["master_seed"] + config["replicate_seed_stride"] * replicate_index for replicate_index in range(config["replications"])],
        "sample_sizes_in_order": config["sample_sizes"],
        "q_grid_in_order": [context_index / 40 for context_index in range(41)],
        "dataset_seed_formula": "replicate_seed * 10000 + sample_size_index * 1000 + context_index",
        "generator": "random.Random(dataset_seed).random(), Python version recorded in run_manifest",
        "same_training_counts_used_by_all_learned_methods": True,
        "independent_pseudorandom_stream_seed_per_replicate_sample_size_context": True,
    }


def write_json(path, contents):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(contents, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")


def audit_bundle(bundle_path, output_directory, freeze_path):
    started_at = timestamp()
    freeze_bytes = freeze_path.read_bytes()
    freeze = load_json(freeze_bytes)
    require(freeze["checker_sha256"] == digest(Path(__file__).read_bytes()), "checker changed after recorded freeze")
    require(freeze["qualification_sha256"] == digest((BASE_DIRECTORY / "audit_experiment_tests.py").read_bytes()), "qualification source changed after freeze")
    require(freeze["expected_producer_sha256"] == SOURCE_SHA256, "freeze producer hash differs")
    require(freeze["not_blind_preregistration"] is True, "freeze must disclose prior knowledge")
    require(datetime.datetime.fromisoformat(freeze["frozen_at_utc"]) <= datetime.datetime.fromisoformat(started_at), "freeze timestamp follows audit start")
    payloads, bundle_receipt = read_archive(bundle_path)
    manifest = verify_manifest(payloads)
    differences = {"numeric_comparisons": 0, "maximum_absolute_difference": 0.0, "maximum_difference_location": None}
    compare(load_json(payloads["config.json"]), CONFIG, "config", differences, tolerance=0.0)
    compare(load_json(payloads["seeds.json"]), expected_seeds(CONFIG), "seeds", differences, tolerance=0.0)
    numerical = load_json(payloads["numerical_validation.json"])
    require(numerical["passed"] is True and numerical["decimal_precision"] == CONFIG["decimal_precision"], "producer numerical validation receipt differs")
    counts_bytes = inflate(payloads["training_counts.csv.gz"], COUNTS_LIMIT, "counts")
    roots, contexts, summary, root_moments = reconstruct(counts_bytes, CONFIG)
    root_bytes = inflate(payloads["root_distributions.json.gz"], ROOT_LIMIT, "roots")
    compare(load_json(root_bytes), roots, "per_seed", differences)
    compare(load_json(payloads["context_metrics.json"]), contexts, "contexts", differences)
    compare(load_json(payloads["results_summary.json"]), summary, "summary", differences)
    write_json(output_directory / "recomputed_summary.json", summary)
    write_json(output_directory / "recomputed_context_metrics.json", contexts)
    export_path = output_directory / "recomputed_per_seed.csv.gz"
    with export_path.open("xb") as raw_stream:
        with gzip.GzipFile(fileobj=raw_stream, mode="wb", mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(["sample_size", "replicate_index", "replicate_seed", "method", "root_exponential_moment", *METRICS])
                for sample_size in CONFIG["sample_sizes"]:
                    for replicate_index in range(CONFIG["replications"]):
                        replicate_seed = CONFIG["master_seed"] + CONFIG["replicate_seed_stride"] * replicate_index
                        for method in METHODS:
                            records = roots[str(sample_size)][method]
                            writer.writerow([sample_size, replicate_index, replicate_seed, method, root_moments[sample_size][method][replicate_index], *[records[metric][replicate_index] for metric in METRICS]])
    result_rows = {}
    for sample_size, entries in summary["results_by_sample_size"].items():
        result_rows[sample_size] = {
            method: {
                "root_ce_mean": entries["methods"][method]["root_ce"]["mean"],
                "mean_conditional_ce_mean": entries["methods"][method]["mean_conditional_ce"]["mean"],
                "training_seed_mixture_root_ce": entries["methods"][method]["training_seed_mixture_root_ce"],
                "root_regret_mean": entries["methods"][method]["root_regret"]["mean"],
                "mean_root_ce_minus_fixed_always_stop": entries["methods"][method]["root_ce"]["mean"] - CONFIG["stop_value"],
            } for method in METHODS
        }
    report = {
        "schema": "independent-synthetic-joint-audit-v1", "status": "passed",
        "started_at_utc": started_at, "finished_at_utc": timestamp(),
        "scope": "synthetic known-law arithmetic and artifact consistency audit",
        "real_multimodal_or_training_validated": False, "cloud_execution_validated": False,
        "platform_receipts": "separate; not authenticated by this checker",
        "random_draws_replayed": 0,
        "counts_generation_from_declared_rng_seeds_reproduced": False,
        "producer_numerical_validation": "hash-bound receipt and passed flag checked; its separate logsumexp/gradient battery was not replayed",
        "producer_declared_platform": {name: manifest[name] for name in ("python_version", "system", "machine", "logical_cpu_count")},
        "bundle": {"path": str(bundle_path.resolve()), **bundle_receipt},
        "source_sha256": SOURCE_SHA256,
        "file_receipts": {name: {"bytes": len(contents), "sha256": digest(contents)} for name, contents in sorted(payloads.items())},
        "manifest_receipts_verified": 8, "archive_members_verified": 9,
        "manifest_self_receipt": "manifest is not self-listed; its hash and size are recorded here",
        "counts_rows_verified": summary["training_dataset_count"],
        "samples_accounted_for": summary["sampled_transitions"],
        "per_seed_method_records_verified": 4 * 2048 * 4,
        "policy_bits_verified": 4 * 2048 * 4 * 41,
        "context_records_verified": len(contexts),
        "record_identity": "exact canonical N/replicate/context order, complete set, no duplicates; exact seed formula and nonnegative integer counts summing to N",
        "numerics": {"absolute_tolerance": ABSOLUTE_TOLERANCE, "relative_tolerance": 0.0, "discrete_fields": "exact", "calculation": "direct bounded exponential moments; no producer import or execution", **differences},
        "statistical_conventions": "sample standard deviation, linear interpolated quantiles, normal 95% Monte Carlo mean intervals, Wilson action-rate intervals; these are descriptive/approximate intervals",
        "zip_limits": {"archive_bytes": ZIP_LIMIT, "expanded_zip_total_bytes": ZIP_LIMIT, "member_bytes": MEMBER_LIMITS, "nested_counts_bytes": COUNTS_LIMIT, "nested_roots_bytes": ROOT_LIMIT, "extraction": "none"},
        "freeze": {"path": str(freeze_path.resolve()), "sha256": digest(freeze_bytes), "record": freeze},
        "fixed_always_stop": {"root_ce": -0.2, "mean_conditional_ce": -0.2, "training_seed_mixture_root_ce": -0.2, "added_as_audit_comparison_only": True},
        "results_by_sample_size": result_rows,
        "exports": ["recomputed_summary.json", "recomputed_context_metrics.json", "recomputed_per_seed.csv.gz"],
    }
    write_json(output_directory / "audit_summary.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description="Independent full synthetic known-law bundle audit; does not validate cloud identity")
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--output-dir", type=Path, default=BASE_DIRECTORY / "full_local_fallback_audit")
    parser.add_argument("--freeze", type=Path, default=BASE_DIRECTORY / "checker_freeze.json")
    arguments = parser.parse_args()
    output_directory = arguments.output_dir.resolve()
    require(output_directory.is_relative_to(BASE_DIRECTORY) and output_directory != BASE_DIRECTORY, "output directory must be a fresh subdirectory of independent/")
    output_directory.mkdir(parents=True, exist_ok=False)
    try:
        report = audit_bundle(arguments.bundle, output_directory, arguments.freeze)
    except (AuditError, OSError, ValueError, KeyError, TypeError, IndexError, OverflowError, csv.Error, zipfile.BadZipFile, EOFError, RecursionError) as error:
        failure = {"status": "failed", "finished_at_utc": timestamp(), "error_type": type(error).__name__, "error": str(error), "bundle": str(arguments.bundle), "cloud_execution_validated": False}
        write_json(output_directory / "audit_failure.json", failure)
        print(json.dumps(failure, allow_nan=False))
        return 1
    print(json.dumps({name: report[name] for name in ("status", "counts_rows_verified", "samples_accounted_for", "policy_bits_verified", "numerics", "bundle")}, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
