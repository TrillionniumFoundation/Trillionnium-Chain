"""Finite deletion enumeration and file-feature component diagnostics."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import chain

from public_native_fit import require
from public_fit_quality import tail
from evaluation import assess


def group_scores(changes):
    groups = len(changes)
    w = sum(c>0 for c in changes)
    l = sum(c<0 for c in changes)
    mean = sum(changes,F(0))/groups if groups else None
    p = tail(w+l,w)
    return dict(groups=groups,wins=w,losses=l,mean=str(mean) if groups else None,
                sign_tail=str(p),cluster_gate=groups>=20 and mean>0 and w>l and 80*p<=1)


def individual(rows,candidate,reference):
    if not rows:
        return dict(**group_scores([]),rows=0,net_rows=0)
    gate = assess(rows,candidate,reference)
    net = sum((a==r["label"])-(b==r["label"]) for r,a,b in zip(rows,candidate,reference,strict=True))
    score = F(gate["mean_gain_numerator"],gate["mean_gain_denominator"])
    p = tail(gate["wins"]+gate["losses"],gate["wins"])
    return dict(rows=len(rows),net_rows=net,groups=gate["clusters"],wins=gate["wins"],losses=gate["losses"],
                sign_tail=str(p),mean=str(score),cluster_gate=gate["cluster_gate"])


def deletions(rows,candidate,reference,prior):
    require(len(rows)==len(candidate)==len(reference)>0,"alignment")
    uncertain = [i for i,row in enumerate(rows) if tuple(row["x"]) in prior]
    require(len(uncertain)<=12,"enumeration budget")
    cases = []
    for mask in range(1<<len(uncertain)):
        omitted = {index for j,index in enumerate(uncertain) if mask>>j&1}
        kept = [j for j in range(len(rows)) if j not in omitted]
        cases.append(individual([rows[j] for j in kept],[candidate[j] for j in kept],[reference[j] for j in kept]))
    spans = {}
    for name in ("net_rows","groups","wins","losses","mean","sign_tail"):
        values = [F(c[name]) for c in cases if c[name] is not None]
        spans[name] = [str(min(values)),str(max(values))]
    return dict(uncertain=len(uncertain),subsets=len(cases),complete=cases[0],remove_all=cases[-1],
                ranges=spans,empty=sum(not c["groups"] for c in cases),
                gate_count=sum(c["cluster_gate"] for c in cases))


def components(groups):
    connected,files = defaultdict(set),defaultdict(set)
    parts = {}
    for name,rows in groups.items():
        for row in rows:
            path,vector = row["file"],tuple(row["x"])
            require(parts.setdefault(path,name)==name,"cross-partition file")
            files[path].add(vector)
            connected[vector].add(path)
    remaining = set(files)
    seen = set()
    indices = {}
    kinds = {}
    summary = defaultdict(lambda:dict(files=0,components=0,rows=0))
    while remaining:
        pending = [min(remaining)]
        idx = len(kinds)
        paths = []
        while pending:
            path = pending.pop()
            if path not in remaining:
                continue
            remaining.remove(path)
            paths.append(path)
            indices[path] = idx
            for vector in files[path]-seen:
                seen.add(vector)
                pending.extend(connected[vector]&remaining)
        partitions = {parts[p] for p in paths}
        if not partitions.isdisjoint({"train","calibration"}):
            kind = "training_or_calibration"
        elif len(partitions)>1:
            kind = "multiple_evaluation_partitions"
        else:
            kind = "retained"
        kinds[idx] = kind
        summary[kind]["files"] += len(paths)
        summary[kind]["components"] += 1
    for row in chain.from_iterable(groups.values()):
        summary[kinds[indices[row["file"]]]]["rows"] += 1
    return indices,kinds,dict(summary)


def aggregate(rows,candidate,reference,graph):
    indices,kinds,_ = graph
    counts = defaultdict(lambda:[0,0])
    for row,a,b in zip(rows,candidate,reference,strict=True):
        dest = counts[row["file"]]
        dest[0] += int(a==row["label"])-int(b==row["label"])
        dest[1] += 1
    by_graph = defaultdict(list)
    detail = {tag:dict(rows=0,files=0,components=0) for tag in
              ("training_or_calibration","multiple_evaluation_partitions","retained")}
    for path,(net,n) in counts.items():
        idx = indices[path]
        tag = kinds[idx]
        if idx not in by_graph:
            detail[tag]["components"] += 1
        by_graph[idx].append(F(net,n))
        detail[tag]["rows"] += n
        detail[tag]["files"] += 1
    selected = [sum(changes,F(0))/len(changes) for idx,changes in by_graph.items() if kinds[idx]=="retained"]
    return dict(statistics=group_scores(selected),composition=detail)
