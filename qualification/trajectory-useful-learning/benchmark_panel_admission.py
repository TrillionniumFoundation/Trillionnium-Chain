"""Measure the original V2 admission operation, excluding fixture generation."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import useful_learning_gate as gate
from test_useful_learning_gate import groups, pin, plan, proposal


def measure(n, repeats=5):
    study = plan()
    prior = gate.initial_state(study)
    training = [pin(["training", i]) for i in range(n)]
    reserved = gate.reserve_trial(study, prior, gate.digest(prior), proposal(), training)
    expected = gate.digest(reserved)
    panel = groups(count=512)
    times = []
    digests = set()
    for _ in range(repeats):
        start = perf_counter_ns()
        result = gate.admit_challenge(study, reserved, expected, panel)
        times.append(perf_counter_ns() - start)
        digests.add(gate.digest(result))
        if gate.digest(reserved) != expected or len(digests) != 1:
            raise RuntimeError("nondeterminism or in-place mutation")
    return dict(training_sources=n, groups=len(panel), median_ns=median(times),
                samples_ns=times, successor=digests.pop())


if __name__ == "__main__":
    print(json.dumps(dict(gate_sha256=sha256(Path(gate.__file__).read_bytes()).hexdigest(),
                          rows=[measure(n) for n in (16, 512, 4096, 16384)]),
                     indent=2, sort_keys=True))
