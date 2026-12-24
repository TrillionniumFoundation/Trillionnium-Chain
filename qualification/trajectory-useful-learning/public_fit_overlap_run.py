"""Report deletion sensitivity and public fixture overlap without scoring new material."""
from collections import defaultdict
from itertools import chain
import json

import public_fit_overlap as overlap
import public_fit_overlap_inventory as inventory
import public_fit_quality_seal as seal
import public_fit_quality_run as frozen
import public_fit_window as window
from public_native_fit import require,HERE,FORMAL,SOURCE,identity,unique,git
from public_native_fit_run import sha
from evaluation_bundle import predict_rows
import model_task_windows_oracle as fixture


PLAN = "4172298be1b5a2a3bfe9eb99ccd9b3cd24c3d26a"
PROTOCOL = "c4eaeb623eb0af715f512e7f2ded6beaec5eb7424b8401516276b21d12ab49b5"
INVENTORY = "65b4d9bda0bd9402933aff57c521cebfa5133cf32ac3af73743c7f2478c3d8eb"
PREVIOUS = "a5770b7faec447fd222981ca2bbc27357ab08f0b9b97f39dfec6fc6a8fee6d14"
QUALITY = "ba0a04009de5210b075b24ce05461c7171bb64dba8d80515fcbd2633f23aef78"


def load(path,digest):
    content = (HERE/path).read_bytes()
    require(identity(content)==digest,"prior observation")
    return json.loads(content,object_pairs_hook=unique)


def history():
    require(sha(HERE/"public_fit_overlap_protocol.md")==PROTOCOL and
            sha(frozen.LOCK)==frozen.SEALED,"different plan")
    saved = load("public_fit_overlap_inventory.json",INVENTORY)
    require(saved["program"]==sha(HERE/"public_fit_overlap_inventory.py"),"inventory program")
    old = load("public_fit_window_results.json",PREVIOUS)
    scores = load("public_fit_quality_results.json",QUALITY)
    pins = {p:sha(HERE/p) for p in ("public_fit_overlap.py","public_fit_overlap_run.py")}
    pins["model_task_windows_oracle.py"] = sha(FORMAL/"model_task_windows_oracle.py")
    return saved,old,scores,pins


def evidence(rows,prior):
    keyset = {(r["file"],r["source_content_sha256"],tuple(r["x"]),r["label"]) for r in prior}
    keys = defaultdict(set)
    content = defaultdict(set)
    vectors = defaultdict(set)
    for row in prior:
        keys["id"].add(row["id"])
        keys["source_path"].add(row["file"])
        keys["source_group"].add(identity(row["file"].encode()))
        keys["source_content_sha256"].add(row["source_content_sha256"])
        content[row["source_content_sha256"]].add(row["label"])
        vectors[tuple(row["x"])].add(row["label"])
    require(all(identity(r["source_path"].encode())==r["source_group"] and len(r["features"])==257 and
                type(r["label"]) is int and 0<=r["label"]<3 for r in rows),"source group or label")
    v = [tuple(r["features"]) for r in rows]
    return dict(rows=len(rows),per_class=[sum(r["label"]==i for r in rows) for i in range(3)],
                distinct_groups=len({r["source_group"] for r in rows}),
                same_path_content_features_label=sum((r["source_path"],r["source_content_sha256"],
                    tuple(r["features"]),r["label"]) in keyset for r in rows),
                matched={key:sum(r[key] in known for r in rows) for key,known in keys.items()},
                features_in_old=sum(x in vectors for x in v),
                features_and_label=sum(r["label"] in vectors.get(x,()) for r,x in zip(rows,v,strict=True)),
                content_and_label=sum(r["label"] in content.get(r["source_content_sha256"],()) for r in rows))


def official(saved,groups):
    files = []
    raw_hashes = {}
    for name in inventory.OFFICIAL:
        raw = git(name,"HEAD")
        versions = saved["official"][name]
        require(versions["branches"]==saved["refs"] and
                versions["object_counts"]=={window.blob(raw):saved["refs"]},"different public profile")
        files.append(json.loads(raw,object_pairs_hook=unique))
        raw_hashes[name] = identity(raw)
    historical,vector,manifest = files
    require(not historical["independent_accepted"] and not historical["prospective_accepted"] and
            not historical["production_activation"] and not historical["public_reward_eligible"],"historical")
    require(manifest["source_class"]==vector["source_class"]=="controlled-source" and
            not vector["independent_accepted"] and not vector["prospective_accepted"] and
            vector["sha256"]==raw_hashes[inventory.OFFICIAL[-1]],"window fixture identity")
    previous = list(chain.from_iterable(groups.values()))
    details = []
    for block,values in zip(manifest["windows"],vector["windows"],strict=True):
        repo = manifest["source_repository"]
        revision = fixture.source_revision(repo,block["tasks"])
        inputs = (bytes.fromhex(vector["family"]),repo,revision,block["tasks"])
        require(revision.hex()==block["source_revision"] and fixture.rows(*inputs)==values["rows"] and
                fixture.root(*inputs).hex()==block["tasks_root"],"window material")
        details.append(evidence(values["rows"],previous))
    return dict(identity=raw_hashes,historical_source=historical["source_commit"],
                historical_selection=historical["selection"],historical=evidence(historical["tasks"],previous),
                controlled=details,accepted_independent=False,new_files=0)


def measure(groups,model,scope):
    prior_vectors = {tuple(r["x"]) for k in ("train","calibration") for r in groups[k]}
    graph = overlap.components(groups)
    results = {}
    for key in seal.PARTS:
        rows = groups[key]
        result = {}
        for profile,bundle in model.items():
            chosen = predict_rows(bundle["controls"][bundle["selected"]],rows)
            fitted = predict_rows(bundle["candidate"],rows)
            removed = overlap.deletions(rows,fitted,chosen,prior_vectors)
            control = scope[key][profile]["modes"]["cold"]["versus_selected"]
            point = removed["complete"]
            require(all(point[k]==control[k] for k in ("wins","losses","cluster_gate","sign_tail")) and
                    point["mean"]==control["macro_delta"],"original score mismatch")
            pooled = overlap.aggregate(rows,fitted,chosen,graph)
            perfect = overlap.aggregate(rows,[r["label"] for r in rows],chosen,graph)
            result[profile] = dict(deletions=removed,components=pooled,perfect=perfect["statistics"])
        results[key] = result
    return results,graph[2]


def run():
    saved,prior,score,pins = history()
    lock,_,new,old,groups,_ = seal.setup()
    require(frozen.LOCK.read_bytes()==seal.serialize(lock).encode() and
            old["source_commit"]==new["source_commit"]==SOURCE,"different model or source")
    sets,graph = measure(groups,dict(original=old,ridge=new),score["observations"])
    expected = prior["registry"]["split_overlap"]["features"]["rows_matching_train_or_calibration"]
    require(all(point["deletions"]["uncertain"]==expected[part] for part,record in sets.items()
                for point in record.values()),"different repeated features")
    profiles = official(saved,groups)
    require((saved,prior,score,pins)==history(),"changed scope")
    return dict(schema="public-locked-file-sensitivity-v1",plan=PLAN,protocol=PROTOCOL,inventory=INVENTORY,
                pins=pins,previous=PREVIOUS,quality=QUALITY,components=graph,observations=sets,public=profiles,
                new_independent_files=0,qualification=False,authority=False,payment=False,production=False)


if __name__=="__main__":
    print(seal.serialize(run()),end="")
