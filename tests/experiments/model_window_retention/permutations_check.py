"""Independent permutation sweep. Pass --rebuild to require a new C++17 run."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from order import matrix, sweep
from plan import HERE, check, fixture, sha


def full():
    rows = sum((w["rows"] for w in fixture.generate()[1]["windows"]), [])
    return " ".join(map(str, [r["label"] for r in rows] + sum(matrix(rows), []))) + "\n"


def run(rebuild=False):
    data = full()
    src = HERE / "independent.cpp"
    lines = HERE / "pairs.txt"
    if rebuild:
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "orders"
            subprocess.run(["c++", "-O2", "-std=c++17", "-Wall", "-Wextra", "-Werror", src, "-o", exe], check=True)
            result = subprocess.check_output([exe], input=data, text=True)
            check(result == lines.read_text(), "native order sweep")
    shared = sweep()
    out = {}
    table = [tuple(map(int, line.split())) for line in lines.read_text().splitlines()]
    check(all(v in (0, 1) and 0 <= i <= 6 and 0 <= j <= 6 and 0 <= d <= n and n > 0
              for v, i, j, n, d in table), "range")
    check(len(table) == len({(v, i, j) for v, i, j, _, _ in table}), "cell count")
    for k, name in enumerate(("concatenate", "alternate")):
        cells = [(i, j, n, d) for v, i, j, n, d in table if v == k]
        check([[i, j, d] for i, j, _, d in cells if d] == shared[name]["points"], "diagonal")
        check(sum(c for _, _, c, _ in cells) == 720**2, "full support")
        out[name] = dict(orders=720**2, positive=sum(c for _, j, c, _ in cells if j > 2),
                         new_perfect=sum(c for _, j, c, _ in cells if j == 6),
                         both_perfect=sum(c for i, j, c, _ in cells if i == j == 6))
    return dict(diagonal=shared, all_pairs=out, gram_input=sha(data.encode()),
                source=sha(src.read_bytes()), retained=sha(lines.read_bytes()))


if __name__ == "__main__":
    print(json.dumps(run("--rebuild" in sys.argv), sort_keys=True, indent=2))
