"""Verify all scores and report prices, gains, unmet demands and exact coalition budgets."""
from hashlib import sha256
from pathlib import Path
import sys

from arrival_exact import PANELS,guard,body
from local_inputs import compare,inputs
from local_market import evaluate

REFERENCE = "dbd638da2a3826cf96d215a9028e1da801a838ec7e20082699e7ec683f269405"


def build(folder,panels=PANELS,extra=None):
    scores,proof = inputs(folder,panels)
    result = evaluate(scores)
    names = [("massive_local.json",REFERENCE)]
    if extra is not None:
        names.append(("massive_local_f.json",extra))
    for name,pin in names:
        witness = compare(folder/name,pin,scores)
        guard(witness==[list(r["graph"]) for r in result["development"]["best"]],"full optima")
    return dict(sources=panels,prices=result,certified=proof,
                table=sha256(body(scores)).hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(body(build(Path(sys.argv[1])))+b"\n")
