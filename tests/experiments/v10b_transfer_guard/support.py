"""Describe the support for length-standardized scenarios. No new outcome labels."""
import argparse
from pathlib import Path
from fractions import Fraction as F
import json
import sys

from fit_guard import BASIC,HERE,compact,default_repo,groups,ratio
from fit_menu import Corpus
from limits import bucket


def support(repo):
    train=Corpus(repo).rows("model","train")
    source=[[0]*5 for _ in range(3)]
    for indexes in groups(train):
        source[train[indexes[0]]["label"]][bucket(len(indexes))]+=1
    transfer=json.loads((BASIC/"outcomes.json").read_bytes())["files"]["transfer"]
    new=[0]*5
    for r in transfer:
        new[bucket(r[0])]+=1
    data=json.loads((HERE/"evidence.json").read_bytes())["panels"]["transfer"]
    residue=[ratio(1-F(*data[k])-F(*data["predicted"][name][1]))
             for k,name in (("raw","raw_labels"),("run","sum_labels"))]
    return dict(old=source,transfer=new,other_errors=residue)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    args=p.parse_args()
    sys.stdout.buffer.write(compact(support(args.repo.resolve())))
