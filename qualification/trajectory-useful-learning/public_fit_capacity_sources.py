"""Local tree inventory. No candidate Rust file contents, owner authority or network."""
import json
import os
import subprocess

from public_native_fit import ROOT,SOURCE,CLASSES,require,unique
import public_native_fit_run as first


CONFIG = "b4eb8cbd6e744b267624edb3116860833052ba65"
CACHED = {
    "main":"660e56ddb933c9a30740599d86ea932d07dc6f5e",
    "native":"3c6d6da586a1bad0d72612fc9495b2b8ea934548",
    "feature/chain-hia-native":"37a69c71be77a5c253ab2247f7b4fa1f84b97aab",
    "feature/chain-trace-useful-learning-20261214":"f1c354e86cd016b27ef607189ad21142ce8a0ef1",
    "docs/chain-cell-online-review-20261213-f14e":"eaa41d970db3858e153211c3082ecb6fc032641c",
    "qrr":"f11f84e83efb62e46dd8e1b23fc58fb041af00ec",
}


def read(*args):
    return subprocess.check_output(["git","-C",ROOT,*args],env=dict(os.environ,GIT_NO_LAZY_FETCH="1"),
                                   stderr=subprocess.DEVNULL,timeout=40)


def classify(inventory,files):
    roots = {x["path"]+"/src/":x["module"] for x in inventory["packages"] if x["module"] in CLASSES}
    require(set(roots.values())==set(CLASSES),"class map")
    found = {}
    for path,oid in files:
        if not path.endswith(".rs") or path.endswith("/tests.rs") or "/tests/" in path:
            continue
        owner = [label for root,label in roots.items() if path.startswith(root)]
        if owner:
            require(len(owner)==1 and path not in found,"ambiguous path")
            found[path] = (oid,owner[0])
    return found


def trees(commit):
    return tuple(read("rev-parse","--verify",commit+":"+key).decode().strip()
                 for key in ("config","trillionnium/crates"))


def snapshot(config,crates):
    inventory = json.loads(read("show",config+":portability-inventory-v1.json"),object_pairs_hook=unique)
    files = []
    for entry in read("ls-tree","-r","-z",crates).split(b"\0"):
        if entry:
            meta,name = entry.split(b"\t",1)
            mode,kind,oid = meta.split()
            if kind==b"blob" and mode in (b"100644",b"100755"):
                files.append(("trillionnium/crates/"+name.decode("utf-8"),oid.decode("ascii")))
    return classify(inventory,files)


def compare(before,after):
    prior = {oid for oid,label in before.values()}
    fresh = set(after)-set(before)
    retained = set(after)&set(before)
    changed = sum(before[p][0]!=after[p][0] for p in retained)
    return dict(paths=len(after),removed=len(set(before)-set(after)),new_paths=len(fresh),
                modified=changed,unchanged=len(retained)-changed,
                changed_class=sum(before[p][1]!=after[p][1] for p in retained),
                new_paths_unseen_blob=sum(after[p][0] not in prior for p in fresh),
                counts={name:sum(label==name for oid,label in after.values()) for name in CLASSES},
                verified_new_independent_sources=0)


def run():
    require(trees("HEAD")== (CONFIG,first.CURRENT),"unexpected current inventory")
    base = snapshot(*trees(SOURCE))
    current = snapshot(CONFIG,first.CURRENT)
    known = {}
    fresh = set()
    for path in current.keys()-base.keys():
        fresh.add((path,*current[path]))
    for key,commit in CACHED.items():
        row = dict(commit=commit)
        try:
            config,crates = trees(commit)
            row.update(config=config,crates=crates)
            data = snapshot(config,crates)
            row.update(status="measured",metrics=compare(base,data))
            for path in data.keys()-base.keys():
                fresh.add((path,*data[path]))
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
            row.update(status="missing_local_object_or_tree")
        except (ValueError,KeyError,TypeError):
            row.update(status="incompatible_inventory")
        known[key] = row
    union = dict(new_paths=len({p for p,oid,label in fresh}),
                 new_path_blobs=len({oid for p,oid,label in fresh}),
                 paths_by_class={k:len({p for p,oid,label in fresh if label==k}) for k in CLASSES},
                 verified_new_independent_sources=0)
    return dict(source=SOURCE,union=union,base=compare(base,base),current=dict(config=CONFIG,crates=first.CURRENT,
                metrics=compare(base,current)),cached=known,live_remote=False,candidate_contents_loaded=False)
