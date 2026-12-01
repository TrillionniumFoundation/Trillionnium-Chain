import base64,hashlib,json,pathlib,stat,sys,time,urllib.request,zipfile
root=pathlib.Path("/tmp/chain-native-ci-6248884-d965-v2");root.mkdir(mode=0o700)
archive=root/"GITHUB_RUN_46556124107.zip"
downloaded=0
with urllib.request.urlopen(sys.stdin.read().strip(),timeout=90) as response,archive.open("xb") as output:
 while True:
  block=response.read(65536)
  if not block:break
  downloaded+=len(block);assert downloaded<=4077571
  output.write(block)
  if downloaded%524288==0:print(json.dumps(dict(downloaded_bytes=downloaded)),flush=True)
raw=archive.read_bytes()
assert len(raw)==4077571 and hashlib.sha256(raw).hexdigest()=="3c2c921609a617e9d07b5e9ab67474026eceb261c44b50374f457f8a08d82948"
material=root/"material";material.mkdir()
count=0;expanded=0;seen=set()
with zipfile.ZipFile(archive) as source:
 for info in source.infolist():
  path=pathlib.PurePosixPath(info.filename)
  assert not path.is_absolute() and all(p not in ("..",".","") for p in path.parts) and "\\" not in info.filename
  assert info.filename not in seen;seen.add(info.filename)
  mode=stat.S_IFMT(info.external_attr>>16)
  assert mode in (0,stat.S_IFREG,stat.S_IFDIR) and not info.flag_bits&1
  target=material/path
  if info.is_dir():target.mkdir(parents=True,exist_ok=True);continue
  count+=1;expanded+=info.file_size
  assert info.file_size<=64*1024*1024 and expanded<=256*1024*1024 and count<=2000
  target.parent.mkdir(parents=True,exist_ok=True)
  with target.open("xb") as output:output.write(source.read(info))
assert count==1407
native=material/"native"
def read(name):return json.loads((native/name).read_bytes())
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
run=read("RESULT.json");assert run["source_commit"]=="6248884db094d913694a8e3a535730a773a2b961" and run["all_cases_passed"]
cost=read("paid/COST.json");paid=read("paid/CURRENT.json");guard=read("paid/RUST_COST_VALIDATION.json")
refused=read("cost-refusal/NATIVE_COST_REFUSAL.json");model=read("model-refusal/REFUSAL.json")
assert guard["cost_sha256"]==digest(native/"paid/COST.json")
for name,pin in guard["validated_input_sha256"].items():
 assert digest(native/"paid"/name)==pin,name
assert paid["declared_costs"]["measurement_receipt"]==guard["cost_sha256"]
assert paid["declared_costs"]["evaluation_units"]==cost["cpu_ns"]==guard["cpu_ns"]
assert paid["current_payment"]["gross_escrow_debit"]==paid["current_payment"]["beneficiary_credit"]==2000
assert paid["remaining_native_escrow"]==0
assert paid["actual_consumer_use_verified"] is False and paid["learning_improvement_bonus"] is False and paid["chainwork_awarded"]==0
assert guard["native_binding_and_owned_statements_checked"] is True
assert guard["charged_cpu_independently_reconstructed"] is False and guard["raw_caller_wait4_timeval_available"] is False
assert refused["reason"]=="OWNED_COST_COUNTERS" and refused["python_execute_succeeded"] is True
assert refused["tampered_cpu_ns"]==refused["original_cpu_ns"]+1 and refused["reserved_units"]==2000
assert refused["costs_recorded"] is False and refused["native_fee_paid"] is False and refused["refund_issued"] is False
assert model["reserved_units"]==2000 and model["native_fee_paid"] is False
sys.path.insert(0,"/tmp/chain-native-cost-validation-20261201-d965/scripts")
import dev_circuit_evaluation as evaluator
start=time.process_time_ns();report=evaluator.verify(native/"paid");read_cpu=time.process_time_ns()-start
(root/"PAID_READBACK.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
summary=dict(schema="trnm-native-owned-binding-ci-archive-observation-v1",
 source_commit=run["source_commit"],source_tree=run["source_tree"],run_id=46556124107,job_id=142333968358,
 archive_bytes=len(raw),archive_sha256=hashlib.sha256(raw).hexdigest(),
 archive_git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+bytes([0])+raw).hexdigest(),
 archive_files=count,expanded_bytes=expanded,paid_cpu_ns=cost["cpu_ns"],paid_wall_ns=cost["wall_ns"],
 gross_development_units=2000,remaining_development_units=0,raw_reader_cpu_ns=read_cpu,
 native_cost_validation_sha256=digest(native/"paid/RUST_COST_VALIDATION.json"),
 native_elf=run["native_elf"],guard_validated_inputs=len(guard["validated_input_sha256"]),
 same_candidate_inputs_checked=True,native_development_fee_observed=True,
 rehashed_cost_rejected_before_native_charge=True,refusal_retained_reserved_units=2000,
 raw_cpu_independently_reconstructed=False,execution_authenticated=False,
 actual_consumer_use_verified=False,learning_reward_authorized=False,chainwork_awarded=0,
 production_activation=False)
(root/"OBSERVATION.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n")
parts_dir=root/"chunks";parts_dir.mkdir()
encoded=base64.b64encode(raw).decode("ascii")
parts=[]
for i in range(0,len(encoded),60000):
 path=parts_dir/f"part-{i//60000:04d}.txt";data=encoded[i:i+60000];path.write_text(data)
 parts.append(dict(path=str(path),sha256=hashlib.sha256(data.encode()).hexdigest()))
export=dict(archive_bytes=len(raw),archive_sha256=summary["archive_sha256"],
 archive_git_blob=summary["archive_git_blob"],archive_files=count,parts=parts)
(root/"EXPORT.json").write_text(json.dumps(export,sort_keys=True,indent=2)+"\n")
print(json.dumps(summary,sort_keys=True),flush=True)
