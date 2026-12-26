"""Optional real-valued search. The accepted maps are checked with integers."""
import numpy as np
import scipy
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from maps import HERE, PAIRS, MODES, SCALES, DESIGN, examples, bound, fits, signed_inputs, sparse
from maps import earlier, check, dump, sha

# Two 257-vectors represented by nonnegative positive and negative parts,
# followed by one absolute contrast limit for each unordered class pair.
BLOCK = 514
SIZE = 2 * BLOCK + 3


def problem(mode):
    row, col, val, rhs = [], [], [], []

    def add(features, y, k, limit, constant):
        for j, value in features:
            for label, sign in ((y, -1), (k, 1)):
                if label == 0:
                    continue
                idx = (label - 1) * 257 + j
                row.extend([len(rhs)] * 2)
                col.extend([idx, BLOCK + idx])
                val.extend([sign * value, -sign * value])
        if limit:
            row.append(len(rhs))
            col.append(2 * BLOCK + PAIRS.index(tuple(sorted((y, k)))))
            val.append(limit)
        rhs.append(constant)

    for y, k in PAIRS:
        for j in range(256):
            add([(j, 1)], y, k, -1, 0)
            add([(j, 1)], k, y, -1, 0)
    for name, panel in zip(("history", "grammar"), examples()):
        if mode not in (name, "joint"):
            continue
        for y, x in panel:
            for k in range(3):
                if k != y:
                    add([(j, v) for j, v in enumerate(x) if v], y, k, int(name == "grammar"), -1)
    mat = coo_matrix((val, (row, col)), shape=(len(rhs), SIZE)).tocsr()
    return mat, rhs


def solve(mode, old):
    mat, rhs = problem(mode)
    result = linprog(np.ones(SIZE), A_ub=mat, b_ub=rhs, bounds=(0, None), method="highs-ds")
    info = dict(constraints=len(rhs), variables=SIZE, scipy_status=result.status,
                status="no accepted map", checks=[])
    if not result.success:
        return info
    raw = result.x[:BLOCK] - result.x[BLOCK:2*BLOCK]
    check(np.isfinite(raw).all(), "numerical result")
    for scale in SCALES:
        q = [round(float(x) * scale) for x in raw]
        w = [[0] * 257, q[:257], q[257:]]
        b = bound(w)
        info["checks"].append([scale, b])
        if not fits(mode, b):
            continue
        try:
            signed_inputs(w, old)
        except ValueError:
            continue
        info.update(status="found", selected_scale=scale, rows=sparse(w))
        break
    return info


def search():
    old, _ = earlier()
    return dict(design_commit=DESIGN, source=sha((HERE / "search.py").read_bytes()),
                maps=sha((HERE / "maps.py").read_bytes()), design=sha((HERE / "DESIGN.md").read_bytes()),
                scipy=scipy.__version__, numpy=np.__version__, arms={mode: solve(mode, old) for mode in MODES})


if __name__ == "__main__":
    print(dump(search()), end="")
