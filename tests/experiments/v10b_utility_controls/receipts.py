"""Collect the two source declarations and a byte pin for every archived input used."""
import argparse
from pathlib import Path
import sys
from pinned import HERE, Inputs, compact, digest
from observations import ATTEMPTS


def receipt(main,candidate):
    sources = [Inputs(root) for root in (main,candidate)]
    primary = sources[0]
    for key in ("evaluation_a-plan","evaluation_b-plan","useful-output-events","useful-output-accounting",
                "report"):
        primary.archive(key)
    for name in ATTEMPTS:
        primary.archive(name+"-result")
        if name!="stale_retry_A":
            for tag in ("tasks","model","observation"):
                primary.archive(name+"-consumer-"+tag)
    for name in ("evaluation-bundle","calibration","model","report","train",
                 "evaluation_a","evaluation_b","consumer","evaluation_a-result",
                 "evaluation_b-result","consumer-result"):
        primary.data(name)
    return dict(files=primary.catalog(),scope=[q.scope() for q in sources],
                controls=digest((HERE/"controls.json").read_bytes()),
                observations=digest((HERE/"observations.json").read_bytes()))


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("main",type=Path)
    p.add_argument("candidate",type=Path)
    args = p.parse_args()
    sys.stdout.buffer.write(compact(receipt(args.main.resolve(),args.candidate.resolve())))
