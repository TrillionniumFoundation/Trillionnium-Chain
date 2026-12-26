"""Join original harness registries, completed transcripts, and a separately selected fixture."""
import argparse
from collections import Counter
import json
import re
import sys
import subprocess
from pathlib import Path
import project
from replay import raw

c = project.c
D = project.D
need = c.need
EXPORT = "export::export_ordinary_npq6_task_and_evaluator_control_material"
DURATION = "root_witness_provider_v5_native"


def registry(r):
    lines = raw(r["registry"]).decode().splitlines()
    names = [l.removesuffix(": test") for l in lines if l.endswith(": test")]
    need(len(names) == len(set(names)) == r["profile"]["registered"] == len(lines),"roster")
    return names


def transcript(r):
    names = registry(r)
    text = raw(r["execution"]).decode()
    matches = list(re.finditer(r"^test (\S+) \.\.\. ",text,re.M))
    need([m[1] for m in matches] == names and text.count("test result:") == 1 and
         text.count(f"running {len(names)} tests\n") == 1,"executed names")
    summary = re.findall(r"^test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                         r"(\d+) measured; (\d+) filtered out;",text,re.M)
    need([list(v) for v in summary] == r["summary"] and len(summary)==1 and r["exit"]==0,"exit")
    outcomes = {}
    for i,m in enumerate(matches):
        end = matches[i+1].start() if i+1<len(names) else text.index("test result:")
        block = text[m.end():end].strip().splitlines()
        if block[0].startswith("ignored, "):
            need(m[1] == EXPORT and len(block)==1,"fixture-only skip")
            outcomes[m[1]] = "ignored"
        else:
            need(block[-1]=="ok" and block.count("ok")==1, "announced end")
            outcomes[m[1]] = "ok"
    counts = Counter(outcomes.values())
    need(summary[0] == ("ok",str(counts["ok"]),"0",str(counts["ignored"]),"0","0"),"summary")
    need(0<r["elapsed_ns"] and re.fullmatch("[a-f0-9]{64}",r["profile"]["binary"]), "binary")
    return outcomes


def fixture(doc):
    prep = doc["preparation"]
    need(prep["revision"]==c.REV and prep["binary"] ==
         doc["targets"]["pq_application_local_cli"]["profile"]["binary"],"preparation executable")
    need(prep["test"]==EXPORT and prep["exit"]==0 and prep["gate"] ==
         dict(test=EXPORT,result="PASS",scope="named-libtest-execution-only",executed_tests=1),"prep")
    text = raw(prep["log"]).decode()
    need(text.count("test "+EXPORT+" ... ok\n")==1 and "1 passed; 0 failed; 0 ignored; " in text
         and "4 filtered out;" in text,"explicit export")
    need(all(prep[k] is False for k in ("paired","production","target_admitted")),"no effect")
    need([(r["name"],r["expected_success"],r["packet_bytes"]) for r in prep["cases"]] ==
         [("task",True,57412),("evaluator",True,53323),("owner-mismatch",False,57412),
          ("provider-loader",True,57412)],"fixtures")


def verify(doc,source=None):
    need(doc["commit"]==c.REV and all(doc[k] is False for k in
         ("hosted","deployment","coverage_complete","whole_chain_pq_qualified")),"scope")
    p = doc["provider"]
    need(set(p)==set(project.KEYS) and p["version"]=="3.5.9" and p["exit_code"]==0 and
         p["result"]=="PREPARED_AND_SMOKE_VERIFIED" and p["static_build"] and p["source_digest_verified"]
         and p["ml_dsa_65_sign_verify_and_wrong_message_rejection"] is True and
         p["whole_chain_quantum_security_qualified"] is False and p["production_activation"] is False,
         "provider")
    graph = c.read(D.parent/"v10b_workspace_cpu/workspace.json")["build"]
    need(graph["environment"]["TRNM_PQ_OPENSSL_SHA256"]==p["cli_sha256"],"workspace provider")
    if source:
        need(subprocess.check_output(["git","rev-parse","HEAD"],cwd=source,text=True).strip()==c.REV and
             not subprocess.check_output(["git","status","--porcelain"],cwd=source),"source")
        need(c.digest(source/"scripts/ci/prepare_pq_provider.sh")==p["preparation_script_sha256"], "script")
    cases = doc["targets"]
    need(len(cases)==23 and len({r["profile"]["binary"] for r in cases.values()})==23,"targets")
    totals = Counter()
    parts = {}
    skipped = []
    gaps = {}
    for name,r in cases.items():
        reg = r["profile"]
        need(re.fullmatch(r"\w+",name) and re.fullmatch(r"trnm-[a-z-]+",reg["crate"]),"paths")
        path = "trillionnium/crates/"+reg["crate"]+"/tests/"+name+".rs"
        need(reg["source"]==path,"test source")
        if source:
            need(c.digest(source/path)==reg["source_sha256"],"source bytes")
        observed = transcript(r)
        skipped.extend((name,k) for k,v in observed.items() if v=="ignored")
        totals.update(observed.values())
        counts = parts.setdefault(reg["crate"],Counter())
        counts.update(observed.values())
        if r["immediate_status_matches"] != len(observed):
            gaps[name] = len(observed)-r["immediate_status_matches"]
    need(totals==Counter(ok=190,ignored=1) and skipped==[("pq_application_local_cli",EXPORT)],"counts")
    need(gaps=={"pq_parent_cli":1,"pq_tls_witness_cli":1},"multiline")
    first = doc["first_timeout"]
    need(first["terminal"] is False and first["driver_limit_s"]==460 and first["target"]==DURATION,
         "original attempt")
    text = raw(first["data"]).decode()
    ann = re.findall(r"^test (\S+) \.\.\.",text,re.M)
    need("test result:" not in text and ann==registry(cases[DURATION])[:len(ann)] and
         len(ann)>0 and cases[DURATION]["elapsed_ns"]>460_000_000_000, "incomplete initial attempt")
    fixture(doc)
    if source:
        for sub in ("","-endpoint","-witness"):
            manifest = c.read(source/("config/pon/pq-native-tls"+sub+"-required-tests-v1.json"))
            cname = "pq_tls"+sub.replace("-","_")+"_cli"
            need(set(manifest["scopes"]["cli"])==set(registry(cases[cname])), "TLS CLI")
    return dict(commit=c.REV,normal_results=totals,by_crate=parts,targets=len(cases),
                incomplete_attempts=1,fixture_only_runs=1,paired_consumer_executed=False,
                archive_complete_for_selected_targets=True,whole_chain_pq_qualified=False)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    a = p.parse_args()
    print(json.dumps(verify(c.read(D/"records.json"),a.source.resolve() if a.source else None),
                     indent=2,sort_keys=True))
