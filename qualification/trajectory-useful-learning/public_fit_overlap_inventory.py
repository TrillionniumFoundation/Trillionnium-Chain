"""Inventory a separate bare tree snapshot using Git metadata and explicit profile files."""
import argparse
from collections import Counter,defaultdict
from functools import lru_cache
import json
import os
from pathlib import Path
import subprocess

import public_fit_capacity_sources as refs
import public_fit_window as window
from public_native_fit import CLASSES,require,unique,identity,SOURCE


OFFICIAL = ("config/pon/model-evidence-v3.json",
            "formal/pon-nakamoto-v1/vectors/model-task-windows-v1.json",
            "formal/pon-nakamoto-v1/vectors/model-task-windows-v1.manifest.json")
OWNER = "config/portability-inventory-v1.json"


def git(folder,*args):
    env = dict(os.environ,GIT_NO_LAZY_FETCH="1")
    env.pop("GIT_ALTERNATE_OBJECT_DIRECTORIES",None)
    return subprocess.check_output(["git","-C",folder,*args],env=env,timeout=60)


def index(folder,references):
    return git(folder,"for-each-ref","--format=%(refname:short) %(objectname) %(tree)",references)


def at_root(folder,tree):
    entries = git(folder,"ls-tree","-z",tree,OWNER,"trillionnium/crates",*OFFICIAL)
    return {path.decode():meta.split()[-1].decode() for item in entries.split(b"\0") if item
            for meta,path in [item.split(b"\t",1)]}


def mapping(folder,oid):
    path = folder/oid
    require(path.stat().st_size<=1024*1024,"oversized inventory")
    data = path.read_bytes()
    require(window.blob(data)==oid,"different inventory")
    return json.loads(data,object_pairs_hook=unique)


def additions(old,all_earlier,found):
    fresh = {(p,oid,label) for p,oid,label in found if p not in old}
    versions = defaultdict(set)
    paths = defaultdict(set)
    for p,oid,label in fresh:
        versions[p].add(oid)
        paths[oid].add(p)
    unseen = {(p,oid) for p,oid,label in fresh if oid not in all_earlier}
    return dict(new_paths=len(versions),new_paths_by_class={k:len({p for p,oid,c in fresh if c==k}) for k in CLASSES},
                new_pairs=sum(map(len,versions.values())),unique_blobs=len(paths),
                paths_with_multiple_versions=sum(len(ids)>1 for ids in versions.values()),
                same_blob_multiple_new_paths=sum(len(v)>1 for v in paths.values()),
                blobs_already_in_old_tree=len(set(paths)&all_earlier),
                paths_with_only_old_blobs=sum(ids<=all_earlier for ids in versions.values()),
                new_path_and_unseen_blob_pairs=len(unseen),
                new_path_blob_distinct_upper=min(len({p for p,oid in unseen}),len({oid for p,oid in unseen})))


SNAPSHOT = "8b8c1c36fd3559775ae663d6ef382d3908b985afaa0c16464be3d07bec4ed859"
STUDY = b"feature/chain-cell-utility-20261224-e814"
FROZEN_HEAD = b"4172298be1b5a2a3bfe9eb99ccd9b3cd24c3d26a"
FROZEN_TREE = b"9dee85d110ab47424da9d587a3981f80e9dda0f5"


def registered_heads(current):
    # Only the branch publishing this report necessarily moves. Reject every
    # substitution that does not reproduce the entire previously recorded scope.
    fixed = []
    for line in current.splitlines():
        name,commit,tree = line.split()
        if name==STUDY:
            line = b" ".join((name,FROZEN_HEAD,FROZEN_TREE))
        fixed.append(line+b"\n")
    proposed = b"".join(fixed)
    require(identity(proposed)==SNAPSHOT,"needs original archived snapshot")
    return proposed


def inventory(folder,manifests,*,registered=False):
    initial = index(folder,"refs/heads")
    heads = registered_heads(initial) if registered else initial
    if registered:
        require(git(folder,"rev-parse","--verify",FROZEN_HEAD.decode()+"^{tree}").strip()==FROZEN_TREE,
                "missing study snapshot")
    rows = [row.split() for row in heads.decode().splitlines()]
    require(rows and all(len(row)==3 for row in rows),"empty or malformed branch set")
    old = refs.snapshot(*refs.trees(SOURCE))
    prior = set(refs.read("ls-tree","-r","--format=%(objectname)",SOURCE).decode().splitlines())
    files = {p:Counter() for p in OFFICIAL}
    packages = Counter()
    crates = Counter()
    seen = set()
    fresh_per_head = Counter()
    unresolved = 0
    classes = defaultdict(set)

    @lru_cache(maxsize=32)
    def owners(oid):
        return mapping(manifests,oid)

    @lru_cache(maxsize=512)
    def tree_data(oid):
        selected = []
        for item in git(folder,"ls-tree","-r","-z",oid).split(b"\0"):
            if item:
                meta,name = item.split(b"\t",1)
                mode,kind,key = meta.split()
                if kind==b"blob" and mode in (b"100644",b"100755") and name.endswith(b".rs"):
                    selected.append(("trillionnium/crates/"+name.decode(),key.decode()))
        return selected

    for _,commit,tree in rows:
        entries = at_root(folder,tree)
        for p in files:
            if p in entries:
                files[p][entries[p]] += 1
        if OWNER not in entries or "trillionnium/crates" not in entries:
            unresolved += 1
            continue
        key = entries[OWNER]
        crate = entries["trillionnium/crates"]
        packages[key] += 1
        crates[crate] += 1
        candidate = refs.classify(owners(key),tree_data(crate))
        fresh_per_head[len(set(candidate)-set(old))] += 1
        for p,(oid,label) in candidate.items():
            classes[p].add(label)
            seen.add((p,oid,label))
    require(initial==index(folder,"refs/heads"),"snapshot changed")
    changed_paths = {p for p,oid,k in seen if p in old and oid!=old[p][0]}
    return dict(schema="public-file-branch-inventory-v1",program=refs.first.sha(Path(__file__)),
                refs=len(rows),heads_digest=identity(heads),source_commit=SOURCE,
                commits=len({commit for name,commit,tree in rows}),trees=len({tree for name,commit,tree in rows}),
                inventory_versions=dict(packages),crate_trees=len(crates),missing_inventory_or_crates=unresolved,
                official={p:dict(branches=sum(v.values()),object_counts=dict(v)) for p,v in files.items()},
                new_paths_per_ref=dict(sorted(fresh_per_head.items())),old_paths_modified=len(changed_paths),
                conflicted_class_paths=sum(len(labels)>1 for labels in classes.values()),
                union=additions(old,prior,seen),verified_new_independent_files=0,opened_candidate_rust_files=False,
                authority=False,production=False,qualification=False,payment=False)


if __name__=="__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("bare_repository",type=Path)
    arg.add_argument("manifests",type=Path)
    arg.add_argument("--registered",action="store_true")
    opts = arg.parse_args()
    print(json.dumps(inventory(opts.bare_repository,opts.manifests,registered=opts.registered),indent=2,sort_keys=True))
