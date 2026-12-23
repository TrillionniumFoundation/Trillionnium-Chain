#!/usr/bin/env python3
"""Verify copied evidence bytes and parse prior logs; this script executes no tests."""
import hashlib
import json
import re
import tarfile
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_HEAD = "a5c88c2d22a23b5a613ad8369684fb3bd09b8362"
COUNTS = [("ci-ingress",17),("project-boundary",28),("source-negative",10),("applicability",42),("current-view",1)]
def digest(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
_compressed_cache = {}
def read_bytes(relative):
    path = ROOT / relative
    if path.exists():
        return path.read_bytes()
    assert relative == "original/source-inputs.json", relative
    if relative not in _compressed_cache:
        archive = ROOT / "original-transfer.tar.gz"
        assert digest(archive.read_bytes()) == {
            "bytes":2942301,
            "sha256":"cd366306595d653b4bea7a763e320e946f51ebd852c153e509b9b6ccbb00398a"}
        with tarfile.open(archive, "r:gz") as handle:
            matches = [m for m in handle.getmembers() if m.name == relative]
            assert len(matches) == 1 and matches[0].isfile()
            _compressed_cache[relative] = handle.extractfile(matches[0]).read()
    return _compressed_cache[relative]
def read_json(relative):
    return json.loads(read_bytes(relative))
def write_json(relative,value):
    p=ROOT/relative
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")

manifest=read_json("remote-transfer-manifest.json")
for relative,record in manifest["payload_files"].items():
    assert digest(read_bytes(relative))==record,relative
summary=read_json("original/summary.json")
assert digest((ROOT/"original/summary.json").read_bytes())["sha256"]=="ba1367b9f3d2cd470d8c669646aa1675f978feb5750b705294c10a282517d095"
assert summary["expected_head"]==summary["observed_head"]==EXPECTED_HEAD
assert summary["result"]=="PASS" and summary["exit_code"]==0
assert summary["tests_executed"]==summary["expected_test_count"]==98
assert summary["fixed_commit_validation_performed"] is True
assert summary["plan_only"] is False
assert summary["initial_worktree_clean"] is True
for field in ("failed_stages","nonzero_exit_stages","not_run_stages","missing_required_fixtures"):
    assert summary[field]==[],field
for field in ("cryptographic_acceptance_claimed","hosted_ci_claimed","native_qualification_claimed","production_acceptance_claimed"):
    assert summary[field] is False,field
plan=read_json("original/plan.json")
assert [(s["name"],s["expected_count"]) for s in plan["stages"]]==COUNTS
assert [(s["name"],s["expected_count"]) for s in summary["stages"]]==[("preflight",0)]+COUNTS
assert plan["expected_test_count"]==98
snapshot=read_json("original/source-inputs.json")
snapshot_identity=digest(read_bytes("original/source-inputs.json"))
assert snapshot_identity["sha256"]==summary["source_manifest_sha256"]
assert len(snapshot)==54245
assert sum(v["state"]=="materialized" for v in snapshot.values())==14554
assert sum(v["state"]=="absent" for v in snapshot.values())==39691
assert all(v["git_blob"]==v["tree_blob"] for v in snapshot.values() if v["state"]=="materialized")
reviewed=read_json("original/reviewed-inputs.json")
assert len(reviewed)==58
for relative,record in reviewed.items():
    raw=(ROOT/"inputs"/relative).read_bytes()
    assert digest(raw)=={k:record[k] for k in ("bytes","sha256")},relative
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    assert blob==record["git_blob"]==snapshot[relative]["git_blob"]==snapshot[relative]["tree_blob"],relative
    assert snapshot[relative]["sha256"]==record["sha256"],relative
    assert snapshot[relative]["state"]=="materialized",relative
assert digest((ROOT/"runner/run_final_source_gates.py").read_bytes())=={
    "bytes":30722,"sha256":"1cc5a1e1a52d816873000e9da4733e4445cf2c3243d87d701e3e07ca47f95221"}

all_entries=[]
stage_records=[]
line_re=re.compile(r"^(test_[^\s]+) \(([^)]+)\) \.\.\. (.+)$")
ran_re=re.compile(r"^Ran ([0-9]+) tests? in ([0-9.]+)s$")
for index,stage in enumerate(summary["stages"]):
    name=stage["name"]
    assert stage==read_json("original/"+name+".json"),name
    assert stage["result"]=="PASS" and stage["exit_code"]==0,name
    assert stage["launch_error"] is None and stage["timed_out"] is False,name
    assert stage["validation_errors"]==[],name
    assert stage["source_manifest_sha256_after"]==snapshot_identity["sha256"],name
    logs={}
    for stream in ("stdout","stderr"):
        relative="original/"+name+"."+stream
        raw=(ROOT/relative).read_bytes()
        assert digest(raw)=={k:stage[stream+"_identity"][k] for k in ("bytes","sha256")},relative
        assert Path(stage[stream]).name==name+"."+stream
        logs[stream]=raw.decode("utf-8")
    if name=="preflight":
        preflight=json.loads(logs["stdout"])
        assert preflight["result"]=="PASS" and preflight["remote_policy_mutated"] is False
        assert not logs["stderr"]
        continue
    prior=plan["stages"][index-1]
    assert stage["command"]==prior["command"],name
    assert stage["environment"]==prior["environment"],name
    assert stage["expected_test_ids"]==prior["expected_test_ids"],name
    lines=(logs["stdout"]+logs["stderr"]).splitlines()
    entries=[]
    reported=[]
    for line in lines:
        m=line_re.fullmatch(line)
        if m:
            short,displayed,status=m.groups()
            test_id=displayed if displayed.endswith("."+short) else displayed+"."+short
            entries.append({"displayed_id":displayed,"id":test_id,"short_name":short,"status":status})
            continue
        m=ran_re.fullmatch(line)
        if m:
            reported.append(int(m.group(1)))
            continue
        assert not line.strip() or set(line)=={"-"} or line=="OK", (name,line)
    assert entries==stage["actual_tests"]["entries"],name
    assert [x["id"] for x in entries]==prior["expected_test_ids"],name
    assert len(entries)==stage["expected_count"] and reported==[len(entries)],name
    assert all(x["status"]=="ok" for x in entries),name
    assert stage["actual_tests"]["reported_counts"]==reported
    assert stage["actual_tests"]["failure_headers"]==[]
    assert stage["actual_tests"]["terminal_ok"] is True
    assert lines[-1]=="OK"
    stage_records.append({
        "name":name,"expected_count":len(entries),"actual_count":len(entries),
        "passed":len(entries),"skipped":0,"failed":0,"errors":0,
        "exit_code":stage["exit_code"],"command":stage["command"],
        "stdout":"original/"+name+".stdout","stderr":"original/"+name+".stderr",
        "ordered_ids_match_plan":True,"entries":entries
    })
    all_entries.extend([{"stage":name,**e} for e in entries])
assert len(all_entries)==98 and len({e["id"] for e in all_entries})==98

tool_response=read_json("transport/original-job-output-response.json")
runtime=json.loads(next(x["text"] for x in tool_response["content"] if x["type"]=="text"))
assert runtime["job_id"]=="1a2a2dca8fa-d253-12ed9"
runtime_ids={}
for stream in ("stdout","stderr"):
    item=runtime[stream]
    raw=bytes.fromhex(item["bytes_hex"])
    assert item["offset"]==0 and item["eof"] is True
    assert len(raw)==item["size"]==item["next_offset"]
    assert raw.decode("utf-8")==item["text"]
    path=ROOT/"runtime"/("outer-job."+stream)
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(raw)
    runtime_ids[stream]=digest(raw)
outer=json.loads(runtime["stdout"]["text"].splitlines()[-1])
assert outer["result"]=="PASS" and outer["tests_executed"]==outer["expected_test_count"]==98
assert outer["failure"] is None and runtime["stderr"]["size"]==0

roster={
    "schema":"source-gates-actual-roster-v1",
    "original_job_id":runtime["job_id"],"code_head":EXPECTED_HEAD,
    "source":"Independently parsed original completed-run stdout/stderr; no tests executed during archival.",
    "total_tests":98,"unique_test_ids":98,"passed":98,"skipped":0,"failed":0,"errors":0,
    "stages":stage_records,
}
write_json("actual-roster.json",roster)
tsv="stage\tstatus\ttest_id\n"+"".join(e["stage"]+"\t"+e["status"]+"\t"+e["id"]+"\n" for e in all_entries)
(ROOT/"actual-roster.tsv").write_text(tsv,encoding="utf-8")
receipt={
    "schema":"source-gates-archive-verification-v1",
    "checked_utc":datetime.now(timezone.utc).isoformat(),
    "result":"ARCHIVE_VERIFIED_ORIGINAL_RUN_PASS",
    "code_head":EXPECTED_HEAD,"code_tree":summary["observed_tree"],
    "original_job_id":runtime["job_id"],
    "original_started_utc":summary["started_utc"],"original_finished_utc":summary["finished_utc"],
    "original_tests_executed":98,"tests_executed_during_archival":0,
    "original_passed":98,"original_skipped":0,"original_failed":0,
    "original_nonzero_exit_stages":[],"original_not_run_stages":[],
    "original_receipt_count":23,"verified_transfer_payload_files":len(manifest["payload_files"]),
    "exact_input_count":58,"exact_input_bytes":sum(x["bytes"] for x in reviewed.values()),
    "reviewed_input_bytes_and_committed_blob_ids_match":True,
    "full_tracked_path_identity_snapshot":snapshot_identity,
    "full_snapshot_storage":{"archive":"original-transfer.tar.gz","member":"original/source-inputs.json","expanded_duplicate_retained":False},
    "committed_paths":54245,"materialized_paths":14554,"absent_paths":39691,
    "all_materialized_paths_recorded_committed_blob_match":True,
    "source_snapshot_digest_identical_after_all_six_stages":True,
    "runner":summary["runner_identity"],
    "runtime_original_stdout_stderr":runtime_ids,
    "source_files_changed_by_archival":False,
    "desktop_HEAD_or_index_changed_by_archival":False,
    "archive_operation_git_metadata_unchanged":manifest["archive_operation_git_metadata_unchanged"],
    "excluded_original_files":manifest["excluded_original_files"],
    "original_run_physical_git_index_snapshot_available":False,
    "all_repository_source_bytes_archived":False,
    "limitations":[
        "The full source-inputs.json is a complete tracked-path identity snapshot, not a tarball of all repository file contents. The exact bytes of all 58 reviewed inputs are archived.",
        "39691 committed paths were explicitly recorded absent in the original sparse checkout. This run is not whole-repository materialization or whole-project native qualification.",
        "The raw committed-tree file remains unchanged at its recorded desktop path with bytes/SHA256; no original-run physical .git/index snapshot was produced.",
        "No native, HIA, hosted-CI, production or cryptographic acceptance is claimed by these source gates.",
        "The archive verifies source stability as recorded by the original runner and exact current copies of its 58 input files; it does not rerun that runner."
    ]
}
write_json("archive-verification.json",receipt)
print(json.dumps({"result":receipt["result"],"original_passed":98,"original_skipped":0,"original_failed":0,
                  "archival_test_executions":0,"exact_inputs":58,"tracked_paths":len(snapshot),
                  "stages":[{"name":s["name"],"passed":s["passed"],"skipped":s["skipped"]} for s in stage_records]},sort_keys=True))
