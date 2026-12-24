"""Recover only previously used public snippets. Newer Rust blobs stay unopened."""
from collections import defaultdict
import json

import public_fit_window as w
import public_fit_capacity_sources as refs
import public_fit_quality_run as quality
import public_native_fit as raw
import public_inputs_v1 as v1
import public_inputs_v2 as v2
import public_inputs_v3 as v3
import public_inputs_v4 as v4
import public_inputs_v5 as v5
from public_native_fit import HERE,SOURCE,CLASSES,require,identity,unique
from public_native_fit_run import sha
from evaluation_bundle import partition_manifest
from experiments.model_loop import corpus


CAPACITY = "193ac3b8215680b0364a81534812da9c8136903ca3fe1f518df5f0380a2e90ef"


def public_prior():
    encoded = v1.load()
    clear = v2.extension()|v3.extension()|v4.extension()|v5.extension()
    require(len(encoded)==358 and len(clear)==23073 and
            encoded.isdisjoint(w.encode(x) for x in clear),"denied identities")
    return encoded,clear


def selected():
    require(sha(quality.LOCK)==quality.SEALED,"changed public training plan")
    lock = json.loads(quality.LOCK.read_bytes(),object_pairs_hook=unique)
    data = corpus(SOURCE)
    for key,expected in lock["partitions"].items():
        rows = [r for r in data if r["split"]==key]
        manifest = partition_manifest(rows)
        require((manifest["tasks_digest"],len(rows),len(manifest["groups"]))==
                (expected["tasks_digest"],expected["rows"],expected["files"]),"original partition")
    require(len(data)==sum(p["rows"] for p in lock["partitions"].values()) and
            len(data)==len({r["source_content_sha256"] for r in data})==len({r["id"] for r in data}),
            "old source completeness")
    return {r["id"]:r for r in data}


def metadata():
    previous = HERE/"public_fit_capacity_results.json"
    require(sha(previous)==CAPACITY,"inventory identity")
    report = json.loads(previous.read_bytes(),object_pairs_hook=unique)
    require(refs.run()==report["inventory"],"incomplete inventory")
    old = refs.snapshot(*refs.trees(SOURCE))
    blocked = set()
    for data in [old,refs.snapshot(refs.CONFIG,refs.first.CURRENT),
                 *(refs.snapshot(*refs.trees(commit)) for commit in refs.CACHED.values())]:
        blocked.update((path,oid) for path,(oid,_) in data.items())
    unknown = {oid for path,oid in blocked}-{oid for oid,_ in old.values()}
    active = json.loads(refs.read("show",refs.CONFIG+":portability-inventory-v1.json"),object_pairs_hook=unique)
    packages = tuple(sorted((x["path"]+"/src/",x["module"]) for x in active["packages"] if x["module"] in CLASSES))
    return old,blocked,frozenset(unknown),packages


def duplicates(entries):
    stats = {}
    for role in ("task","normalized","tokens","features"):
        groups = defaultdict(list)
        for path,label,fields in entries:
            groups[fields[role]].append((path,label))
        stats[role] = dict(unique=len(groups),extra_occurrences=len(entries)-len(groups),
                           multiple_paths=sum(len({p for p,_ in group})>1 for group in groups.values()),
                           multiple_classes=sum(len({label for _,label in group})>1 for group in groups.values()))
    return stats


def split_overlap(admitted,original):
    values = {}
    for role in ("normalized","tokens","features"):
        entries = [(original[fields["task"]]["split"],fields[role]) for _,_,fields in admitted]
        memberships = defaultdict(set)
        for label,token in entries:
            memberships[token].add(label)
        values[role] = dict(distinct_across_partitions=sum(len(labels)>1 for labels in memberships.values()),
            rows_matching_train_or_calibration={name:sum(current==name and
                not {"train","calibration"}.isdisjoint(memberships[token]) for current,token in entries)
                for name in ("evaluation_a","evaluation_b","consumer")})
    return values


def reconstruct():
    encoded,clear = public_prior()
    old,blocked,unknown,packages = metadata()
    original = selected()
    all_entries = []
    admitted = []
    history = {entry for path,oid in blocked for entry in w.labels(path,oid)}
    version_scope = tuple(sorted((SOURCE,*refs.CACHED.values())))
    controls = None
    for path,(oid,module) in sorted(old.items()):
        body = raw.git(path)
        require(w.blob(body)==oid,"old object identity")
        history.add(("file",w.digest("file",identity(body))))
        recovered = raw.recover(path)
        seen = set()
        for piece in w.pieces(SOURCE,path,body):
            task,text,words,vector = piece
            require(task not in seen and recovered[task]==text.encode("utf8"),"source position")
            seen.add(task)
            fields = dict(w.marks(piece))
            history.update(fields.items())
            entry = path,module,fields
            all_entries.append(entry)
            if task in original:
                row = original[task]
                require(row["file"]==path and row["source_content_sha256"]==fields["normalized"]
                        and row["x"]==list(vector) and module==CLASSES[row["label"]],"original sample")
                admitted.append(entry)
                if controls is None and 100<=len(text.encode())<=3000 and text.isascii() and len(words)>=4:
                    controls = path,body,text.encode(),module
        require(seen==set(recovered),"incomplete recovery")
    before,after = duplicates(all_entries),duplicates(admitted)
    require(len(all_entries)==before["task"]["unique"] and controls is not None and
            len(admitted)==len(original)==before["normalized"]["unique"]==after["normalized"]["unique"],
            "not the original deduplication")
    archive = w.Archive(encoded,clear,frozenset(history),unknown,version_scope,packages,False)
    require(archive.count()<=w.gate.MAX_EXPOSURE_ROOTS,"history capacity")
    measurements = dict(old_files=len(old),active_files=len({p for p,_,_ in admitted}),
                        all_pieces=len(all_entries),selected=len(admitted),before=before,after=after,split_overlap=split_overlap(admitted,original),
                        public_encoded=len(encoded),public_raw=len(clear),all_known=archive.count(),
                        tags={k:sum(kind==k for kind,value in history) for k in w.TAGS},
                        unknown_content_objects=len(unknown),prior=archive.root())
    return archive,measurements,controls
