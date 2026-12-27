"""Independent small-box oracle for constant routes and normalized class contrasts."""
from collections import Counter
from itertools import product

from controls import uniform
from pinned import check


def index(matrix,features):
    logits = [sum(x*y for x,y in zip(row,features,strict=True)) for row in matrix]
    return logits.index(max(logits))


def sweep():
    weights = list(product(range(-1,2),repeat=3))
    rows = list(product(range(-1,2),repeat=2))
    found = Counter()
    tied = 0
    for bias in (1,2):
        inputs = [x+(bias,) for x in rows]
        for router in product(weights,repeat=3):
            actual = {index(router,features) for features in inputs}
            expected = next(iter(actual)) if len(actual)==1 else None
            got = uniform(router,radius=1,bias=bias)
            check(expected==got, "independent route enumeration")
            found["varies" if got is None else str(got)] += 1
            if got is not None:
                tied += router.count(router[got]) > 1
    # Class contrasts fix the logits up to a shift that is common to all classes.
    normalized = {}
    groups = 0
    for classifier in product(weights,repeat=3):
        key = tuple(tuple(a-b for a,b in zip(row,classifier[0])) for row in classifier)
        labels = tuple(index(classifier,x+(1,)) for x in rows)
        if key in normalized:
            check(normalized[key]==labels,"same normalized class rows")
            groups += 1
        normalized[key] = labels
    return dict(routers=sum(found.values()),selection=dict(found),tied_winner_rows=tied,
                classifiers=len(weights)**3, contrasts=len(normalized),extra_classifiers=groups)


if __name__ == "__main__":
    import json
    print(json.dumps(sweep(),sort_keys=True))
