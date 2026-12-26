"""Sufficient integer witnesses for per-column rounding, independent of how fitting was done."""
from projected_equations import Q, require

LEVELS = (0, 4, 8, 12, 16, 20, 24, 32)


def extra(x, q, level):
    scale = 1 << level
    return [[round(a*Q*scale)-b*scale for a, b in zip(row, rowq, strict=True)]
            for row, rowq in zip(x, q, strict=True)]


def pack(c, level):
    require(level in LEVELS, "precision")
    n = level+1 if level else 0
    acc = shift = 0
    buf = bytearray()
    for row in c:
        for v in row:
            require(type(v) is int and 2*abs(v) <= 1 << level, "fraction range")
            if n:
                acc |= (v+(1 << (level-1))) << shift
                shift += n
                while shift >= 8:
                    buf.append(acc & 255)
                    acc >>= 8
                    shift -= 8
    if shift:
        buf.append(acc)
    return bytes(buf)


def unpack(data, level, rows, cols):
    require(level in LEVELS and rows > 0 and cols > 0, "precision or shape")
    n = level+1 if level else 0
    require(len(data) == (rows*cols*n+7)//8, "witness length")
    acc = shift = off = 0
    out = []
    for _ in range(rows):
        row = []
        for _ in range(cols):
            while shift < n:
                acc |= data[off] << shift
                off += 1
                shift += 8
            val = (acc & ((1 << n)-1)) - ((1 << (level-1)) if n else 0)
            require(2*abs(val) <= 1 << level, "bad fraction")
            row.append(val)
            shift -= n
            acc >>= n
        out.append(row)
    require(acc == 0 and off == len(data), "padding")
    return out


def certified(a, b, delta, q, data, level):
    """Precondition: the verifier formed (a, b, delta) with system(), including PSD checks."""
    d, cols = len(a), len(b[0])
    require(delta > 0 and len(q) == d and all(len(row) == cols for row in q)
            and all(type(x) is int and -2**31 <= x < 2**31 for row in q for x in row), "coefficients")
    c = unpack(data, level, d, cols)
    scale = 1 << level
    ok = []
    for j in range(cols):
        u = [scale*q[i][j]+c[i][j] for i in range(d)]
        residuals = [scale*Q*b[i][j]-sum(row[k]*u[k] for k in range(d)) for i, row in enumerate(a)]
        distance2 = min(scale-2*abs(row[j]) for row in c)
        if not any(residuals):
            # Exact ties must round to an even integer.
            ok.append(all(abs(c[i][j])*2 < scale or q[i][j] % 2 == 0 for i in range(d)))
        else:
            ok.append(distance2 > 0 and 4*sum(val*val for val in residuals) < (delta*distance2)**2)
    return ok
