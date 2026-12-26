"""Local proof reconstruction with a deterministic exact answer on uncertainty."""
import json
from math import sqrt
from statistics import median
from time import perf_counter_ns

from projected_equations import Q, require, cases, system
from projected_audit import read_q, packet_set
from projected_witness import certified, pack


def cholesky(a, b):
    """Pure standard-library binary64 proposal. Never a verifier on its own."""
    n = len(a)
    width = len(b[0])
    l = [[0.]*n for _ in a]
    for i in range(n):
        for j in range(i+1):
            v = float(a[i][j])-sum(l[i][k]*l[j][k] for k in range(j))
            l[i][j] = sqrt(v) if i == j else v/l[j][j]
    x = [row[:] for row in b]
    for i in range(n):
        for j in range(width):
            x[i][j] = (x[i][j]-sum(l[i][k]*x[k][j] for k in range(i)))/l[i][i]
    for i in reversed(range(n)):
        for j in range(width):
            x[i][j] = (x[i][j]-sum(l[k][i]*x[k][j] for k in range(i+1, n)))/l[i][i]
    return x


def divide(x, y):
    q, r = divmod(x, y)
    require(not r, "expected exact division")
    return q


def integral(a, b):
    """Fraction-free elimination with multiple RHS, returning only rounded integers."""
    n, width = len(a), len(b[0])
    rows = [u+v for u, v in zip(a, b, strict=True)]
    prior = 1
    for i in range(n-1):
        pivot = rows[i][i]
        require(pivot > 0, "invalid leading minor")
        others = rows[i][i+1:]
        for j in range(i+1, n):
            c = rows[j][i]
            rows[j][i+1:] = [divide(pivot*x-c*y, prior) for x, y in zip(rows[j][i+1:], others)]
        prior = pivot
    det = rows[-1][n-1]
    require(det > 0, "non-positive determinant")
    out = [[0]*width for _ in a]
    for i in reversed(range(n)):
        for j in range(width):
            num = rows[i][n+j]*det-sum(rows[i][k]*out[k][j] for k in range(i+1, n))
            out[i][j] = divide(num, rows[i][i])
    for line in out:
        for i, num in enumerate(line):
            q, r = divmod(Q*num, det)
            line[i] = q+int(2*r > det or (2*r == det and q % 2))
    return out


def check(a, b, floor, q, level, supplied=None):
    if supplied is None:
        try:
            x = cholesky(a, b)
            correction = [[round(v*Q*(1 << level))-(candidate << level)
                           for v, candidate in zip(line, targets, strict=True)]
                          for line, targets in zip(x, q, strict=True)]
            proof = pack(correction, level)
        except (ArithmeticError, ValueError):
            proof = None
    else:
        proof = supplied
    if proof is not None and all(certified(a, b, floor, q, proof, level)):
        return True, False
    return integral(a, b) == q, True


def run(batch, name, supplied):
    fallback = []
    for case, data in zip(batch, supplied, strict=True):
        key, z, groups, width, _ = case
        a, b, delta = system(z, groups, width)
        q = read_q(case)
        if name == "integer":
            ok, used = integral(a, b) == q, False
        elif name == "wire":
            ok, used = check(a, b, delta, q, 16, data)
        elif name in ("local16", "local24"):
            ok, used = check(a, b, delta, q, int(name[-2:]))
        else:
            raise ValueError("unknown mode")
        require(ok, "answer mismatch")
        if used:
            fallback.append(key)
    return fallback


def main():
    batch = list(cases())
    proofs = packet_set(batch, 16)
    options = ("integer", "wire", "local16", "local24")
    rows = {name: dict(fallback=run(batch, name, proofs), ns=[]) for name in options}
    for j in range(11):
        names = options[j % 4:]+options[:j % 4]
        for name in names:
            start = perf_counter_ns()
            result = run(batch, name, proofs)
            elapsed = perf_counter_ns()-start
            require(result == rows[name]["fallback"], "changed result")
            rows[name]["ns"].append(elapsed)
    for name in options:
        rows[name].update(median_ns=median(rows[name]["ns"]), models=len(batch),
                          extra_bytes=sum(map(len, proofs)) if name == "wire" else 0)
    print(json.dumps(rows, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
