"""Restore the complete new-path panel from the V10b Git tree without network access."""
from collections import Counter
import json
import os
from pathlib import Path

from fit_menu import CANDIDATE,ORIGIN,Corpus,check,compact,default_repo,digest,groups


def panel(src):
    from experiments import model_loop
    import evaluation_bundle as e
    check(model_loop.ROOT.resolve()==src.repo.resolve(),"original corpus binding")
    old=set(src.git("ls-tree","-r","--name-only",ORIGIN).decode().splitlines())
    previous=[]
    for tag in ("train","calibration","evaluation_a","evaluation_b","consumer"):
        previous.extend(json.loads(src._read("model",tag)))
    for i in range(1,4):
        for tag in ("train","calibration","evaluation"):
            previous.extend(json.loads(src._read("cycles","cycle-"+str(i)+"/"+tag)))
    check(all(r["file"] in old for r in previous),"historical path inventory")
    ids={r["id"] for r in previous}
    content={r["source_content_sha256"] for r in previous}
    xs={tuple(r["x"]) for r in previous}
    env=dict(GIT_NO_LAZY_FETCH="1",GIT_ALLOW_PROTOCOL="",GIT_OPTIONAL_LOCKS="0")
    saved={k:os.environ.get(k) for k in env}
    try:
        os.environ.update(env)
        rows=model_loop.corpus(CANDIDATE)
    finally:
        for k,v in saved.items():
            if v is None:
                os.environ.pop(k,None)
            else:
                os.environ[k]=v
    path=[r for r in rows if r["file"] not in old]
    fresh=[r for r in path if r["id"] not in ids and r["source_content_sha256"] not in content]
    selected=[r for r in fresh if tuple(r["x"]) not in xs]
    manifest=e.partition_manifest(selected)
    info=dict(original=ORIGIN,source=CANDIDATE,known_rows=len(previous),known_content=len(content),
              known_vectors=len(xs),full_rows=len(rows),full_files=len(groups(rows)),
              new_paths=len(groups(path)),new_path_rows=len(path),after_digest=len(fresh),
              kept=len(selected),files=len(groups(selected)),
              votes=[sum(r["label"]==k for r in selected) for k in range(3)],
              by_class=[sum(selected[g[0]]["label"]==k for g in groups(selected)) for k in range(3)],
              tasks=manifest["tasks_digest"])
    return selected,info


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=default_repo())
    _,info=panel(Corpus(p.parse_args().repo.resolve()))
    print(json.dumps(info,sort_keys=True))
