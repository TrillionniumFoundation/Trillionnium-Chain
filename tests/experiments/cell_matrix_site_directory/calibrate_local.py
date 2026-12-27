"""Regenerate the archive-only selector with no access to usage logs."""
from placement import Planner,Profile,KINDS,STATIC
from time import process_time_ns,monotonic_ns
import argparse
import json
from pathlib import Path


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("out",type=Path)
    d=cli.parse_args().out
    d.mkdir()
    for kind in KINDS:
        p=Profile(kind)
        t=monotonic_ns()
        c=process_time_ns()
        planner=Planner(p)
        key,cards=planner.calibrate()
        cost=[process_time_ns()-c,monotonic_ns()-t]
        print(kind,key,cost,flush=True)
        for v in (*STATIC,key):
            print(v,cards[v],round(sum(cards[v][:2])+cards[v][2]/planner.den),flush=True)
        with (d/f"{kind}.json").open("x") as f:
            json.dump(dict(selected=key,scale=planner.den,ns=cost,cards=cards),f,separators=(",",":"))
            f.write("\n")
        del planner,p


if __name__=="__main__":
    main()
