"""Compare two actual binaries on the same retained historical readout inputs.

The work directory contains pft-{baseline,fixed}-cost, corresponding
pft-cost-{baseline,fixed}-{bundle,state} directories and
pft-cost-{baseline,fixed}-init.stdout recovery-floor receipts. The exact original
prepare_bundle.py creates each bundle with its actual executable identity.
No training, service-pressure acceptance or production authority is measured.
"""

import argparse
import datetime
import hashlib
import json
from pathlib import Path
import resource
import statistics
import subprocess
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    plan_raw = args.plan.read_bytes()
    plan = json.loads(plan_raw)
    output = work / "pft-cost-measurements"
    output.mkdir(exist_ok=False)
    variants = {}
    reference = None
    for variant in ("baseline", "fixed"):
        bundle = work / f"pft-cost-{variant}-bundle"
        executable = work / f"pft-{variant}-cost"
        prepared = json.loads((bundle / "PREPARED.json").read_bytes())
        init = json.loads((work / f"pft-cost-{variant}-init.stdout").read_bytes())
        assert prepared["archive_sha256"] == plan["historical_archive_sha256"]
        assert sha((bundle / "candidate.json").read_bytes()) == plan["candidate_sha256"]
        assert sha((bundle / "features.json").read_bytes()) == plan["features_sha256"]
        actual = (bundle / "reference-exact-sum.f64le").read_bytes()
        if reference is None:
            reference = actual
        assert reference == actual
        binary_sha = sha(executable.read_bytes())
        if variant == "baseline":
            assert binary_sha == plan["baseline_harness_sha256"]
        expected_raw = (bundle / "expectations.json").read_bytes()
        assert sha(expected_raw) == prepared["expected_sha256"]
        assert json.loads(expected_raw)["execution"]["node_software"] == binary_sha
        variants[variant] = {
            "executable_sha256": binary_sha,
            "command": [str(executable), "predict", str(bundle),
                        str(work / f"pft-cost-{variant}-state"),
                        prepared["expected_sha256"], init["external_recovery_floor_hex"]],
        }
    for name in ("candidate.json", "features.json", "source-manifest.json",
                 "original-manifest.json", "review.json", "reference-exact-sum.f64le",
                 *(f"source-shard-{i}.npz" for i in range(4))):
        assert (work / "pft-cost-baseline-bundle" / name).read_bytes() == (
            work / "pft-cost-fixed-bundle" / name).read_bytes(), name
    pilot = json.loads((work / "pft-cost-baseline-predict.stdout").read_bytes())
    rows = []
    write(output / "inputs.json", {"plan_sha256": sha(plan_raw), "plan": plan,
                                  "variants": variants, "reference_sha256": sha(reference)})

    def observe(variant, pair, warmup):
        index = len(rows)
        stdout = output / f"{index:03d}-{variant}.stdout"
        stderr = output / f"{index:03d}-{variant}.stderr"
        row = {"variant": variant, "pair": pair, "warmup": warmup,
               "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
               "stdout": stdout.name, "stderr": stderr.name}
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        start = time.perf_counter_ns()
        with stdout.open("xb") as out, stderr.open("xb") as err:
            try:
                # This fixed harness emits one bounded 192-by-3 observation.
                # communicate drains both pipes and observes EOF; file-backed
                # subprocess.wait(timeout) would add coarse polling to timing.
                completed = subprocess.run(variants[variant]["command"], capture_output=True,
                                           timeout=plan["parent_child_timeout_seconds"])
                row["exit_code"] = completed.returncode
                row["timed_out"] = False
                stdout_raw, stderr_raw = completed.stdout, completed.stderr
            except subprocess.TimeoutExpired as error:
                row["exit_code"] = None
                row["timed_out"] = True
                stdout_raw, stderr_raw = error.stdout or b"", error.stderr or b""
            row["wall_nanoseconds"] = time.perf_counter_ns() - start
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            out.write(stdout_raw)
            err.write(stderr_raw)
        row["child_user_seconds"] = after.ru_utime - before.ru_utime
        row["child_system_seconds"] = after.ru_stime - before.ru_stime
        row["child_cpu_seconds"] = row["child_user_seconds"] + row["child_system_seconds"]
        row["cpu_scope"] = "serial owned child; includes process startup and cold readback"
        row["stdout_sha256"] = sha(stdout.read_bytes())
        row["stderr_sha256"] = sha(stderr.read_bytes())
        rows.append(row)
        write(output / "observations.json", rows)
        assert row["exit_code"] == 0 and not row["timed_out"], row
        result = json.loads(stdout.read_bytes())
        assert result["research_cost_repetitions"] == plan["repetitions_per_child"]
        assert result["research_cost_deadline_seconds"] == plan["cooperative_batch_deadline_seconds"]
        assert result["exact_reference_checked_each_call"] is True
        assert result["cooperative_deadline_checks"] == pilot["cooperative_deadline_checks"]
        assert result["prediction_shape"] == plan["prediction_shape"]
        assert bytes.fromhex(result["prediction_f64_le_hex"]) == reference
        assert result["candidate_sha256"] == plan["candidate_sha256"]
        assert result["feature_packet_sha256"] == plan["features_sha256"]
        assert result["research_only"] is True
        assert all(result[name] is False for name in (
            "final_use_verified", "feature_program_executed", "live_user_trajectory",
            "runtime_closure_complete", "host_authorization_verified",
            "consensus_credit_authorized", "production_activation"))
        row["readout_loop_nanoseconds"] = result["research_cost_nanoseconds"]
        row["cooperative_deadline_checks"] = result["cooperative_deadline_checks"]
        row["prediction_sha256"] = sha(reference)
        write(output / "observations.json", rows)

    for index in range(plan["warmups_per_variant"]):
        for variant in ("baseline", "fixed"):
            observe(variant, index, True)
    for pair in range(plan["pairs"]):
        for variant in (("baseline", "fixed") if pair % 2 == 0 else ("fixed", "baseline")):
            observe(variant, pair, False)
    for variant, value in variants.items():
        assert sha((work / f"pft-{variant}-cost").read_bytes()) == value["executable_sha256"]
    samples = [row for row in rows if not row["warmup"]]
    metrics = {}
    for metric in ("readout_loop_nanoseconds", "wall_nanoseconds", "child_cpu_seconds"):
        arms = {name: [row[metric] for row in samples if row["variant"] == name]
                for name in ("baseline", "fixed")}
        ratios = [arms["fixed"][i] / arms["baseline"][i] for i in range(plan["pairs"])]
        metrics[metric] = {
            **{name: {"minimum": min(values), "median": statistics.median(values),
                      "maximum": max(values), "sum": sum(values)}
               for name, values in arms.items()},
            "median_paired_fixed_over_baseline": statistics.median(ratios),
            "fixed_faster_pairs": sum(value < 1 for value in ratios),
            "pairs": len(ratios),
        }
    summary = {"scope": "one machine; exact historical synthetic-source readout only",
               "all_predictions_equal": True, "metrics": metrics,
               "training_time_measured": False, "full_node_crate_tested": False,
               "service_pressure_gate_validated": False}
    write(output / "SUMMARY.json", summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
