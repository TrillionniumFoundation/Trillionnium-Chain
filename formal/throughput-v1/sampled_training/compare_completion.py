"""Local diagnostics on missing reports. Do not use to finalize an incomplete batch."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from statistics import median

import numpy as np

from compare_hepta import EXPECTED, THETA, source, check
from score_moments import ScoreBatch


N = 4096
TRIALS = 128
ETA = Fraction(3, 2)
MISSING = (64, 16, 4, 1, 0)
SIZES = (N-MISSING[0],) + tuple(a-b for a, b in zip(MISSING, MISSING[1:]))


def measure(hp, horizon, seed):
    model = hp.BernoulliSequence(THETA, horizon, float(ETA))
    rng = np.random.default_rng(seed)
    widths = {m: [] for m in MISSING}
    certified = dict.fromkeys(MISSING, 0)
    digest = hashlib.sha256()
    population = model.exact()["root_gradient"]
    opposite = 0
    for trial in range(TRIALS):
        ctx = json.dumps(["complete-interval-v1", EXPECTED, np.__version__, seed, trial,
                          horizon, THETA, N]).encode()
        batch = ScoreBatch(hashlib.sha256(ctx).digest(), SIZES, 1, 5, horizon, ETA)
        fields = model.draw(rng, N)
        weights = hp.observations(*fields, float(ETA), 0., 1., .125, float(horizon))[0]
        d, score = fields[1][:, 0], fields[2][:, 0]
        prev = batch.bounds()[0]
        offset = 0
        for slot, count in enumerate(SIZES):
            rows = ((float(weights[j]), [float(d[j])], [float(score[j])])
                    for j in range(offset, offset+count))
            msg = batch.summarize(slot, rows)
            digest.update(msg)
            check(batch.add(msg), "fresh slot")
            offset += count
            m = MISSING[slot]
            check(batch.missing == m, "missing count")
            lo, hi = batch.bounds()[0]
            check(prev[0] <= lo <= hi <= prev[1], "nested intervals")
            widths[m].append(float(hi-lo))
            certified[m] += int(lo > batch.rounding_error or hi < -batch.rounding_error)
            prev = lo, hi
        value = batch.estimate()[0]
        check(prev == (value, value), "closed interval")
        opposite += int(float(value)*population < 0)
    return dict(horizon=horizon, seed=seed, digest=digest.hexdigest(),
                median_width={m: median(v) for m, v in widths.items()},
                certified=certified, complete_opposite=opposite)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sampled_root", type=Path)
    hp = source(parser.parse_args().sampled_root)
    print(json.dumps(dict(n=N, trials=TRIALS, sizes=SIZES, numpy=np.__version__,
                          results=[measure(hp, h, 876210+h) for h in (4, 64, 256)]),
                     indent=2))
