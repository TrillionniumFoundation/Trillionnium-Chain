"""Check one-pass score controls with unequal assignment on fresh toy batches."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from compare_hepta import COMMIT, EXPECTED, THETA, check, source
from score_moments import ScoreBatch

N = 2048
RISK = Fraction(3, 2)
SIZES = (1, 63, 7, 57, 24, 40, 31, 33)*8
TRIALS = 128


def condition(hp, horizon, seed):
    eta = float(RISK)
    model = hp.BernoulliSequence(THETA, horizon, eta)
    true = model.exact()["root_gradient"]
    rng = np.random.default_rng(seed)
    digest = sha256()
    values = {"ordinary": [], "constant_one": [], "leave_one_out": []}
    errors = []
    for trial in range(TRIALS):
        fields = model.draw(rng, N)
        weights, _, _ = hp.observations(*fields, eta, 0., 1., .125, float(horizon))
        d, score = fields[1][:, 0], fields[2][:, 0]
        values["ordinary"].append(float(np.sum(weights*(d+score/eta))/weights.sum()))
        values["constant_one"].append(float(np.sum(weights*d+(weights-1)*score/eta)/weights.sum()))
        reference = float(np.sum(weights*d+(weights-(weights.sum()-weights)/(N-1))*score/eta)/weights.sum())
        context = sha256(json.dumps([EXPECTED, np.__version__, THETA, horizon, seed, trial,
                                     "ordered-iid-score-v1"]).encode()).digest()
        batch = ScoreBatch(context, SIZES, 1, 5, horizon, RISK)
        messages = []
        start = 0
        for slot, count in enumerate(SIZES):
            rows = ((float(weights[j]), [float(d[j])], [float(score[j])])
                    for j in range(start, start+count))
            data = batch.summarize(slot, rows)
            messages.append(data)
            digest.update(data)
            start += count
        check(start == N, "assigned sample count")
        for msg in reversed(messages[1:]):
            check(batch.add(msg), "fresh slot")
        check(batch.missing == 1, "last singleton")
        check(batch.add(messages[0]) and not batch.add(messages[0]), "once")
        result = float(batch.estimate()[0])
        values["leave_one_out"].append(result)
        errors.append(abs(reference-result))
        check(errors[-1] <= float(batch.rounding_error) + 1e-12, "input rounding")
    methods = {}
    for name, samples in values.items():
        array = np.array(samples)
        methods[name] = dict(opposite=int(np.sum(array*true < 0)), average=float(array.mean()),
                             sample_sd=float(array.std(ddof=1)), rmse=float(np.mean((array-true)**2)**0.5))
    return dict(horizon=horizon, seed=seed, population_gradient=float(true), estimates=methods,
                max_absolute_delta_vs_explicit_baseline=max(errors),
                input_rounding_bound=float(batch.rounding_error), payload_bytes=sum(map(len, messages)),
                receipt_series_sha256=digest.hexdigest())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    hp = source(p.parse_args().source)
    output = dict(hepta=COMMIT, context="fixed two-context toy", source=EXPECTED, sample_count=N,
                  sizes=SIZES, trials=TRIALS, risk=str(RISK), theta=THETA, numpy=np.__version__,
                  conditions=[condition(hp, h, 394020+i) for i, h in enumerate((4, 64, 256))],
                  current_model_accepted=False, real_worker_executions=False)
    print(json.dumps(output, sort_keys=True, indent=2, allow_nan=False))
