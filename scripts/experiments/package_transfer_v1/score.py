"""Recreate every candidate and choice, then evaluate untouched outer packages."""
from collections import Counter
import sys

from corpus import HERE, PLAN, canonical, digest, require
from fit import STEPS, arrays, choose, controls, factors, fit, macro, matrix, predict, np
from test_corpus import DATA, SPLIT, pinned

FILE = HERE/"transfer.jsonl"
ORDER = ("majority","centroid","ridge","parent","proposal","chosen")


def fold(index, held, part, rows):
    a,b,v,e = [[rows[i] for i in indices] for indices in part]
    parent,proposal = fit(a),fit(a+b)
    px,py = arrays(v)
    before,after = (matrix(py,predict(px,m)) for m in (parent,proposal))
    adopt = choose(before,after)
    selected = proposal if adopt else parent
    updates = [factors(np.zeros_like(parent[1]),parent[1]), factors(parent[1],proposal[1])]
    sizes = [max(map(abs,u)) for u in updates]
    # Score only after the policy has committed to a model.
    x,y = arrays(e)
    p = controls(a+b,x)
    p.update(parent=predict(x,parent),proposal=predict(x,proposal),chosen=predict(x,selected))
    require(tuple(p)==ORDER,"control roster")
    predictions = {k:"".join(map(str,z.tolist())) for k,z in p.items()}
    row = dict(fold=index, held=held, steps=STEPS, n=list(map(len,part)),
        parent=parent[2],proposal=proposal[2],max_abs_factors=sizes,
        review=[before,after],choice="Adopt" if adopt else "NoUpdate",
        artifact=selected[2]["artifact"],labels="".join(map(str,y.tolist())),
        predictions=predictions, outer={k:matrix(y,z) for k,z in p.items()})
    return row,updates


def measure(rows,folds):
    result = [fold(i,*f,rows)[0] for i,f in enumerate(folds,1)]
    return dict(design=PLAN,rows=DATA,splits=SPLIT,folds=len(result)),result


def render(report):
    header,rows = report
    return b"".join(canonical(r)+b"\n" for r in [header]+rows)


def summarize(rows):
    totals=Counter()
    print("fold choice  delta-review   "+" ".join(ORDER)+"   cost")
    for row in rows:
        first,last = row["review"]
        ms = {k:macro(row["outer"][k]) for k in ORDER}
        cost = max(ms["parent"],ms["proposal"])-ms["chosen"]
        print(row["fold"],row["choice"],f"{float(macro(last)-macro(first)):+.4f}",
              *(f"{float(v):.4f}" for v in ms.values()),f"{float(cost):.4f}")
        totals.update(ms)
        totals.update(cost=cost)
    print("Means",{k:round(float(v/len(rows)),8) for k,v in totals.items()})
    for k in ORDER:
        print(k, sum(r["predictions"][k][i]==y for r in rows for i,y in enumerate(r["labels"])))
    print("File appearances",sum(len(r["labels"]) for r in rows))
    print("Fit payloads",Counter(r[k]["dense_bytes"] for r in rows for k in ("parent","proposal")))
    print("Largest absolute factor", max(max(r["max_abs_factors"]) for r in rows))


if __name__=="__main__":
    require(sys.argv[1:] in ([],["--record"]),"usage")
    result = measure(*pinned())
    raw = render(result)
    if sys.argv[1:]:
        with FILE.open("xb") as f:
            f.write(raw)
    require(raw==FILE.read_bytes(),"replay disagreement")
    print(digest(raw))
    summarize(result[1])
