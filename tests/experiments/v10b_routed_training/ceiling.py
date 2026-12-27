"""Post-evaluation bound. Preserve all four control artifacts and expose no new candidate."""
from collections import Counter
from fractions import Fraction
from itertools import product
import json
import sys
from fit import ratio
from source_rows import HERE,Corpus,check,compact,digest,default_repo


def envelope(rows,experts,best):
    files = Counter(r["file"] for r in rows)
    wrong = Counter()
    recoverable = Counter()
    for j,row in enumerate(rows):
        if experts[best][j] != row["label"]:
            wrong[row["file"]] += 1
            if any(p[j]==row["label"] for p in experts):
                recoverable[row["file"]] += 1
    n = len(recoverable)
    maximum = sum((Fraction(k,files[f]) for f,k in recoverable.items()),Fraction())/len(files)
    # The minimum directional tail for at most n wins is attained by n wins, no losses.
    possible = len(files)>=20 and 2**n >= 80 and int(10**6*maximum)>0
    return dict(files=len(files),error_files=len(wrong),errors=sum(wrong.values()),
                recoverable_files=n,recoverable_rows=sum(recoverable.values()),max_gain=ratio(maximum),
                possible_with_label_oracle=possible,absent_winning_files=max(0,7-n))


def small():
    # Directly enumerate all assignments on a two-file example where one file has two rows.
    count = 0
    for y,z in product((0,1),repeat=2):
        rows = [dict(label=y,file="a"),dict(label=y,file="a"),dict(label=z,file="b")]
        for experts in product(tuple(product((0,1),repeat=3)),repeat=2):
            out = envelope(rows,experts,0)
            pairs = []
            for choices in product(range(2),repeat=3):
                change = [int(experts[k][i]==r["label"])-int(experts[0][i]==r["label"])
                          for i,(r,k) in enumerate(zip(rows,choices))]
                left = Fraction(change[0]+change[1],2)
                right = change[2]
                pairs.append((int(left>0)+int(right>0),(left+right)/2))
            check(max(pairs)==(out["recoverable_files"],Fraction(*out["max_gain"])) and
                  max(gain for _,gain in pairs)==Fraction(*out["max_gain"]),"group ceiling")
            count += len(pairs)
    return count


def run(repo):
    source = Corpus(repo)
    import evaluation_bundle as e
    from model_contract import load_model_bytes
    from evaluation import assess,CONTROL_ORDER
    raw = (HERE/"research-model.json").read_bytes()
    check(digest(raw)=="a6ef000b413f3a62dbe0a3783960ee25192d0a8e1df1b50024fbfd64f1ed6c52","candidate")
    model = load_model_bytes(raw)
    summary = json.loads((HERE/"allocation.json").read_bytes())["trials"][0]
    ledger = json.loads((HERE/"panels.json").read_bytes())["trials"][0]["arms"][6]
    check(ledger["artifact"]==e.artifact_id(model)==summary["artifact"],"locked choice")
    calib = source.rows("model","calibration")
    archive = json.loads(source._read("model","evaluation-bundle"))
    current = source.parent("model")
    controls = e.control_models(current,model,calib,archive["controls"]["pooled"]["base"])
    check({k:e.artifact_id(v) for k,v in controls.items()}==summary["control_artifacts"],
          "calibration controls")
    scores = {k:e.macro_accuracy(calib,e.predict_rows(controls[k],calib)) for k in CONTROL_ORDER}
    check(max(CONTROL_ORDER,key=scores.get)=="best_single"==ledger["selected"],"selected single")
    best = ledger["best_single"]
    check(controls["best_single"]["deltas"]==[model["deltas"][best]]*3,"same specialist")
    output = {}
    for key in ("evaluation_a","evaluation_b","consumer"):
        rows = json.loads(source._read("model",key))
        choices = [e.predict_rows(dict(model,deltas=[d]*3),rows) for d in model["deltas"]]
        actual = e.predict_rows(model,rows)
        check(choices[best]==e.predict_rows(controls["best_single"],rows),"same comparison")
        check(all(x in available for x,available in zip(actual,zip(*choices),strict=True)),"row support")
        result = assess(rows,actual,choices[best])
        bound = envelope(rows,choices,best)
        check(result["wins"]<=bound["recoverable_files"] and
              Fraction(result["mean_gain_numerator"],result["mean_gain_denominator"])<=
              Fraction(*bound["max_gain"]) and result["exploratory_score"]==0,"actual known scores")
        output[key]=dict(**bound,observed_wins=result["wins"],observed_losses=result["losses"])
    return dict(posthoc=True,model=ledger["artifact"],best_single=best,panels=output,
                small_assignments=small(),score_granted=False)


if __name__=="__main__":
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    args=p.parse_args()
    sys.stdout.buffer.write(compact(run(args.repo.resolve())))
