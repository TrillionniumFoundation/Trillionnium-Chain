"""Local positive experiment against one immutable Hepta research input.

Usage: python3 -B compare_hepta.py /path/to/sampled_root.py
The only imported external source is a fixed, checksum-verified public file.
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
from types import ModuleType

import numpy as np

from moments import Batch, Plan, summarize

EXPECTED = "35d3e2367f45706db9fbb6d35debf46911717d3399068fa92e492ff0d749a8bc"
COMMIT = "89d163d27b29ea433cd22a4e784b2340d008d18f"
SAMPLES = 4096
SLOTS = 64
REPEATS = 128
ETA = 1.5
THETA = 0.4


def check(ok, message):
    if not ok:
        raise ValueError(message)


def source(path):
    data = path.read_bytes()
    check(sha256(data).hexdigest() == EXPECTED, "source digest")
    module = ModuleType("sampled_root")
    exec(compile(data, "sampled_root.py", "exec"), module.__dict__)
    return module


def condition(hp, horizon, seed):
    model = hp.BernoulliSequence(THETA, horizon, ETA)
    truth = float(model.exact()["root_gradient"])
    rng = np.random.default_rng(seed)
    width = SAMPLES // SLOTS
    sizes = (width,)*SLOTS
    low_errors = []
    ratios = []
    node_errors = {k: [] for k in [1, 8, 64, 512, 4096]}
    baseline_errors = []
    partition_errors = []
    missing_decidable = 0
    missing_widths = []
    matches = 0
    evidence = sha256()
    for i in range(REPEATS):
        fields = model.draw(rng, SAMPLES)
        w, vec, radius = hp.observations(*fields, ETA, 0., 1., .125, float(horizon))
        x = vec[:, 0]
        total = float(hp.estimate_root(*fields, ETA, 0., 1., .125, float(horizon))["root_gradient"][0])
        ratios.append(total)
        for workers, values in node_errors.items():
            normalized = (w*x).reshape(workers, -1).sum(axis=1) / w.reshape(workers, -1).sum(axis=1)
            values.append(float(normalized.mean()))
        context = json.dumps([EXPECTED, THETA, horizon, ETA, seed, i, SAMPLES,
                              "numpy-ordered-toy", np.__version__]).encode()
        plan = Plan(sha256(context).digest(), sizes, 1, math.ceil(radius), math.ceil(.125+horizon/ETA))
        encoded = []
        for j in range(SLOTS):
            block = slice(width*j, width*(j+1))
            rows = ((float(a), (float(b),)) for a, b in zip(w[block], x[block], strict=True))
            encoded.append(summarize(plan, j, rows).encode())
        for raw in encoded:
            evidence.update(raw)
        # Separately exercise the score baseline and zero shift used in the
        # HCSN surrogate equations, still on the toy observations only.
        D = fields[1][:, 0]
        scores = fields[2][:, 0]
        centered_x = D + (1 - 1/w)*scores/ETA
        terms = w*D + (w-1)*scores/ETA
        context_b1 = sha256(context+b"/score-baseline-1").digest()
        centered_plan = Plan(context_b1, sizes, 1, plan.max_weight, plan.max_abs)
        centered = Batch(centered_plan)
        for j in range(SLOTS):
            block = slice(width*j, width*(j+1))
            rows = ((float(a), (float(b),)) for a, b in zip(w[block], centered_x[block], strict=True))
            centered.add(summarize(centered_plan, j, rows).encode())
        baseline_errors.append(abs(float(centered.estimate()[0]) - float(terms.sum()/w.sum())))
        partition_errors.append(abs(float(centered.weighted_mean()[0]) - float(terms.mean())))
        check(baseline_errors[-1] <= float(plan.rounding_error)+1e-12 and
              partition_errors[-1] <= float(plan.mean_error)+1e-12, "score baseline comparison")
        # Omit the largest mass block first, then deliver the same indexed block.
        # This is a deterministic sensitivity study, not a stochastic network model.
        last = int(np.argmax(w.reshape(SLOTS, width).sum(axis=1)))
        left, right = Batch(plan), Batch(plan)
        for j in reversed(range(SLOTS)):
            if j != last:
                (left if j % 2 else right).add(encoded[j])
        partial = left.merge(right)
        check(partial.missing == width, "missing count")
        lower, upper = partial.bounds()[0]
        missing_widths.append(float(upper-lower))
        missing_decidable += int(lower > plan.rounding_error or upper < -plan.rounding_error)
        partial.add(encoded[last])
        check(not partial.add(encoded[last]), "redelivery")
        g = partial.estimate()[0]
        check(lower <= g <= upper, "completion outside reported interval")
        direct = Batch(plan)
        for raw in encoded:
            direct.add(raw)
        check(direct.estimate()[0] == g, "merge order")
        matches += 1
        low_errors.append(abs(float(g)-total))
        check(low_errors[-1] <= float(plan.rounding_error)+1e-12, "comparison tolerance")
    result = {}
    central = np.array(ratios)
    for workers, values in node_errors.items():
        observed = np.array(values)
        result[workers] = dict(per_slot=SAMPLES//workers,
                               mean_worker_average=float(observed.mean()),
                               reversed_vs_pooled=int(np.sum(observed*central < 0)),
                               reversed_vs_population=int(np.sum(observed*truth < 0)),
                               mean_abs_delta_vs_pooled=float(np.mean(abs(observed-central))))
    return dict(horizon=horizon, seed=seed, population_gradient=truth,
                baseline_one_max_normalized_delta=max(baseline_errors),
                baseline_one_max_mean_delta=max(partition_errors), mean_field_error_bound=float(plan.mean_error),
                mean_pooled=float(central.mean()), pooled_vs_population_reversed=int(np.sum(central*truth < 0)),
                slot_counts=result, exact_merge_matches=matches, field_error_bound=float(plan.rounding_error),
                max_delta_vs_float_reference=max(low_errors), missing_slot_sign_certificates=missing_decidable,
                mean_missing_slot_interval_width=sum(missing_widths)/REPEATS,
                digest_of_all_ordered_messages=evidence.hexdigest(), bytes_per_complete_batch=sum(map(len, encoded)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    hp = source(parser.parse_args().source)
    result = dict(scope="fixed Bernoulli sufficient statistics only", main=COMMIT, source_sha256=EXPECTED,
                  python=platform.python_version(), numpy=np.__version__,
                  batch=SAMPLES, repetitions=REPEATS, slots=SLOTS, theta=THETA, eta=ETA,
                  physical_hosts_measured=False, production_activation=False,
                  conditions=[condition(hp, horizon, 290101+j) for j, horizon in enumerate((4, 64, 256))])
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
