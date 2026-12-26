"""Replay the full-feature CPU, semantics and measured growth receipts together."""
import argparse
import base64
import gzip
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zlib
import capture as c

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_original_cpu"))
from verify import dispatch, NAMES
need = c.need
GROWTH = ("store::growth::tests::scale_observation::"
          "native_growth_v2_fixed_owner_account_history_scale_observation")
ENV = {"CARGO_BUILD_JOBS":"2","CARGO_INCREMENTAL":"0","RUST_TEST_THREADS":"1","CI":"true",
       "TRNM_PQ_OPENSSL_VERSION":"3.5.9","OPENSSL_STATIC":"1",
       "TRNM_PQ_OPENSSL_SHA256":"dd33cefe10ad43221e6bc5f21c54ba9a1233b92d9625832743b34285be6b68ce"}
FILTER = {"node":1803,"m06":209}
GRID = [(n,h) for n in (64,1024,16384) for h in (0,16,128)]
FEATURES = {"node":["default","pq-native-openssl","pq-root-v3"],
            "m06":["default","pq-native-openssl"]}


def raw(record):
    x = zlib.decompress(base64.b64decode(record["data"],validate=True))
    need(c.sha(x) == record["sha256"] and len(x) == record["size"],"raw identity")
    return x


def build(r, source=None):
    need(r["commit"] == c.REV and r["workflow"] == c.DIGEST and r["hosted"] is False and
         r["production"] is False, "scope")
    need(r["early_refusal"] == dict(missing=c.HISTORY, registry=1, semantic=1,
         restored_blob="461e6816b89323c7ffc899a11dd21a9300c838d1"), "sparse refusal")
    need(set(r["steps"]) == set(c.BLOCKS) and r["exits"] == {k:0 for k in c.COUNTERS}, "steps")
    if source:
        need(subprocess.check_output(["git","rev-parse","HEAD"],cwd=source,text=True).strip() ==
             c.REV and not subprocess.check_output(["git","status","--porcelain"],cwd=source),
             "clean V10b")
        need({k:c.sha(v.encode()) for k,v in c.steps(source).items()} == r["steps"],"body")
        need(c.sha(gzip.decompress((source/c.HISTORY).read_bytes())) ==
             "357025f7f34769299392d01f26e33047f4b81d8e25594ef5158a474f47175865", "old roster")
    build = r["build"]
    need(build["argv"] == ("cargo +1.95.0 test --locked --manifest-path trillionnium/Cargo.toml "
        "--workspace --all-targets --all-features --no-run --message-format=json").split() and
        build["environment"] == ENV and build["compiler"].startswith("rustc 1.95.0 "), "command")
    gate = build["gate"]
    need(gate["result"] == "PASS" and gate["overflow_checks"] is True and
         gate["debug_assertions"] is True, "profile result")
    for key, tag, crate, opt in (("node","binary","trnm-pon-node","3"),
                                 ("m06","m06_binary","trnm-mvcc-fee","1")):
        exe = build["binaries"][key]
        profile = dict(debuginfo=2,debug_assertions=True,overflow_checks=True,opt_level=opt,test=True)
        need(exe["features"] == gate["features_by_crate"][crate] == FEATURES[key] and
             exe["sha256"] == gate[tag+"_sha256"] and re.fullmatch("[0-9a-f]{64}",exe["sha256"]) and
             exe["profile"] == profile and gate[key+"_opt_level"] == opt, "ELF projection")
        if key == "m06":
            need(build["m06_dependency"] == dict(profile,test=False),"dependency profile")


def logged(r, name, crate, group=None, source=None):
    need((r["test"],r["crate"],r["group"]) == (name,crate,group), "test identity")
    count = 4 if name == GROWTH else 3
    need(r["codes"] == [0]*count and all(type(x) is int for x in r["codes"]), "execution status")
    need(r["gate"] == dict(result="PASS",executed_tests=1,test=name,
                            scope="named-libtest-execution-only"),"reader status")
    data = raw(r["log"])
    text = data.decode()
    start = "test "+name+" ... "
    need(text.count("running 1 test\n") == text.count(start) == text.count("test result:") == 1,
         "single transcript")
    need(re.search(r"^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; " +
                   str(FILTER[crate])+r" filtered out;",text,re.M), "complete-workspace outcome")
    if source:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp)/"transcript.log"
            log.write_bytes(data)
            reader = subprocess.check_output([sys.executable,"-B","scripts/ci/check_required_native_test.py",
                                              str(log),"--test",name],cwd=source)
            need(json.loads(reader) == r["gate"],"original reader")
    return [line for line in data.split(start.encode(),1)[1].splitlines(True) if line.startswith(b"{")]


def cpu(rows, source=None):
    need(len(rows) == len(NAMES), "CPU selectors")
    paid = []
    for r, name, labels in zip(rows,NAMES,([False,True],[True],[],[])):
        recs = list(map(json.loads,logged(r,name,"node",source=source)))
        need(len(recs) == 3*len(labels),"diagnostics")
        for i,auth in enumerate(labels):
            out = dispatch(*recs[3*i:3*i+3])
            need(out["authenticated"] is auth, "backend sequence")
            paid.append(out)
    need(len({(v["state"],v["parent"]) for v in paid}) == 1, "same fixture")
    return paid


def semantic(s, source=None):
    sel = s["selection"]
    need(sel["result"] == "PASS" and sel["selected_count"] == 69 and
         sel["registry_counts"] == {k:n+1 for k,n in FILTER.items()}, "roster counts")
    need(s["prechecks"] == {"elf-before":["node\t0","m06\t0"],
                           "registry":["m06\t0\t0","node\t0\t0"]}, "ELF and registry exits")
    reg = {k:raw(v) for k,v in s["registries"].items()}
    names = {k:re.findall(r"^([\w:]+): test$",v.decode(),re.M) for k,v in reg.items()}
    need({k:len(set(a)) for k,a in names.items()} == sel["registry_counts"] and
         all(len(a) == len(set(a)) for a in names.values()), "registries")
    chosen = []
    expected = [5,6,3,2,7,6,2,1,3,34]
    need([len(g["tests"]) for g in sel["groups"]] == expected,"group sizes")
    for group in sel["groups"]:
        crate, tests = group["crate"],group["tests"]
        need(all(n in names[crate] for n in tests), "membership")
        chosen.extend((test,crate,group["group"]) for test in tests)
    need(len(set((t,k) for t,k,_ in chosen)) == len(s["tests"]) == 69, "selected roster")
    if source:
        body = c.steps(source)["semantic-b"].split("<<'PYREGISTRY'\n",1)[1].split("\nPYREGISTRY",1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/c.SEM
            root.mkdir()
            for k,data in reg.items():
                (root/(k+"-registry.log")).write_bytes(data)
            env = dict(os.environ,GITHUB_WORKSPACE=str(source),TRNM_CI_RECEIPT_DIR=tmp)
            check = subprocess.check_output([sys.executable,"-I","-B","-c",body],cwd=source,env=env)
            need(json.loads(check) == sel and (root/"selected-tests.tsv").read_text() ==
                 "".join(f"{k}\t{g}\t{t}\n" for t,k,g in chosen),"workflow selection")
    for record,tup in zip(s["tests"],chosen):
        logged(record,*tup,source=source)
    return {g["group"]:len(g["tests"]) for g in sel["groups"]}


def med(values):
    need(len(values) == 8 and all(type(i) is int and i >= 0 for i in values), "interval")
    return sorted(values)[3:5]


def growth(g, source=None):
    run, obs = g["run"], g["observation"]
    need(run["reader_tests"] == 48 and run["checks"] == ["native_exit","execution_reader",
         "observation_reader","binary_reader"],"growth checks")
    lines = logged(run,GROWTH,"node",source=source)
    need(len(lines) == 785 and len(b"".join(lines)) == 478776, "growth line count")
    need(obs["result"] == "COMPLETE_LOCAL_OBSERVATION" and obs["schema"] ==
         "native-growth-fixed-owner-scale-readback-v3", "v3 only")
    need(all(obs[x] is False for x in ["production_activation","public_network_ready",
         "native_stage_cpu_measurements_available","throughput_qualified"]) and obs["p99_ns"] is None,
         "observation scope")
    need([obs[k] for k in ("completed_cohorts","measured_native_blocks","cancelled_admissions",
         "cold_reopens","returned_native_stages")] == [9,72,9,9,153] and
         obs["returned_native_outcomes"] == {"accepted":144,"rejected":9},"returns")
    files = ["run.jsonl"]+[f"cohort-a{a}-h{h}.jsonl" for a,h in GRID]
    need(set(files) == set(g["series"]) and len(obs["cohorts"]) == 9,"data files")
    series = {k:raw(g["series"][k]) for k in files}
    need(obs["files"] == [dict(file=k,bytes=len(v),sha256=c.sha(v)) for k,v in series.items()],
         "reader files")
    first,last = series["run.jsonl"].splitlines(True)
    merged = first + b"".join(series[k] for k in files[1:]) + last
    need(merged == b"".join(lines),"ordered raw transcript agreement")
    if source:
        with tempfile.TemporaryDirectory() as tmp:
            for k,v in series.items():
                (Path(tmp)/k).write_bytes(v)
            check = subprocess.check_output([sys.executable,"-B","scripts/ci/check_growth_scale_observation.py",
                                            tmp],cwd=source)
            need(json.loads(check) == obs,"full repository observation check")
    result = []
    for (a,h), fname, item in zip(GRID,files[1:],obs["cohorts"]):
        rows = list(map(json.loads,series[fname].splitlines()))
        completed = [r for r in rows if r["event"] == "measurement_completed"]
        returns = [r for r in rows if r["event"] == "native_stage_returned"]
        need(len(returns) == 17 and [r["accepted"] for r in returns] == [True]*16+[False],
             "per-cohort outcomes")
        need([r["sample"] for r in completed] == list(range(8)) and all(
             r["complete_state_reference_equal"] is True and r["p99_ns"] is None and
             r["history_blocks_before"] == h+i and r["history_blocks_after"] == h+i+1 and
             r["accounts"] == a and r["actual_witness_owners"] == obs["fixed_witness_owners"]
             for i,r in enumerate(completed)), "sample history")
        for i,r in enumerate(completed):
            for j,kind in enumerate(("admission","activation")):
                returned = returns[2*i+j]
                need(returned["native_stage"] == r["native_"+kind] and
                     returned["block"] == r["block"] and returned["operation"] == kind,
                     "native return")
        adm = [r["native_admission"] for r in completed]
        act = [r["native_activation"]["wall_ns"] for r in completed]
        total = [v["wall_ns"] for v in adm]
        pre = [v["before_persistence_offset_ns"] for v in adm]
        sql = [v["persistence_and_readback_wall_ns"] for v in adm]
        tail = [v["before_commit_to_return_wall_ns"] for v in adm]
        need(all(x+y+z == t for x,y,z,t in zip(pre,sql,tail,total)), "wall partition")
        need((a,h) == (item["accounts"],item["warmup_history_blocks"]) and
             item["admission_median_interval_ns"] == med(total) and
             item["cold_reopen_wall_ns"] == rows[-1]["cold_reopen_wall_ns"] and
             item["p99_ns"] is None, "cohort")
        result.append(dict(accounts=a, history=h, admission=med(total),activation=med(act),
                           admission_plus_activation=med([x+y for x,y in zip(total,act)]),
                           pre_persistence=med(pre),persistence_readback=med(sql),tail=med(tail),
                           cold_reopen=item["cold_reopen_wall_ns"],
                           cancellation=returns[-1]["native_stage"]["wall_ns"]))
    return result


def summary(source=None):
    w,s,g = [c.read(HERE/(n+".json")) for n in ("workspace","semantics","scale")]
    build(w,source)
    return dict(commit=c.REV, cpu=cpu(w["cpu"],source),semantic=semantic(s,source),
                growth_ns=growth(g,source), named_invocations=74, hosted=False, production=False,
                throughput_qualified=False, p99_ns=None)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    args = p.parse_args()
    print(json.dumps(summary(args.source.resolve() if args.source else None),sort_keys=True,indent=2))
