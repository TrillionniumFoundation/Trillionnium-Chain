"""Join per-case receipts, older harnesses, and V10b manifests by exact name."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import sys

import collect
from replay import raw

c = collect.c
D = collect.D
need = collect.need
P = D.parent/"v10b_provider_interop"
sys.path.insert(0,str(P))
import check_harnesses

TOTALS = dict(system=52, supplement=11, release=55, cell=22, tls=16, endpoints=8,
              tls_cli=4, tls_endpoint_cli=3, tls_witness_cli=5)
NODE = "trnm-pon-node"


def load_validator(source, doc):
    need(collect.source_set(source) == doc["inputs"],"source files")
    spec = importlib.util.spec_from_file_location("original_reader",source/collect.READER)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    return reader.validate


def registry(doc, label):
    g = doc["groups"][label]
    lines = raw(doc["registries"][g["executable"]]).decode().splitlines()
    names = [x.removesuffix(": test") for x in lines if x.endswith(": test")]
    need(len(names)==len(lines)==len(set(names))==g["registry"],"registry")
    return names


def required(doc):
    payload = {k:json.loads(raw(v)) for k,v in doc["inputs"]["manifests"].items()}
    need(set(payload)==set(collect.CONFIGS), "manifest set")
    t = payload["tls"]["scopes"]
    e = payload["endpoints"]["scopes"]
    names = dict(system=payload["system"]["tests"],supplement=payload["supplement"]["tests"],
                 release=payload["release"]["complete_release_tests"],
                 cell=[s for s in registry(doc,"cell") if "cell::pq" in s],
                 tls=t["lib"],endpoints=e["lib"],tls_cli=t["cli"],tls_endpoint_cli=e["cli"],
                 tls_witness_cli=payload["witness"]["scopes"]["cli"])
    need({k:len(v) for k,v in names.items()}==TOTALS and len(t["feature-off"])==1,"counts")
    return names,t["feature-off"][0]


def case(text,name,filtered,reader):
    body = text.splitlines()
    need([row for row in body if row.startswith("running ")] == ["running 1 test"], "invocation")
    need(re.findall(r"^test (\S+) \.\.\. ",text,re.M) == [name],"named")
    need(text.count("test result:") == 1 and
         f"test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; {filtered} filtered out;" in text,
         "passed")
    if reader:
        need(reader(body,name)==dict(test=name,executed_tests=1,result="PASS",
                                     scope="named-libtest-execution-only"),"original reader")


def feature_off(r,name,reader):
    need(r["test"] == name and r["features"] == [] and r["profile"]["test"] is True and
         r["reader"] == dict(test=name,executed_tests=1,result="PASS",scope="named-libtest-execution-only")
         and re.fullmatch("[0-9a-f]{64}",r["sha256"]),"separate binary")
    b = r["steps"]
    need(set(b)=={"build","registry","exact","reader"} and
         all(s["exit"]==0 and s["elapsed_ns"]>0 for s in b.values()),"all steps")
    need(b["build"]["args"] == ["--no-run","--message-format=json"] and
         b["registry"]["args"] == ["--","--list"] and
         b["registry"]["libtest"].strip() == name+": test\n\n1 test, 0 benchmarks" and
         b["exact"]["args"] == [name,"--","--exact","--show-output","--test-threads=1"],"feature command")
    case(b["exact"]["libtest"],name,0,reader)
    need([(x["exit"],x["disk_quota_diagnostic"],x["terminal"],x["bytes"]) for x in r["earlier"]]
         == [(101,True,True,111349),(101,False,False,118784)],"retain attempts")


def verify(doc, source=None):
    need(doc["revision"]==c.REV and all(doc[k] is False for k in collect.SCOPE),"scope")
    reader = load_validator(source,doc) if source else None
    req,excluded = required(doc)
    need(set(doc["groups"])==set(req) and len(doc["registries"])==6 and
         set(doc["registries"])=={g["executable"] for g in doc["groups"].values()},"harness count")
    node = c.read(D.parent/"v10b_workspace_cpu/workspace.json")["build"]["binaries"]["node"]
    ref = c.read(P/"records.json")
    names = set()
    overlap = 0
    elapsed = {}
    for label,expected in req.items():
        group = doc["groups"][label]
        roster = registry(doc,label)
        rows = c.read(D/(label+".json"))
        need([r[0] for r in rows] == expected and set(expected)<=set(roster),"required names")
        binary = group["executable"]
        need(re.fullmatch("[a-f0-9]{64}",binary),"digest")
        if label.endswith("_cli"):
            other = ref["targets"]["pq_"+label]
            need(binary == other["profile"]["binary"] and group["features"] == other["profile"]["features"]
                 and group["crate"] == NODE and check_harnesses.transcript(other) ==
                 {k:"ok" for k in expected},"same CLI")
            overlap += len(expected)
        elif label == "release":
            need(group["crate"]=="trnm-release-bundle" and group["features"]==["default","pq-root-v3"]
                 and len(roster)==67,"release binary")
        elif label == "cell":
            need(group["crate"]=="trnm-data-availability" and group["features"]==
                 ["default","normal-phase-observer"] and len(roster)==1132,"Cell binary")
        else:
            need(group["crate"]==NODE and binary==node["sha256"] and group["features"]==node["features"]
                 and len(roster)==1804,"node")
        for name,ns,exit_code,checked,log in rows:
            need(name not in names and type(ns) is int and ns>0 and exit_code==checked==0,"case")
            case(raw(log).decode(),name,len(roster)-1,reader)
            names.add(name)
        elapsed[label] = sum(r[1] for r in rows)
    need(len(names)==176 and excluded not in names and overlap==12,"repeat accounting")
    feature_off(doc["feature_off"],excluded,reader)
    need(doc["feature_off"]["sha256"] not in doc["registries"],"separate build")
    owners = doc["owner"]
    body = raw(owners["record"]).decode()
    cohort = [n for n in registry(doc,"system") if n.startswith("store::pq_existing_owner_tests::")]
    need(len(cohort)==6 and cohort==owners["roster"] and not names.intersection(cohort)
         and owners["sha256"]==node["sha256"] and owners["exit"]==0 and
         owners["log_sha256"]==owners["record"]["sha256"] and owners["elapsed_ns"]>0,"owner group")
    need(re.findall(r"^test (\S+) \.\.\. ok$",body,re.M)==cohort and body.count("test result:")==1
         and "test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 1798 filtered out;" in body,
         "owner execution")
    return dict(counts=TOTALS,workspace_exact=len(names),cli_previously_seen=overlap,
                feature_off_exact=1,earlier_build_exits=[x["exit"] for x in doc["feature_off"]["earlier"]],
                exact_total=177,exact_from_manifests=155,discovery_only_cell_roster=22,
                owner_group_passes=len(cohort),elapsed_ns=elapsed,
                scope="named libtest observations on one host",**{k:False for k in collect.SCOPE})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(c.read(D/"inputs.json"),args.source),sort_keys=True,indent=2))
