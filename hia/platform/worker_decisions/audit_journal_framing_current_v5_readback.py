"""Re-read every completed actual current Worker CLI artifact against its independent expectation."""
import argparse
import json
from pathlib import Path

from hia.platform.worker_decisions import audit_journal_framing_current_v5 as current

def verify(output,build_directory):
    output=Path(output).absolute()
    require=current.require
    q,p=current.query,current.provenance
    report_path=output/"result.json"
    raw=current.regular(report_path)
    report=json.loads(raw)
    require(report["schema"]==current.SCHEMA and report["status"]=="PASS"
            and report["historical_qualification_or_binding_invoked"] is False
            and report["synthetic_worker_observations"] is False,
            "Current actual CLI qualification is not complete")
    manifest=current.current_lock();binding=current.strict_binding()
    workers,binaries=current.bind_builds(build_directory,manifest)
    require(report["binding_before"]==report["binding_after"]==binding
            and report["workers_before"]==report["workers_after"]==binaries,
            "Current final source or executable identity differs")
    counts={"query_success":0,"query_refusal":0,"provenance_export":0,"provenance_query":0}
    success=report["query"]["successes"];refusal=report["query"]["refusals"]
    require(set(success)==set(q.SUCCESS_SCENARIOS) and set(refusal)==set(q.REFUSAL_SCENARIOS),
            "Current final query scenario roster differs")
    for name,row in success.items():
        q.validate_fixture(row["fixture"])
        require([spec[0] for spec in row["specs"]]==list(q.QUERY_NAMES)
                and set(row["observations"])==set(current.MODES),"Current query mode/spec roster differs")
        for spec in row["specs"]:
            exp=row["expectations"][spec[0]];expected=current.regular(exp["path"])
            require(current.identity(expected)==exp["identity"],"Current query expectation changed")
            paths=[]
            for mode in current.MODES:
                obs=row["observations"][mode][spec[0]]
                require(obs["name"]==spec[0] and obs["args"]==list(spec[1:3]),"Current query invocation filter differs")
                require(q.validate_observation(obs,workers[mode],returncode=0,stdout=expected,stderr=b"")==row["verified"][mode][spec[0]],"Current query observation differs")
                paths.append(Path(obs["process"]["directory"])/"stdout.raw")
                counts["query_success"]+=1
            require(current.transport.equal_files(*paths),"Current query mode bytes differ")
    for name,row in refusal.items():
        q.validate_fixture(row["fixture"])
        require(set(row["observations"])==set(current.MODES),"Current refusal mode roster differs")
        for mode in current.MODES:
            obs=row["observations"][mode]
            require(obs["name"]==name and obs["args"]==row["args"],"Current refusal invocation filter differs")
            require(q.validate_observation(obs,workers[mode],returncode=1,stdout=b"",stderr=row["diagnostic"].encode())==row["verified"][mode],"Current refusal observation differs")
            counts["query_refusal"]+=1
    successes=report["provenance"]["successes"]
    require(set(successes)==set(p.SCENARIOS),"Current final provenance scenario roster differs")
    for name,row in successes.items():
        expected=p.index.read_expectation(row)
        require(current.identity(p.jsonl_bytes(expected))==row["expected_complete_jsonl"],"Current provenance expectation changed")
        require(set(row["observations"])==set(current.MODES)
                and set(row["queries"])==set(current.MODES),"Current provenance mode roster differs")
        for mode in current.MODES:
            require(set(row["observations"][mode])==set(p.FORMATS)
                    and [obs["name"] for obs in row["queries"][mode]]==list(p.QUERY_NAMES),
                    "Current provenance format or query roster differs")
            for extension in p.FORMATS:
                verified,_=p.validate_observation(row["observations"][mode][extension],
                                                  expected,row["fixture"],workers[mode])
                require(verified==row["verification"][mode][extension],"Current provenance export verification differs")
                counts["provenance_export"]+=1
            for obs in row["queries"][mode]:
                p.validate_query(obs,workers[mode],expected)
                counts["provenance_query"]+=1
        require(current.transport.compare_success(row["observations"])==row["comparison"]
                and p.compare_queries(row["queries"])==row["query_comparison"],
                "Current provenance cross-profile bytes differ")
    require(counts=={"query_success":q.SUCCESS_INVOCATIONS,"query_refusal":q.REFUSAL_INVOCATIONS,
                     "provenance_export":p.EXPORT_INVOCATIONS,"provenance_query":p.QUERY_INVOCATIONS}
            and sum(counts.values())==report["actual_invocations"],
            "Current final invocation denominator differs")
    require(current.regular(report_path)==raw and current.strict_binding()==binding
            and current.bind_builds(build_directory,manifest)[1]==binaries,
            "Current source, binary or report changed around final readback")
    return {"schema":"trnm.worker-audit-journal-framing-current-cli-readback.v5","status":"PASS",
            "qualification_report":current.identity(raw),"source_lock":binding["source_lock"],
            "counts":counts,"actual_invocations":sum(counts.values()),
            "binaries":{mode:row["binary"] for mode,row in binaries.items()},
            "historical_qualification_invoked":False,"whole_worker_native":False,
            "readback_source":current.identity(Path(__file__).read_bytes())}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--build-directory",type=Path,required=True)
    parser.add_argument("--receipt",type=Path,required=True)
    args=parser.parse_args();result=verify(args.output,args.build_directory)
    with args.receipt.open("x") as file:json.dump(result,file,indent=2,sort_keys=True)
    print(json.dumps(result,sort_keys=True))
