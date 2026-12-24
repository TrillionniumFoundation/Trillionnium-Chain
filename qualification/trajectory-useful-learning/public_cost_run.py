"""Single-process Linux measurement. Requires the pinned local Hepta research tree."""
import argparse
from collections import Counter
from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
from unittest.mock import patch

import public_cost as cost
from public_cost import Meter, check
import public_observed as observed


SOURCES = {
    "attribution/__init__.py": "2419c14a1930107a7c62db621753cb0281cebef22d27e473ec9af29b12570d98",
    "attribution/retrain.py": "8f7ef7431d98ee0b5e00fc4c93498273bc17351d01719f67ac936f10620bf3ae",
    "attribution/study.py": "1e2c0e2f42e6941a0848ab9a62ef8e860c8ec9e4d718cb663f3d7283febbb286",
    "prefix.py": "e4e149a621ff11e6607d714f4b368c432955c030801713d0fcd4f3c646a471e4",
    "moments.py": "bf5ae826607a297241cf33152b600c72d86c93aa433cbe4e55cef225560f0500",
    "stream_owner.py": "39dd8e34ac147687e2e01a043a063658f618145cd206f0d6d7082943f8140785",
    "transfer.py": "94a5f5a55caf8e87cf0b87379c8de56a33c36e2912ac1fd0d2be3b76b4b86cc5",
    "freeze.json": "6ca000b06af09ff2716ffe586d6e0ea7ae561ac1f8c549525bbecb1b20d117b4",
    "inputs.json": "5fd70c6ed3758e7d7cbb5a9f705aab9a25dff802ffe643cab8404cb795c323fd",
}
BINS = ("head_contract_merge", "replay")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class Pipes:
    """Replace only the subprocess adapter and use the original packet serializer."""
    def __init__(self, encode):
        self.encode = encode
        self.counts = Counter()

    def __call__(self, binary, data):
        wire = self.encode(data)
        reply = subprocess.run([str(binary)], input=wire, capture_output=True, check=True, timeout=120)
        check(not reply.stderr and binary.name in BINS, "unexpected native protocol")
        self.counts.update(stdin_bytes=len(wire), stdout_bytes=len(reply.stdout))
        if binary.name == BINS[0]:
            self.counts.update(stat_calls=1, stat_rows=sum(len(part["rows"]) for part in data))
        else:
            self.counts.update(replay_calls=1, replay_rows=len(data["features"]))
        return json.loads(reply.stdout)

    def now(self):
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        return Meter(time.process_time_ns(), round(1e6*(children.ru_utime + children.ru_stime)),
                     time.monotonic_ns(), **self.counts)


def build_cache(contexts):
    """Trusted, round-local snapshots. The contents never cross the process boundary."""
    from attribution import retrain as fit
    import numpy as np

    cache, size = [], 0
    for engine, sources, data, stats, *_ in contexts:
        rows = {s: [] for s in sources}
        for row in data:
            rows[row.source].append(row)
        sums = {head: np.zeros_like(stats[head]) for head in fit.HEADS[1:]}
        for source in sources:
            pieces = fit.parts(rows[source])
            entry = {}
            for head in sums:
                batch = engine.statistics(pieces[head], "shard")
                sums[head] += batch
                # Back arrays with immutable bytes. Do not serialize or reopen this cache.
                entry[head] = np.frombuffer(batch.tobytes(), dtype=np.int64).reshape(batch.shape)
                size += batch.nbytes
            cache.append(entry)
        sums["reference"] = sums["after_user"] + sums["after_tool"]
        check(all(np.array_equal(sums[k], stats[k]) for k in fit.HEADS), "inconsistent totals")
    check(len(cache) == cost.N, "incomplete cache")
    return cache, size


def deletion(context, source, piece, plan):
    from attribution import retrain as fit
    import numpy as np

    engine, _, data, stats, test, *_ = context
    if piece is None:
        kept = fit.parts([row for row in data if row.source != source])
        counts = {head: engine.statistics(kept[head], "retrained") for head in fit.HEADS}
    else:
        counts = {k: stats[k]-piece[k] for k in fit.HEADS[1:]}
        counts["reference"] = counts["after_user"] + counts["after_tool"]
    weights = {k: fit.solve(counts[k]) for k in fit.HEADS}
    predictions = {}
    for head in fit.HEADS:
        if plan is None:
            predictions[head] = engine.score(weights[head], test, "retrained")
        else:
            rows, active, take = plan[head]
            compact = engine.score(weights[head], rows, "retrained")
            expanded = np.full(len(test), -1, dtype=np.int64)
            expanded[active] = compact[take]
            predictions[head] = expanded
    selected = fit.route(test, predictions)
    # Fixed shapes and dtype within each position. Exact byte equality, no score tolerance.
    decisions = b"".join(selected[k].tobytes() for k in ("candidate", "reference"))
    heads = tuple(np.asarray(weights[k], dtype=np.int64).tobytes() for k in fit.HEADS)
    return selected, (decisions, heads)


def measure(pipes, contexts, roster, method, cache, order, expected):
    from attribution import retrain as fit, study

    start = pipes.now()
    scores = [{k: study.accuracy(pred[k], target, groups) for k in study.ROLES}
              for *_, pred, target, groups in contexts]
    before = {k: study.margins(scores, k) for k in study.MODELS}
    total = sum(len(c[4]) for c in contexts)
    effects = {k: [[], []] for k in study.MODELS}
    plans = [({h: cost.replay_plan(c[4], h) for h in fit.HEADS} if method == "share" else None)
             for c in contexts]
    records, prefixes = [None]*cost.N, []
    for j in order:
        i, source = roster[j]
        *_, pred, target, groups = contexts[i]
        entry = None if method == "rebuild" else cache[j]
        new, records[j] = deletion(contexts[i], source, entry, plans[i])
        for k in study.MODELS:
            macro = scores[i][k] - study.accuracy(new[k], target, groups)
            hits = int((pred[k] == target).sum()) - int((new[k] == target).sum())
            effect = study.effect(before[k], i, macro, Fraction(hits, total))
            effect.update(changed_actions=int((new[k] != pred[k]).sum()),
                          abstentions=int((new[k] == -1).sum()))
            effects[k][i].append(effect)
        prefixes.append(pipes.now() - start)

    for k, (air, retail) in effects.items():
        result = dict(full_margin_ppm=study.ppm(study.joint(before[k])),
                      domain_margins_ppm=[study.ppm(min(arms)) for arms in before[k]],
                      airline=study.summarize(air), retail=study.summarize(retail),
                      overall=study.summarize(air+retail))
        check(result == expected[k], "published aggregate mismatch")
    prefixes[-1] = pipes.now() - start
    return records, prefixes


def one_round(pipes, source, archive, build, index):
    from attribution import study

    seed = cost.SEEDS[index]
    order = cost.order(seed)
    methods = cost.METHODS[index:] + cost.METHODS[:index]
    anchor = pipes.now()
    observed.review(source, observed.Scope())
    expected = json.loads((source / "attribution/results.json").read_bytes())["models"]
    contexts = study.prepare(archive, build)
    roster = [(i, key) for i, c in enumerate(contexts) for key in c[1]]
    prepare = pipes.now() - anchor
    cache, previous, measurements = None, None, {}
    for method in methods:
        if method != "rebuild" and cache is None:
            anchor = pipes.now()
            cache, size = build_cache(contexts)
            construction = pipes.now() - anchor
        records, measurements[method] = measure(pipes, contexts, roster, method, cache, order, expected)
        if previous is None:
            previous = records
        check(records == previous, "counterfactual heads or decisions disagree")
        print(f"round {index+1} {method} complete", file=sys.stderr, flush=True)
    faults = cost.controls([r[0] for r in previous], order)
    baseline = measurements["rebuild"][-1]
    priced = {k: cost.costs(v, baseline, construction if k != "rebuild" else Meter())
              for k, v in measurements.items()}
    return dict(seed=seed, order=list(methods), prepare=asdict(prepare),
                build_cache=asdict(construction), cache_payload_bytes=size, methods=priced,
                equal_heads=3*cost.N, equal_selected_streams=2*cost.N,
                models_equal_published=True, controls=faults)


def run(source, archive, build):
    check(all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS",
              "OPENBLAS_NUM_THREADS")), "set BLAS and OMP thread limits to one")
    check(digest(Path(__file__).with_name("public_cost_protocol.md")) == cost.PROTOCOL,
          "changed experiment plan")
    check(all(digest(source / k) == v for k, v in SOURCES.items()), "changed study code or data")
    sys.path.insert(0, str(source.resolve()))
    import moments
    import numpy as np
    from attribution import study
    from threadpoolctl import threadpool_info

    check(study.HERE.parent == source.resolve(), "wrong study")
    libraries = [item for item in threadpool_info() if item["user_api"] == "blas"]
    check(libraries and all(item["num_threads"] == 1 for item in libraries), "BLAS threading")
    model = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                 if line.startswith("model name"))
    binaries = {name: digest(build / name) for name in BINS}
    host = dict(cpu=model, available_cpus=len(os.sched_getaffinity(0)), numpy=np.__version__,
                python=platform.python_version(), binaries=binaries,
                blas=[{k: item[k] for k in ("internal_api", "version", "num_threads")}
                      for item in libraries])
    pipes = Pipes(moments.encoded)
    with patch.object(moments, "native", pipes):
        rounds = [one_round(pipes, source, archive, build, i) for i in range(len(cost.SEEDS))]
    check(all(digest(build / k) == v for k, v in binaries.items()), "changed binaries")
    result = observed.prior._scope()
    result.update(schema="trajectory-useful-learning/public-deletion-local-cost-v1",
                  experiment_plan=cost.PLAN, protocol_sha256=cost.PROTOCOL, host=host,
                  hepta=observed.HEPTA, results_sha256=observed.FILES["attribution/results.json"],
                  panel=observed.Scope().panel, historical_decision="Aborted", known_excluded=358,
                  new_independent_groups=0, additional_alpha_ppm=0, new_trial_attempts=0,
                  costs=dict.fromkeys(observed.gate.COST_FIELDS), individual_values=None,
                  net_value=None, local_measurements_only=True, rounds=rounds, summary=cost.summary(rounds),
                  independent_uniform_miss={str(k): str(cost.miss_probability(cost.N, cost.SAMPLE, k))
                                            for k in (1, 5, 10)})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "archive", "build"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.archive, args.build), sort_keys=True, indent=2))
