"""Recompute locked panels, exact power scenarios and the local inventory."""
import argparse
import json
from pathlib import Path

import public_fit_capacity as study
import public_fit_capacity_power as power
import public_fit_capacity_sources as sources
import public_fit_quality_run as previous
import public_fit_quality_seal as seal
from public_native_fit import require,HERE,unique
from public_native_fit_run import sha


PLAN = "b0e8f2327b8a18f75b316c3471587f5c833180b4"
PROTOCOL = "371ef61a9c3996020a2473acb05051be47b56ff42cf93c7e1b0dfbd95824c1e8"
PREVIOUS = "ba0a04009de5210b075b24ce05461c7171bb64dba8d80515fcbd2633f23aef78"


def scope():
    require(sha(HERE/"public_fit_capacity_protocol.md")==PROTOCOL and sha(previous.LOCK)==previous.SEALED
            and sha(HERE/"public_fit_quality_results.json")==PREVIOUS,"changed procedure")
    prior = json.loads((HERE/"public_fit_quality_results.json").read_bytes(),object_pairs_hook=unique)
    require(sha(HERE/"public_fit_quality_run.py")==prior["runner"],"scorer changed")
    return prior,{p:sha(HERE/p) for p in ("public_fit_capacity.py","public_fit_capacity_power.py",
                                          "public_fit_capacity_run.py","public_fit_capacity_sources.py")}


def run():
    prior,pins = scope()
    lock,_,new,old,groups,_ = seal.setup()
    require(seal.serialize(lock).encode()==previous.LOCK.read_bytes(),"different lock")
    pair = dict(original=old,ridge=new)
    models = {key:bundle["candidate"] for key,bundle in pair.items()}
    controls = {key:bundle["controls"][bundle["selected"]] for key,bundle in pair.items()}
    panels = {}
    for name in seal.PARTS:
        results = study.held_result(groups[name],models,controls)
        for branch,data in results.items():
            prior_branch = prior["observations"][name][branch]
            require(data[branch]["actual"]["gate"]==prior_branch["modes"]["cold"]["versus_selected"] and
                    data[branch]["oracle"]["gate"]==prior_branch["oracle"]["ceiling_comparison"],
                    "old panel changed")
        panels[name] = results
    nested,times = [],[]
    for k in range(5):
        details,timing = study.train_fold(groups["train"],groups["calibration"],new["candidate"]["base"],k)
        nested.append(details)
        times.append(timing)
    require(sum(r["holdout_rows"] for r in nested)==len(groups["train"]) and
            sum(r["holdout_files"] for r in nested)==lock["partitions"]["train"]["files"],"partition coverage")
    result = dict(schema="public-cross-fit-capacity-v1",plan=PLAN,protocol=PROTOCOL,
                  pins=pins,previous=PREVIOUS,lock=previous.SEALED,already_exposed=panels,
                  nested=nested,power=power.table(),inventory=sources.run(),
                  new_independent_files=0,qualification=False,authority=False,production=False,payment=False)
    require((prior,pins)==scope(),"scope changed")
    return result,times


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--times",type=Path,required=True)
    args = parser.parse_args()
    report,times = run()
    with args.times.open("x") as f:
        f.write(seal.serialize(times))
    print(seal.serialize(report),end="")
