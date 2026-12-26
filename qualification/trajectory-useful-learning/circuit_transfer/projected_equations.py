"""Exact rational replay independent of producer code, from the public numeric packet."""
from fractions import Fraction
from pathlib import Path
import json
import struct

from projection_intake import WIDTH, DIM, Q, FLEET, require, sha, canon, decode

PACKET = "fd3689862d82af6e0522b0b435896f4636e2dd1d745342b1bc9064173aba1071"
HERE = Path(__file__).parent


def decode_moments(data, width):
    v = decode("q", DIM*(DIM+1)//2+DIM*width, data)
    g, b, off = [[0]*DIM for _ in range(DIM)], [], 0
    for i in range(DIM):
        for j in range(i+1):
            g[i][j] = g[j][i] = v[off+j]
        off += i+1
        b.append(list(v[off:off+width]))
        off += width
    return g, b


def positive(a):
    """Strict SPD via leading minors. Conservative refusal of singular PSD."""
    d = len(a)
    if any(len(z) != d for z in a) or a != [list(u) for u in zip(*a)]:
        return False
    v = [z[:] for z in a]
    denominator = 1
    for k in range(d):
        pivot = v[k][k]
        if pivot <= 0:
            return False
        for i in range(k+1, d):
            for j in range(k+1, i+1):
                f = pivot*v[i][j]-v[i][k]*v[j][k]
                v[i][j], rem = divmod(f, denominator)
                require(not rem, "minor divisibility")
        denominator = pivot
    return True


def system(z, groups, width):
    n, m = 64*len(groups), 345
    g = [[sum(v[0][i][j] for v in groups) for j in range(DIM)] for i in range(DIM)]
    b = [[sum(v[1][i][j] for v in groups) for j in range(width)] for i in range(DIM)]
    require(positive(z) and positive(g), "non-positive protection or joint Gram")
    ridge = m*sum(g[i][i] for i in range(DIM))
    mat = [[DIM*(m*g[i][j]+n*z[i][j])+(ridge if i == j else 0) for j in range(DIM)]
           for i in range(DIM)]
    return mat, [[x*DIM*m for x in row] for row in b], ridge


def exact(mat, rhs):
    """Gaussian elimination with rational entries. Pivots multiply to determinant."""
    d, k = len(mat), len(rhs[0])
    a = [list(map(Fraction, row+target)) for row, target in zip(mat, rhs, strict=True)]
    det = Fraction(1)
    for j in range(d):
        pivot = a[j][j]
        require(pivot > 0, "pivot")
        det *= pivot
        a[j] = [v/pivot for v in a[j]]
        for i in range(j+1, d):
            t = a[i][j]
            for col in range(j, d+k):
                a[i][col] -= t*a[j][col]
    x = [None]*d
    for j in reversed(range(d)):
        x[j] = [a[j][d+c]-sum(a[j][i]*x[i][c] for i in range(j+1, d)) for c in range(k)]
    require(det.denominator == 1, "nonintegral determinant")
    return int(det), x


def reconstruction(sol, det, actual):
    num = [[a*det for a in row] for row in sol]
    require(all(v.denominator == 1 for row in num for v in row), "adjugate")
    identifier = sha(canon([[[int(x) for x in row] for row in num], det]))
    q = [[round(x*Q) for x in row] for row in sol]
    flat = [v for row in q for v in row]
    digest = sha(struct.pack("<%dd" % len(flat), *(x/Q for x in flat)))
    require(identifier == actual["solution"] and actual["det_bits"] == det.bit_length()
            and tuple(flat) == decode("i", len(flat), actual["q24"]), "unmatched solution")
    return q, digest


def cases():
    b = (HERE/"projected_packet.json").read_bytes()
    require(sha(b) == PACKET, "aggregate packet")
    doc = json.loads(b)
    require(doc["fleet"] == FLEET and set(doc["domains"]) == set(WIDTH), "panel")
    for domain, width in WIDTH.items():
        panel = doc["domains"][domain]
        z = decode_moments(panel["protection"], 0)[0]
        sources = [decode_moments(raw, width) for raw in panel["statistics"]]
        require(len(sources) == 4 and set(panel["answers"]) == set("0123"), "sources")
        for h in range(4):
            for tag in ("full", "removed"):
                keep = [j for j in range(4) if j != h and (tag == "full" or j != (h+3) % 4)]
                parts = [sources[j] for j in keep]
                ans = panel["answers"][str(h)][tag]
                require(ans["n"] == len(keep)*64, "weight")
                name = domain+"_"+str(h)+"_"+tag
                yield name, z, parts, width, ans
