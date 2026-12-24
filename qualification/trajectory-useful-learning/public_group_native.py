"""Local frozen-model comparison. Every alternate coalition is a research-only replay."""
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import public_cost as cost
import public_cost_run as cpu
import public_group as game
import public_group_inbox as inbox
import public_observed as observed
import public_shadow_wire as wire
from public_group import check


HERE = Path(__file__).resolve().parent
PROFILE = "4e3480a42caa70e5f28285712fd20df703b1c9e9299a14dc6a1fa4f2aed9ec32"


def validate(source, build, exe):
    check(cpu.digest(HERE/"public_group_protocol.md") == game.PROTOCOL, "wrong plan")
    check(all(cpu.digest(source/name) == value for name, value in cpu.SOURCES.items()), "Hepta drift")
    row = observed.prior._sealed("public_shadow_results.json", PROFILE)
    check(all(cpu.digest(HERE/name) == value for name, value in row["sources"].items()), "consumer drift")
    check(cpu.digest(exe) == row["executable"] and all(
        cpu.digest(build/k) == row["native_bins"][k] for k in cpu.BINS), "binary drift")
    return dict(shadow=row["executable"], **{k: row["native_bins"][k] for k in cpu.BINS})


def measurement(delta):
    return dict(**asdict(delta), cpu_ns=delta.cpu_ns, pipe_bytes=delta.pipe_bytes)


def prepare(source, archive, build, exe):
    binary = validate(source, build, exe)
    sys.path.insert(0, str(source.resolve()))
    import moments
    from attribution import study

    check(study.HERE.parent == source.resolve(), "wrong fit code")
    pipes = cpu.Pipes(moments.encoded)
    start = pipes.now()
    observed.review(source, observed.Scope())
    with patch.object(moments, "native", pipes):
        contexts = study.prepare(archive, build)
    return contexts, pipes, dict(prepare=measurement(pipes.now()-start), binary=binary)


def shadow(contexts, source, exe):
    import moments
    import numpy as np
    import prefix
    from attribution import retrain as fit

    frozen = json.loads((source/"freeze.json").read_bytes())
    weights = {c[0].domain: {k: fit.solve(v) for k, v in c[3].items()} for c in contexts}
    check(prefix.root(weights) == frozen["weights"], "unbound shadow matrix")
    calls = Counter()
    for engine, _, _, _, test, pred, *_ in contexts:
        domain = engine.domain
        matrix = weights[domain]
        features = [s.x for s in test]
        x = np.array([(*v, 1) for v in features], dtype=np.int64)
        scores = {k: x @ np.asarray(w, dtype=np.int64).T for k, w in matrix.items()}
        for role, heads in zip(wire.ROLES, wire.HEADS, strict=True):
            state = wire.package(domain, role, 1, frozen["models"], matrix,
                                 prefix.ACTIONS[domain], moments.contract(domain))
            with TemporaryDirectory() as tmp:
                root = Path(tmp)/"trial"
                wire.initialize(root, state)
                query = wire.request(state, features)
                body, _ = wire.process(exe, root, query)
            decoded = wire.decode(body, domain, len(test))
            for i, (edge, winner, logits) in enumerate(decoded):
                check(edge == (features[i][0] if len(heads) == 2 else 0)
                      and winner == (255 if pred[role][i] == -1 else pred[role][i])
                      and scores[heads[edge]][i].tolist() == logits, "frozen consumer mismatch")
            calls.update(calls=1, logits=len(test)*len(matrix[heads[0]]), rows=len(test),
                         pipe_bytes=len(query)+len(wire.READY)+len(body))
    check(calls["rows"] == 7590 and calls["calls"] == 6, "shadow coverage")
    return dict(calls)


class Regional:
    def __init__(self, context, catalogue):
        import moments
        import numpy as np
        from attribution import retrain as fit, study

        engine, _, rows, stats, test, pred, y, indices = context
        self.context = context
        self.fixed = {k: study.accuracy(pred[k], y, indices) for k in study.ROLES}
        self.plan = {k: cost.replay_plan(test, k) for k in fit.HEADS}
        self.parts = []
        slots = [[] for _ in range(2*game.N+1)]
        for row in rows:
            slot = catalogue.physical(row.source) if row.teacher == "claude" else -1
            slots[slot].append(row)
        self.increment_rows = len(rows)-len(slots[-1])
        self.base_rows = len(slots[-1])
        for slot in slots:
            by_role = fit.parts(slot)
            self.parts.append({h: engine.statistics(by_role[h], "shard") for h in fit.HEADS[1:]})
        for h in fit.HEADS[1:]:
            check(np.array_equal(sum(p[h] for p in self.parts), stats[h]), "partition mismatch")
        check(np.array_equal(sum(self.parts[-1].values()), stats["parent"]), "wrong GPT base")
        self.raw = {}
        for h, batch in fit.parts(rows).items():
            x, labels = moments.matrix(batch, len(fit.ACTIONS[engine.domain]))
            flags = np.array([0 if s.teacher == "gpt" else 1 << catalogue.physical(s.source)
                              for s in batch], dtype=np.int64)
            self.raw[h] = (x, labels, flags)
            check(np.any(flags == 0), "empty fixed head")

    def value(self, mask):
        import numpy as np
        from attribution import retrain as fit, study

        _, _, _, stats, _, pred, y, indices = self.context
        retained = {h: self.parts[-1][h] + sum(p[h] for i,p in enumerate(self.parts[:-1]) if mask >> i & 1)
                    for h in fit.HEADS[1:]}
        removed = {h: stats[h]-v for h,v in retained.items()}
        output, (_, weights) = cpu.deletion(self.context, None, removed, self.plan)
        retained["reference"] = sum(retained.values())
        for h, raw in zip(fit.HEADS, weights, strict=True):
            x, labels, flags = self.raw[h]
            keep = (flags & ~mask) == 0
            design = x[keep]
            direct = fit.matrices(design.T @ design, labels[keep].T @ design)
            check(np.array_equal(retained[h], direct)
                  and np.asarray(fit.solve(direct), dtype=np.int64).tobytes() == raw, "direct matrix mismatch")
        if mask == game.FULL:
            check(all(np.array_equal(pred[k], output[k]) for k in study.MODELS), "full mismatch")
        if mask == 0:
            check(np.array_equal(pred["parent"], output["reference"]), "GPT base mismatch")
        return {k: study.accuracy(output[k], y, indices) for k in study.MODELS}


def evaluate(contexts, catalogue, source, exe, pipes):
    import moments
    from attribution import study

    start = pipes.now()
    consumer = shadow(contexts, source, exe)
    stop = pipes.now()
    consumer.update(cpu_ns=(stop-start).cpu_ns, wall_ns=(stop-start).wall_ns)
    measurements = dict(consumer=consumer)
    tables = {role: {k: {} for k in ("joint_margin", *wire.DOMAINS)} for role in study.MODELS}
    with patch.object(moments, "native", pipes):
        models = [Regional(c, catalogue) for c in contexts]
        check(tuple(c[0].domain for c in contexts) == wire.DOMAINS, "wrong domain order")
        controls = [max(m.fixed["reference"], m.fixed["parent"])+f
                    for m,f in zip(models, study.FLOORS, strict=True)]
        summary = dict(base_rows=sum(m.base_rows for m in models),
                       incremental_rows=sum(m.increment_rows for m in models),
                       empty_added_slots=sum(not p.rows for p in catalogue.packets))
        measurements["shards"] = measurement(pipes.now()-stop)
        check(measurements["shards"]["stat_rows"] == 7725, "shard coverage")
        masks = game.design()
        for kind, subset in (("canonical", masks[:64]), ("extra_splits", masks[64:])):
            start = pipes.now()
            for mask in subset:
                scores = [m.value(mask) for m in models]
                for key, metrics in tables.items():
                    for d, values in zip(wire.DOMAINS, scores, strict=True):
                        metrics[d][mask] = values[key]
                    metrics["joint_margin"][mask] = min(v[key]-c for v,c in zip(scores, controls, strict=True))
            measurements[kind] = measurement(pipes.now()-start)
            check(measurements[kind]["replay_calls"] == 6*len(subset), "missing replay")
            print(kind, "completed", len(subset), file=sys.stderr, flush=True)
    start = pipes.now()
    result = {role: {key: game.compare(values) for key, values in models.items()}
              for role, models in tables.items()}
    measurements["comparison"] = measurement(pipes.now()-start)
    return result, summary, measurements
