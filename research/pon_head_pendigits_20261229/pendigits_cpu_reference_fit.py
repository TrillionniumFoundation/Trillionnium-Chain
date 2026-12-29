#!/usr/bin/env python3
"""CPU reference fitting under an explicit pre-execution resource amendment.

UCI PenDigits: Alpaydin and Alimoglu (1996), DOI 10.24432/C5MG6K, CC BY 4.0.
This is a normal affine-head reference fitter, not Agentd/HCSN training.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import time

Q24 = 1 << 24
TRAIN_SHA256 = "e2b9eb9f0d0467e2b64a4816a3420edf2b8043447576f4b84337aba44a9f97d3"
ORIGINAL_PLAN_SHA256 = "21024475131985290c5eb16c2d02d5d9c4b258caeb73b8c7a16c5cce258a9554"


def save(root, name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (root / name).open("xb") as stream:
        stream.write(raw)
    return hashlib.sha256(raw).hexdigest()


def independent_solve(matrix, right):
    """Partial-pivot elimination in Python; no NumPy solve in this check."""
    n, m = len(matrix), len(right[0])
    a = [list(map(float, matrix[i])) + list(map(float, right[i])) for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda row: abs(a[row][col]))
        assert abs(a[pivot][col]) > 1e-12
        a[col], a[pivot] = a[pivot], a[col]
        value = a[col][col]
        for index in range(col, n + m):
            a[col][index] /= value
        for row in range(n):
            if row == col:
                continue
            value = a[row][col]
            for index in range(col, n + m):
                a[row][index] -= value * a[col][index]
    return [row[n:] for row in a]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--training", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--amendment", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started_wall, started_cpu = time.monotonic_ns(), time.process_time_ns()
    import numpy as np

    plan_raw, amendment_raw = args.plan.read_bytes(), args.amendment.read_bytes()
    assert hashlib.sha256(plan_raw).hexdigest() == ORIGINAL_PLAN_SHA256
    plan, amendment = json.loads(plan_raw), json.loads(amendment_raw)
    assert amendment["original_research_plan_sha256"] == ORIGINAL_PLAN_SHA256
    assert amendment["fitter_source_sha256"] == hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    assert amendment["actual_cuda_computation"] is False
    raw = args.training.read_bytes()
    assert len(raw) == 502098 and hashlib.sha256(raw).hexdigest() == TRAIN_SHA256
    rows = [[int(value.strip()) for value in line.split(",")]
            for line in raw.decode("ascii").splitlines()]
    assert len(rows) == 7494 and all(len(row) == 17 for row in rows)
    assert all(0 <= value <= 100 for row in rows for value in row[:16])
    assert all(0 <= row[16] <= 9 for row in rows)
    root = args.output.absolute()
    root.mkdir(mode=0o700, exist_ok=False)
    features_q24 = np.rint((np.array([row[:16] for row in rows], dtype=np.float64) / 50.0 - 1.0) * Q24)
    x = np.column_stack((features_q24 / Q24, np.ones(7494)))
    y = np.eye(10, dtype=np.float64)[[row[16] for row in rows]]
    penalty = np.eye(17, dtype=np.float64)
    penalty[-1, -1] = 0.0
    fits, observations = {}, []
    for arm, interval_key in (("parent", "parent_training_interval_zero_based"),
                              ("candidate", "candidate_training_interval_zero_based")):
        low, high = plan[interval_key]
        assert low == 0 and 1 <= high <= len(rows)
        cpu, wall = time.process_time_ns(), time.monotonic_ns()
        gram = x[:high].T @ x[:high] + penalty * (plan["regularization_per_row"] * high)
        rhs = x[:high].T @ y[:high]
        parameters = np.linalg.solve(gram, rhs)
        checked = np.array(independent_solve(gram.tolist(), rhs.tolist()))
        difference = float(np.max(np.abs(parameters - checked)))
        residual = float(np.linalg.norm(gram @ parameters - rhs) / np.linalg.norm(rhs))
        assert np.isfinite(parameters).all() and difference < 1e-9 and residual < 1e-10
        q = np.rint(parameters * Q24).astype(np.int64)
        assert int(np.abs(q).max()) <= 8 * Q24
        fits[arm] = dict(input_width=16, action_width=10,
                         action_ids=["digit:" + str(index) for index in range(10)],
                         weights_q24=q[:-1].T.reshape(-1).tolist() + [0] * 32,
                         bias_q24=q[-1].tolist() + [0, 0], abstain_threshold_q24=0,
                         coefficients_f64=parameters.T.tolist(), training_row_count=high,
                         training_row_interval_zero_based=[low, high])
        observations.append(dict(arm=arm, cpu_ns=time.process_time_ns() - cpu,
                                  wall_ns=time.monotonic_ns() - wall,
                                  independent_solve_max_abs_difference=difference,
                                  relative_linear_system_residual=residual))
    pin = save(root, "fitted-heads.json", dict(
        schema="hepta-native-head-reference-ridge-fit-v1", training_sha256=TRAIN_SHA256,
        normalization=plan["normalization"], objective="sum_squared_error_plus_0.01_times_N_l2",
        intercept_regularized=False, classes=10, features=16, fits=fits,
        actual_agentd_trainer=False, actual_hcsn_trainer=False, test_rows_read=0,
        actual_cuda_computation=False, candidate_adoption_authorized=False, production_activation=False))
    receipt = dict(schema="hepta-native-head-reference-ridge-cpu-receipt-v1",
                   source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   original_plan_sha256=ORIGINAL_PLAN_SHA256,
                   route_amendment_sha256=hashlib.sha256(amendment_raw).hexdigest(),
                   training_sha256=TRAIN_SHA256, training_bytes=len(raw),
                   fitted_heads_sha256=pin, parent_rows=512, candidate_rows=7494,
                   numpy_version=np.__version__, python_version=platform.python_version(),
                   observations=observations, actual_training_executed=True,
                   actual_cuda_computation=False, test_rows_read=0,
                   actual_agentd_trainer=False, actual_hcsn_trainer=False,
                   cpu_ns=time.process_time_ns() - started_cpu,
                   wall_ns=time.monotonic_ns() - started_wall,
                   training_cost_scope="fitter process CPU and wall; excludes outer operator, download, provider readiness and later inference",
                   physical_energy_measured=False, distributed_provenance_authenticated=False,
                   independent_user_utility=False, candidate_adoption_authorized=False,
                   final_use_authorized=False, production_activation=False,
                   attribution="Alpaydin and Alimoglu (1996), UCI DOI 10.24432/C5MG6K, CC BY 4.0")
    receipt_pin = save(root, "training-receipt.json", receipt)
    print(json.dumps(dict(status="COMPLETED_CPU_REFERENCE_FITS", training_receipt_sha256=receipt_pin,
                          fitted_heads_sha256=pin, actual_training_executed=True,
                          actual_cuda_computation=False), sort_keys=True))


if __name__ == "__main__":
    main()
