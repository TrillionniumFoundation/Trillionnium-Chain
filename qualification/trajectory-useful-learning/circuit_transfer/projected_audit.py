"""Count coverage, bytes and repeat complete verifier calls. No network or wallet access."""
import json
from statistics import median
import sys
from time import perf_counter_ns

from projected_equations import (PACKET, Q, cases, system, exact, reconstruction, require,
                                 sha, decode)
from projected_witness import LEVELS, certified, extra, pack


def audit():
    reports = {}
    levels = {str(L): dict(models=0, columns=0, bytes=0) for L in LEVELS}
    entries = total = 0
    for key, z, groups, width, actual in cases():
        a, b, delta = system(z, groups, width)
        det, x = exact(a, b)
        q, digest = reconstruction(x, det, actual)
        total += width
        entries += len(a)*width
        info = {}
        first = None
        for level in LEVELS:
            proof = pack(extra(x, q, level), level)
            ok = certified(a, b, delta, q, proof, level)
            stat = levels[str(level)]
            stat["models"] += int(all(ok))
            stat["columns"] += sum(ok)
            stat["bytes"] += len(proof)
            if all(ok) and first is None:
                first = level
            info[str(level)] = dict(failed=[j for j, match in enumerate(ok) if not match],
                                    bytes=len(proof), sha256=sha(proof))
        reports[key] = dict(first=first, delta=delta, witnesses=info, q24=digest, width=width,
                            determinant_bits=det.bit_length(), solution=actual["solution"])
    return dict(packet=PACKET, cases=reports, coefficients=entries, columns=total, levels=levels)


def read_q(case):
    _, _, _, width, ans = case
    vals = decode("i", 16*width, ans["q24"])
    return [list(vals[i:i+width]) for i in range(0, len(vals), width)]


def packet_set(batch, level):
    data = []
    for case in batch:
        _, z, groups, width, _ = case
        a, b, _ = system(z, groups, width)
        data.append(pack(extra(exact(a, b)[1], read_q(case), level), level))
    return data


def verify(batch, proofs, level):
    matches = 0
    for case, proof in zip(batch, proofs, strict=True):
        _, z, groups, width, _ = case
        a, b, delta = system(z, groups, width)
        matches += sum(certified(a, b, delta, read_q(case), proof, level))
    return matches


def replay(batch):
    matches = 0
    for case in batch:
        _, z, groups, width, _ = case
        a, b, _ = system(z, groups, width)
        _, x = exact(a, b)
        if [[round(t*Q) for t in row] for row in x] == read_q(case):
            matches += width
    return matches


def clock():
    # Parse the common public packet once. Include matrix assembly, SPD and q24 decoding.
    batch = list(cases())
    wait = {l: packet_set(batch, l) for l in LEVELS}
    tests = [(str(l), lambda l=l: verify(batch, wait[l], l)) for l in LEVELS]
    tests.append(("rational", lambda: replay(batch)))
    hits = {name: fn() for name, fn in tests}
    times = {name: [] for name in hits}
    for r in range(7):
        for name, fn in (tests if r % 2 == 0 else reversed(tests)):
            tic = perf_counter_ns()
            count = fn()
            elapsed = perf_counter_ns()-tic
            require(count == hits[name], "non-repeatable coverage")
            times[name].append(elapsed)
    return dict(matched=hits, ns=times, median_ns={name: median(v) for name, v in times.items()})


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["clock"]), "mode")
    print(json.dumps(clock() if sys.argv[1:] else audit(), indent=2, sort_keys=True))
