"""Run a cold V10b replica from a content identifier and exactly two site responses."""
import argparse
import itertools
import json
from pathlib import Path
import subprocess
import tempfile
import time
from bundle import META, descriptor, encode, join, need, sha, slots


def retrieve(folder,i,key):
    ix=(folder/f"{i}.index").read_bytes()
    advert=json.loads(ix)
    need(advert["id"]==key and advert["site"]==i and encode(advert)==ix,"inventory")
    raw=(folder/f"{i}.bundle").read_bytes()
    parcel=json.loads(raw)
    need(encode(parcel)==raw and descriptor(i,parcel)==advert,"pair response")
    return advert,parcel


def experiment(folder,build,key,tmp,pair):
    need(pair in list(itertools.permutations(range(3),2)),"pair")
    exe=build/"consumer"
    info=json.loads((build/"build.json").read_bytes())
    need(sha(exe.read_bytes())==info["binary"],"consumer")
    first,a=retrieve(folder,pair[0],key)
    need(join(key,[a])is None,"defer")
    second,b=retrieve(folder,pair[1],key)
    files=join(key,[a,b])
    manifest=json.loads(files["owner.json"])
    held=""
    steps=[]
    with tempfile.TemporaryDirectory(dir=tmp) as path:
        root=Path(path)
        for k in META:
            with (root/k).open("xb")as f:
                f.write(files[k])
        def observe(action,which):
            need(not (root/"receiver.sqlite").exists(),"fresh process")
            before=time.monotonic_ns()
            t=subprocess.run([exe,action,which],cwd=root,stdout=subprocess.PIPE,timeout=125,check=True)
            after=time.monotonic_ns()
            doc=json.loads(t.stdout)
            need(doc["plan"]==manifest["plan"],"plan binding")
            steps.append([action,which,after-before,doc["record"]])
        for site in pair:
            names=slots(site)
            digits="".join(k[-1] for k in names)
            for k in names:
                with (root/k).open("xb")as f:
                    f.write(files[k])
            observe("ingest",digits)
            for k in names:
                (root/k).unlink()
            held="".join(sorted(held+digits))
            observe("restore",held)
            need((steps[-1][-1]["lineage"] is not None)==(len(held)==4),"partial / complete")
    return dict(order=list(pair),offers=[first,second],build=info,metadata={k:[len(files[k]),sha(files[k])]
                for k in META},steps=steps)


def run(inbox,build,key,tmp,out):
    results=[]
    for pair in itertools.permutations(range(3),2):
        # The worker receives a fresh directory with no files for the omitted site.
        with tempfile.TemporaryDirectory(dir=tmp)as scratch:
            dst=Path(scratch)
            for site in pair:
                for suffix in ("index","bundle"):
                    name=f"{site}.{suffix}"
                    (dst/name).write_bytes((inbox/name).read_bytes())
            row=experiment(dst,build,key,tmp,pair)
            print(row["order"],row["steps"][-1][1:3],flush=True)
            results.append(row)
    with out.open("xb")as f:
        f.write(encode(dict(key=key,trials=results)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("inbox","build","out","tmp"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--key",required=True)
    a=p.parse_args()
    run(a.inbox,a.build.resolve(),a.key,a.tmp,a.out)
