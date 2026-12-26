"""Collect exact original libtest observations from the V10b workspace and one feature-off build."""
import argparse
import json
import re
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/"v10b_workspace_cpu"))
import capture as c

need = c.need
CONFIGS = dict(release="pq-release-authority-required-tests-v2",
               system="pq-system-required-tests-v1", supplement="pq-system-supplemental-tests-v1",
               tls="pq-native-tls-required-tests-v1", endpoints="pq-native-tls-endpoint-required-tests-v1",
               witness="pq-native-tls-witness-required-tests-v1")
READER = "scripts/ci/check_required_native_test.py"
SCOPE = ("hosted","production","whole_chain_pq_qualified","independent_wan","all_tests_executed")


def source_set(root):
    out = {}
    for name,short in CONFIGS.items():
        path = root/"config/pon"/(short+".json")
        out[name] = c.seal(path)
    return dict(manifests=out,reader=c.digest(root/READER))


def collect(work,output,source):
    a = Path((work/"ws-complete-a.path").read_text().strip())
    t = a/"build1"
    regs = {}
    group_rows = {}
    groups = {}
    for folder in [t/"selected-routes-a",t/"selected-cli-a"]:
        rows = c.read(folder/"rows.json")
        for row in rows:
            group = row["group"]
            need(group.isidentifier(),"group")
            e = row["executable"]
            if group not in groups:
                item = c.seal(folder/(group+".list"))
                need(regs.setdefault(e,item)==item,"one registry per executable")
                groups[group] = {k:row[k] for k in ["crate","features","executable","registry"]}
                group_rows[group] = []
            need(all(row[k] == v for k,v in groups[group].items()), "same harness")
            index = row["ordinal"]
            need(index == len(group_rows[group]) and row["present"] is True and
                 row["exit"] == row["reader_exit"] == 0,"executed")
            log = c.seal(folder/(group+"-"+str(index)+".log"))
            need(row["sha256"] == log["sha256"] and row["reader"] == dict(test=row["test"],result="PASS",
                 executed_tests=1,scope="named-libtest-execution-only"), "reader")
            group_rows[group].append([row["test"],row["elapsed_ns"],row["exit"],row["reader_exit"],log])
    owner = t/"owner-resume-a"
    owners = c.read(owner/"result.json")
    owners["record"] = c.seal(owner/"test.log")
    need(owners["log_sha256"] == owners["record"]["sha256"],"owner log")
    off = work/"no-default-tls-c"
    feature = c.read(off/"feature.json")
    steps = {}
    for key in ("build","registry","exact","reader"):
        r = c.read(off/(key+".json"))
        path = off/(key+".log")
        need(c.digest(path) == r["log_sha256"] and r["exit"] == 0,key)
        steps[key] = {k:r[k] for k in ("exit","log_sha256","elapsed_ns")}
        if key != "reader":
            argv = r["cmd"]
            need(argv[:10] == ["cargo","+1.95.0","test","--locked","--manifest-path","trillionnium/Cargo.toml",
                               "-p","trnm-pon-node","--test","pq_tls_feature_gate"] and
                 argv[10] == "--no-default-features",key)
            steps[key]["args"] = argv[11:]
        if key in ("registry","exact"):
            text = path.read_text()
            lines = text.splitlines(keepends=True)
            need(lines[1].lstrip().startswith("Running tests/pq_tls_feature_gate.rs ("),"cargo target")
            steps[key]["libtest"] = "".join(lines[2:])
        if key == "reader":
            need(c.read(path) == feature["reader"],"feature reader")
    feature["steps"] = steps
    feature["earlier"] = []
    for letter, ns in [("a",63176087710),("b",159295496182)]:
        path = t/("no-default-tls-"+letter)/"build.log"
        data = path.read_bytes()
        feature["earlier"].append(dict(exit=101,sha256=c.sha(data),bytes=len(data),
            driver_elapsed_ns=ns,disk_quota_diagnostic=b"Disk quota exceeded" in data,
            terminal=data.endswith(b'{"reason":"build-finished","success":false}\n')))
    doc = dict(revision=c.REV,inputs=source_set(source),registries=regs,groups=groups,
               feature_off=feature,owner=owners,**{k:False for k in SCOPE})
    for name,data in [("inputs",doc),*group_rows.items()]:
        payload = json.dumps(data,sort_keys=True,separators=(",",":"))+"\n"
        need(len(payload.encode()) < 220000 and not re.search(r"/(?:home|workspace|Users|tmp)/|-----BEGIN",payload),name)
        (output/(name+".json")).write_text(payload)
        print(name,len(payload))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("source",type=Path)
    args = parser.parse_args()
    collect(args.work,args.output,args.source)
