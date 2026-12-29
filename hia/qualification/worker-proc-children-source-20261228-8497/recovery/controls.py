from pathlib import Path
import hashlib,json,os,re,subprocess,time
prefix=Path("/home/alex/chain-hia-worker-children-source-849732")
root=Path(str(prefix)+"-recovery-source-r1")
out=Path(str(prefix)+"-qualification-r2");out.mkdir(mode=0o700)
env=dict(os.environ,GIT_OPTIONAL_LOCKS="0",GIT_NO_LAZY_FETCH="1",GIT_TERMINAL_PROMPT="0",PYTHONDONTWRITEBYTECODE="1")
manifest=json.loads(Path(str(prefix)+"-recovered-r3/manifest.json").read_bytes())
names=sorted(set(manifest["files"])|set(manifest["ordinary_owner_sources"])|{"hia/platform/worker_proc_source_v1/source-transition.json","hia/platform/worker_proc_source_v1/source_history.py","hia/platform/node_integrated_source_v2/publish.py"})
def capture():
 return {name:{"bytes":len((raw:=(root/name).read_bytes())),"sha256":hashlib.sha256(raw).hexdigest(),"mode":(root/name).stat().st_mode&0o777} for name in names}
before=capture()
commands=[["bash","scripts/project-preflight.sh"],["python3","-B","-m","unittest","-v",*["hia.tests.test_worker_proc_children_source_history","hia.tests.test_worker_proc_arm_source_publication","hia.tests.test_worker_proc_source_publication.WorkerProcSourcePublication.test_exact_current_and_actual_parent_roundtrip","hia.tests.test_worker_proc_source_publication.WorkerProcSourcePublication.test_unrelated_current_bytes_are_not_projected","hia.tests.test_worker_proc_source_publication.WorkerProcSourcePublication.test_literal_offsets_and_hunk_roster_fail_closed","hia.tests.test_worker_proc_source_publication.WorkerProcSourcePublication.test_unknown_inverse_and_duplicate_json_key_refused","hia.tests.test_worker_proc_source_publication.WorkerProcSourcePublication.test_changed_contract_or_original_entrypoint_is_refused","hia.tests.test_node_integrated_publication_v3.IntegratedPublicationV3.test_all_nine_arm_carriers_are_required","hia.tests.test_node_integrated_publication_v3.IntegratedPublicationV3.test_generated_node_output_cannot_become_a_source","hia.tests.test_node_integrated_publication_v3.IntegratedPublicationV3.test_children_publication_cannot_be_omitted_or_partial","hia.tests.test_node_integrated_publication_v3.IntegratedPublicationV3.test_old_producers_and_transition_are_not_weakened","hia.tests.test_node_integrated_publication_v3.IntegratedPublicationV3.test_output_refusal_precedes_native_execution"]],["git","diff","--check","--",*manifest["files"]]]
rows=[]
for index,command in enumerate(commands):
 t=time.monotonic();p=subprocess.run(command,cwd=root,env=env,capture_output=True,timeout=300)
 for stream,raw in (("stdout",p.stdout),("stderr",p.stderr)):(out/f"{index}-{stream}.raw").write_bytes(raw)
 row={"command":command,"exit_code":p.returncode,"elapsed_seconds":time.monotonic()-t,"stdout":{"bytes":len(p.stdout),"sha256":hashlib.sha256(p.stdout).hexdigest()},"stderr":{"bytes":len(p.stderr),"sha256":hashlib.sha256(p.stderr).hexdigest()}}
 if index==1:
  m=re.search(rb"Ran (\d+) tests in ([0-9.]+)s",p.stderr)
  row["tests_run"]=int(m[1]) if m else None;row["unittest_seconds"]=float(m[2]) if m else None
 rows.append(row);print(json.dumps(row),flush=True)
 (out/"commands.json").write_text(json.dumps(rows,sort_keys=True,indent=2)+"\n")
 if p.returncode:break
after=capture()
result={"schema":"trnm.worker-proc-children-source-recovery-qualification.v1","root":str(root),"head":subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),"status":"PASS" if len(rows)==3 and all(x["exit_code"]==0 for x in rows) and rows[1].get("tests_run")==44 and before==after else "FAIL","test_groups":{"new_source":16,"arm_original_controls":18,"identity_original":5,"node_source":5},"source_interval_unchanged":before==after,"source_files":before,"source_patch":manifest["source_patch"],"commands":rows,"physical_arm_execution_qualified":False,"eighteen_carrier_republication_qualified":False,"node_native_republication_qualified":False}
(out/"result.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps({"result":result["status"],"source_interval_unchanged":before==after,"tests_run":rows[1].get("tests_run") if len(rows)>1 else None}),flush=True)
raise SystemExit(0 if result["status"]=="PASS" else 1)
