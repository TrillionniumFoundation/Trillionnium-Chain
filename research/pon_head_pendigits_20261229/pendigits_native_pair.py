#!/usr/bin/env python3
"""Frozen public benchmark using actually fitted native head parameters."""
import argparse
from pathlib import Path
import json
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    for name in ("data-root", "native-source-root", "original-build-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic_ns()
    sys.path.insert(0, str(args.native_source_root.resolve() / "scripts"))
    import dev_native_head_evaluation as native
    import dev_native_head_provenance_pair_v3 as composed

    root = args.output.absolute()
    root.mkdir(mode=0o700, exist_ok=False)
    fitted_root = args.data_root / "cpu-fit-request-01"
    plan_raw = (fitted_root / "PENDIGITS_RESEARCH_PLAN.json").read_bytes()
    assert native.sha(plan_raw) == "21024475131985290c5eb16c2d02d5d9c4b258caeb73b8c7a16c5cce258a9554"
    plan = native.owned.decode(plan_raw)
    fit_raw = (fitted_root / "fit/fitted-heads.json").read_bytes()
    training_raw = (fitted_root / "fit/training-receipt.json").read_bytes()
    fitted, training = native.owned.decode(fit_raw), native.owned.decode(training_raw)
    assert native.sha(fit_raw) == training["fitted_heads_sha256"]
    assert training["actual_training_executed"] is True and training["test_rows_read"] == 0
    assert training["training_sha256"] == plan["training_sha256"]
    assert training["original_plan_sha256"] == native.sha(plan_raw)
    assert native.sha((fitted_root / "pendigits_cpu_reference_fit.py").read_bytes()) == training["source_sha256"]
    assert native.sha((fitted_root / "CPU_ROUTE_AMENDMENT.json").read_bytes()) == training["route_amendment_sha256"]
    test_raw = (args.data_root / "pendigits.tes").read_bytes()
    assert native.sha(test_raw) == plan["test_sha256"]
    rows = [[int(v.strip()) for v in line.split(",")] for line in test_raw.decode("ascii").splitlines()]
    assert len(rows) == 3498 and all(len(row) == 17 for row in rows)
    assert all(0 <= v <= 100 for row in rows for v in row[:16])
    assert all(0 <= row[16] <= 9 for row in rows)
    inputs = root / "inputs"
    inputs.mkdir(mode=0o700)

    def material(name, value):
        return native.write_new(inputs / name, value)

    encoder = material("encoder.json", dict(driver="supplied_q24_features", input_width=16,
        learned_encoder=False, conversion_source_sha256=native.sha(Path(__file__).read_bytes())))
    semantics = dict(
        feature_schema_digest=material("feature-schema.json", dict(dataset_doi=plan["dataset_doi"],
            feature_order="original-UCI-16-resampled-coordinates")),
        normalization_digest=material("normalization.json", dict(rule=plan["normalization"], raw_range=[0, 100])),
        target_units_digest=material("target-units.json", dict(classes=list(range(10)),
            action_ids=["digit:" + str(i) for i in range(10)])))
    heads = {}
    for generation, arm in enumerate(("parent", "candidate"), start=1):
        fit = fitted["fits"][arm]
        head = {k: fit[k] for k in ("input_width", "action_width", "action_ids", "weights_q24",
                                   "bias_q24", "abstain_threshold_q24")}
        head.update(cell_id="hepta:a053:public-pendigits:affine", generation=generation, encoder_digest=encoder)
        head["head_digest"] = native.head_digest(head)
        native.validate_head(head)
        heads[arm] = head

    event = material("training-event.json", dict(training_sha256=plan["training_sha256"],
        fitter_sha256=training["source_sha256"], parent_interval=plan["parent_training_interval_zero_based"],
        candidate_interval=plan["candidate_training_interval_zero_based"],
        training_receipt_sha256=native.sha(training_raw), actual_cuda_computation=False))
    for name, raw in (("training-receipt.json", training_raw), ("fitted-heads.json", fit_raw),
                      ("research-plan.json", plan_raw),
                      ("route-amendment.json", (fitted_root / "CPU_ROUTE_AMENDMENT.json").read_bytes()),
                      ("fitter.py", (fitted_root / "pendigits_cpu_reference_fit.py").read_bytes())):
        native.write_raw_new(inputs / name, raw)

    def q24(coordinate):
        numerator = (coordinate - 50) * (1 << 24)
        return ((abs(numerator) + 25) // 50) * (-1 if numerator < 0 else 1)

    evaluation, later = [], []
    for partition in ("future", "retention", "next_use"):
        low, high = plan[partition + "_test_interval_zero_based"]
        for index in range(low, high):
            values = rows[index]
            features = [q24(value) for value in values[:16]]
            identity = dict(schema="uci-pendigits-row-v1", file_sha256=plan["test_sha256"],
                            row_zero_based=index, coordinates=values[:16])
            row = dict(task_id=f"pendigits:test:{index}", cluster_id=f"pendigits:declared-row:{index}",
                       source_event_sha256=native.digest(identity),
                       outcome_receipt_sha256=native.digest(dict(schema="uci-pendigits-label-v1",
                           file_sha256=plan["test_sha256"], row_zero_based=index, label=values[16])),
                       features_q24=features, feature_digest=native.feature_digest(features),
                       expected_action_id="digit:" + str(values[16]))
            if partition == "next_use":
                later.append(row)
            else:
                row["partition"] = partition
                evaluation.append(row)
    assert len(evaluation) == 2000 and len(later) == 1498
    build_raw = native.owned.read_bytes(args.original_build_root / "NATIVE_BUILD_MANIFEST.json", native.MAX_JSON)
    build = native.owned.decode(build_raw)
    elf = args.original_build_root / "cargo-target/debug/examples/head_snapshot_eval"
    assert native.sha(native.owned.read_bytes(elf, 512 * 1024 * 1024)) == build["executable_sha256"]
    admission = dict(schema=native.ADMISSION, scope=native.SCOPE,
        operation_id="a053:pendigits:actual-reference-fit:01",
        source_pair=dict(hepta=build["git_anchor"], chain=dict(
            commit="15e3a72ce4e84a7940a307abb69a6e4441e26bfa", tree="ba143e8727429c254a6eb2b638638204c989a0ce")),
        native_executable=str(elf), native_executable_sha256=build["executable_sha256"],
        native_build_manifest_sha256=native.sha(build_raw), semantic_pins=semantics, **heads,
        training_rows=[dict(task_id="pendigits:training:reference-fit",
                            cluster_id="pendigits:training:original-file",
                            source_event_sha256=event, outcome_receipt_sha256=native.sha(training_raw))],
        evaluation_rows=evaluation, next_use_rows=later,
        execution_limits=dict(wall_limit_ns=5_000_000_000, cpu_limit_ns=5_000_000_000,
                              cleanup_grace_ms=1000, max_processes=8, max_log_bytes=16 * 1024 * 1024),
        selection_rule=plan["selection_rule"])
    admission_pin = native.write_raw_new(root / "ADMISSION.json", composed.encoded(admission))
    profile = composed.plan(composed.encoded(admission), admission_pin)
    profile_pin = native.write_new(root / "V3_PROFILE.json", profile)
    native.write_raw_new(root / "BUILD_MANIFEST.json", build_raw)
    result = composed.execute(root / "ADMISSION.json", root / "BUILD_MANIFEST.json",
                              root / "V3_PROFILE.json", root / "run", admission_pin, profile_pin)
    assert composed.review(root / "run", admission_pin, profile_pin) == result
    numerical = []
    for arm in ("parent", "candidate"):
        maximum_error, maximum_bound, decisions_differ = 0.0, 0.0, 0
        coefs = fitted["fits"][arm]["coefficients_f64"]
        for row in evaluation + later:
            features = [value / native.Q24 for value in row["features_q24"]]
            exact = [coef[-1] + sum(w * x for w, x in zip(coef[:-1], features)) for coef in coefs]
            observed = native.replay_query(heads[arm], row)["action_logits_q24"]
            error = max(abs(left - right / native.Q24) for left, right in zip(exact, observed))
            bound = (1 + sum(map(abs, features))) / (2 * native.Q24) + 1 / native.Q24
            assert error <= bound + 1e-12
            maximum_error, maximum_bound = max(maximum_error, error), max(maximum_bound, bound)
            decisions_differ += max(range(10), key=lambda i: exact[i]) != max(range(10), key=lambda i: observed[i])
        numerical.append(dict(arm=arm, rows=3498, maximum_score_error=maximum_error,
                              maximum_per_row_bound=maximum_bound, action_decisions_differ=decisions_differ))
    report = dict(schema="hepta-pendigits-fitted-head-native-pair-observation-v1",
        original_plan_sha256=native.sha(plan_raw), admission_sha256=admission_pin, profile_sha256=profile_pin,
        completion_sha256=native.sha((root / "run" / composed.FINISH).read_bytes()),
        training_receipt_sha256=native.sha(training_raw), fitted_heads_sha256=native.sha(fit_raw),
        original_decision=result["original_decision"], selection=result["selection"],
        next_use_summary=result["summary"], batch_costs=result["batch_costs"],
        native_source_pair=admission["source_pair"], numerical_export_controls=numerical,
        actual_training_executed=True, actual_cuda_computation=False,
        parent_training_rows=512, candidate_training_rows=7494,
        evaluation_rows=2000, next_use_rows=1498, unused_test_rows=0,
        actual_agentd_trainer=False, actual_hcsn_trainer=False, learned_encoder_executed=False,
        dataset_rows_are_independent_users=False, independent_user_utility=False,
        candidate_adoption_authorized=False, final_use_authorized=False, production_activation=False,
        driver_wall_ns=time.monotonic_ns() - started)
    native.write_new(root / "BENCHMARK_RESULT.json", report)
    print(json.dumps(dict(status="COMPLETED_FIXED_PUBLIC_BENCHMARK", original_decision=report["original_decision"],
        selection={k: v for k, v in report["selection"].items() if k not in ("parent_scores", "candidate_scores")},
        paired_later_gain=result["summary"]["equal_component_correct_gain"],
        numerical_export_controls=numerical, actual_training_executed=True, actual_cuda_computation=False,
        driver_wall_ns=report["driver_wall_ns"]), sort_keys=True))


if __name__ == "__main__":
    main()
