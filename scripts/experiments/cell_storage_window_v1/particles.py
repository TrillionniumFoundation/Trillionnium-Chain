"""Independent domain simulation with resampling for the all-retrieval event."""
import numpy as np

from window import Release, integer, metrics


def particle_run(rates, domains, outage, persistence, steps, size, rng):
    """Bootstrap particle filter. A zero total is a zero sample, never a retry."""
    alive = rng.random((size, domains)) >= outage
    total = 1.
    for step in range(steps):
        score = rates[alive.sum(axis=1)]
        normalizer = score.mean()
        total *= normalizer
        if normalizer == 0. or step + 1 == steps:
            break
        if persistence == 0.:
            alive = rng.random(alive.shape) >= outage
        else:
            # Multinomial parents. Mutate domain by domain using the retain
            # or redraw construction rather than powers of the count matrix.
            parents = rng.choice(size, size=size, replace=True, p=score / score.sum())
            retain = rng.random(alive.shape) < persistence
            fresh = rng.random(alive.shape) >= outage
            alive = np.where(retain, alive[parents], fresh)
    return float(total)


def repeated(release, domains, outage, persistence, shard_read, steps, size, repeats, seed):
    integer(size, 1, 1000000)
    integer(repeats, 2, 1024)
    integer(seed, 0, 2**32-1)
    exact = metrics(release, domains, outage, persistence, shard_read, steps)
    rates = np.array(exact["conditional"])
    values = np.array([
        particle_run(rates, domains, outage, persistence, steps, size, np.random.default_rng(s))
        for s in np.random.SeedSequence(seed).spawn(repeats)
    ])
    delta = values - exact["all_pass"]
    return dict(seed=seed, size=size, repeats=repeats, all_pass=exact["all_pass"],
                mean=float(values.mean()), se=float(values.std(ddof=1) / repeats**.5),
                rmse=float(np.sqrt(np.mean(delta**2))), extinct=int(np.count_nonzero(values == 0.)),
                estimates=values.tolist())


def comparison(size=2500, repeats=20):
    rows = []
    for d in (3, 6):
        for rho in (0., .90, .99):
            for a in (0, 2):
                rows.append(dict(blocks=65, group=10, parity=a, domains=d,
                                 domain_loss=.05, persistence=rho, shard_success=.98, steps=72,
                                 particle=repeated(Release(65, 10, a), d, .05, rho, .98, 72,
                                                   size, repeats, 202612250 + len(rows))))
    return dict(schema="cell-storage-window-particles-v1", numpy=np.__version__,
                scope="Resampled numerical cross-check. No elapsed operator time or live network.",
                actual_operator_hours=0, pn5_qualified=False, rows=rows)


if __name__ == "__main__":
    import json
    from pathlib import Path
    with Path("result.json").open("x") as f:
        json.dump(comparison(), f, indent=2, allow_nan=False)
        f.write("\n")
