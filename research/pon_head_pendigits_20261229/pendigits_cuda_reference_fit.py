#!/usr/bin/env python3
"""Public-data reference ridge fits, not Agentd or HCSN training.

Only the training file is downloaded. UCI DOI 10.24432/C5MG6K, Alpaydin and
Alimoglu (1996), CC BY 4.0. Model efficacy is evaluated separately.
"""
import hashlib
import json
import platform
from pathlib import Path
import time
import urllib.request

START_WALL, START_CPU = time.monotonic_ns(), time.process_time_ns()
URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/pendigits/pendigits.tra"
TRAIN_SHA256 = "e2b9eb9f0d0467e2b64a4816a3420edf2b8043447576f4b84337aba44a9f97d3"
Q24, REGULARIZATION_PER_ROW, EXPECTED_TRAIN_ROWS, PARENT_ROWS = 1 << 24, 0.01, 7494, 512


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with open(name, "xb") as stream:
        stream.write(raw)
    return hashlib.sha256(raw).hexdigest()


def main():
    import numpy as np
    import torch

    torch.set_num_threads(1)
    assert torch.cuda.is_available(), "actual CUDA device required; no CPU fallback"
    assert "T4" in torch.cuda.get_device_name(0), "actual device differs from planned T4"
    with urllib.request.urlopen(URL, timeout=40) as response:
        raw = response.read(600_001)
    assert len(raw) == 502098 and hashlib.sha256(raw).hexdigest() == TRAIN_SHA256
    Path("training-input.csv").write_bytes(raw)
    rows = [[int(value.strip()) for value in line.split(",")]
            for line in raw.decode("ascii").splitlines()]
    assert len(rows) == EXPECTED_TRAIN_ROWS and all(len(row) == 17 for row in rows)
    assert all(0 <= v <= 100 for row in rows for v in row[:16])
    assert all(0 <= row[-1] <= 9 for row in rows)
    quantized = np.rint((np.array([row[:16] for row in rows], dtype=np.float64) / 50.0 - 1.0) * Q24)
    design = np.column_stack((quantized / Q24, np.ones(EXPECTED_TRAIN_ROWS, dtype=np.float64)))
    targets = np.eye(10, dtype=np.float64)[[row[-1] for row in rows]]
    penalty = np.eye(17, dtype=np.float64)
    penalty[-1, -1] = 0.0
    fits, observations = {}, []
    torch.cuda.reset_peak_memory_stats()
    for arm, count in (("parent", PARENT_ROWS), ("candidate", EXPECTED_TRAIN_ROWS)):
        cpu_start, wall_start = time.process_time_ns(), time.monotonic_ns()
        x = torch.tensor(design[:count], dtype=torch.float64, device="cuda")
        y = torch.tensor(targets[:count], dtype=torch.float64, device="cuda")
        regularizer = torch.tensor(penalty * (REGULARIZATION_PER_ROW * count),
                                   dtype=torch.float64, device="cuda")
        torch.cuda.synchronize()
        begin, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        begin.record()
        gram, rhs = x.T @ x + regularizer, x.T @ y
        solved = torch.linalg.solve(gram, rhs)
        end.record()
        torch.cuda.synchronize()
        assert solved.is_cuda and solved.dtype == torch.float64
        parameters = solved.detach().cpu().numpy()
        cpu_reference = np.linalg.solve(design[:count].T @ design[:count] +
                                         penalty * (REGULARIZATION_PER_ROW * count),
                                         design[:count].T @ targets[:count])
        difference = float(np.max(np.abs(parameters - cpu_reference)))
        assert np.isfinite(parameters).all() and difference < 1e-9
        q = np.rint(parameters * Q24).astype(np.int64)
        assert int(np.abs(q).max()) <= 8 * Q24
        fits[arm] = dict(input_width=16, action_width=10,
                         action_ids=["digit:" + str(index) for index in range(10)],
                         weights_q24=q[:-1].T.reshape(-1).tolist() + [0] * 32,
                         bias_q24=q[-1].tolist() + [0, 0], abstain_threshold_q24=0,
                         coefficients_f64=parameters.T.tolist(), training_row_count=count,
                         training_row_interval_zero_based=[0, count])
        observations.append(dict(arm=arm, actual_device=str(solved.device),
                                  actual_cuda_computation=True,
                                  gpu_gram_and_solve_ms=begin.elapsed_time(end),
                                  host_stage_cpu_ns=time.process_time_ns() - cpu_start,
                                  host_stage_wall_ns=time.monotonic_ns() - wall_start,
                                  cpu_reference_max_abs_difference=difference,
                                  relative_linear_system_residual=float(
                                      torch.linalg.vector_norm(gram @ solved - rhs).item() /
                                      torch.linalg.vector_norm(rhs).item())))
    heads_sha = save("fitted-heads.json", dict(
        schema="hepta-native-head-reference-ridge-fit-v1", training_sha256=TRAIN_SHA256,
        normalization="q24-rint((raw_coordinate/50)-1)", objective="sum_squared_error_plus_0.01_times_N_l2",
        intercept_regularized=False, classes=10, features=16, fits=fits,
        actual_agentd_trainer=False, actual_hcsn_trainer=False, test_rows_read=0,
        candidate_adoption_authorized=False, production_activation=False))
    receipt = dict(schema="hepta-native-head-reference-ridge-training-receipt-v1",
                   source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   training_sha256=TRAIN_SHA256, training_bytes=len(raw),
                   fitted_heads_sha256=heads_sha, original_training_rows=EXPECTED_TRAIN_ROWS,
                   parent_rows=PARENT_ROWS, candidate_rows=EXPECTED_TRAIN_ROWS,
                   torch_version=torch.__version__, cuda_version=torch.version.cuda,
                   numpy_version=np.__version__, python_version=platform.python_version(),
                   gpu_name=torch.cuda.get_device_name(0),
                   gpu_peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                   observations=observations, actual_training_executed=True,
                   test_rows_read=0, actual_agentd_trainer=False, actual_hcsn_trainer=False,
                   end_to_end_cpu_ns=time.process_time_ns() - START_CPU,
                   end_to_end_wall_ns=time.monotonic_ns() - START_WALL,
                   physical_energy_measured=False, distributed_provenance_authenticated=False,
                   independent_user_utility=False, candidate_adoption_authorized=False,
                   final_use_authorized=False, production_activation=False,
                   attribution="Alpaydin and Alimoglu (1996), UCI DOI 10.24432/C5MG6K, CC BY 4.0")
    pin = save("training-receipt.json", receipt)
    print(json.dumps(dict(status="COMPLETED_REFERENCE_FITS", training_receipt_sha256=pin,
                          fitted_heads_sha256=heads_sha, actual_cuda_computation=True,
                          actual_agentd_trainer=False), sort_keys=True))


if __name__ == "__main__":
    main()
