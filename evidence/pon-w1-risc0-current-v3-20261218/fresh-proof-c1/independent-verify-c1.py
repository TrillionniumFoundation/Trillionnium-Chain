import hashlib,json,os,pathlib,stat,subprocess,time,traceback,tarfile
root=pathlib.Path("/home/qian-qi/trnm-w1-current-v3-20261218-build-c1")
source=root/"source"
out=root/"independent-verify-c1"
out.mkdir(mode=0o700,exist_ok=False)
start=time.time_ns()
commands=[]
def sha(data): return hashlib.sha256(data).hexdigest()
def record(path):
    st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or path.is_symlink(): raise RuntimeError("not regular: "+str(path))
    data=path.read_bytes()
    after=path.lstat()
    ident=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if ident(st)!=ident(after): raise RuntimeError("changed read: "+str(path))
    return {"path":str(path),"bytes":len(data),"sha256":sha(data),"device":st.st_dev,"inode":st.st_ino,"mtime_ns":st.st_mtime_ns,"ctime_ns":st.st_ctime_ns,"mode":stat.S_IMODE(st.st_mode),"links":st.st_nlink}
def put(name,obj):
    (out/name).write_text(json.dumps(obj,sort_keys=True,indent=2)+"\n")
def capture(name,argv,required=True):
    started=time.time_ns(); tick=time.monotonic_ns()
    p=subprocess.run(argv,cwd=source,env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8","TMPDIR":str(root/"compiler-tmp-c3")},stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45)
    (out/(name+".stdout")).write_bytes(p.stdout);(out/(name+".stderr")).write_bytes(p.stderr)
    r={"name":name,"argv":argv,"returncode":p.returncode,"started_unix_ns":started,"ended_unix_ns":time.time_ns(),"elapsed_ns":time.monotonic_ns()-tick,"stdout_bytes":len(p.stdout),"stdout_sha256":sha(p.stdout),"stderr_bytes":len(p.stderr),"stderr_sha256":sha(p.stderr)}
    commands.append(r); put("commands.json",commands)
    print(json.dumps(r),flush=True)
    if required and p.returncode!=0: raise RuntimeError(name+" failed")
    return p.stdout
try:
    original=json.loads((root/"observations-c3/source-before.json").read_text())
    def check_source():
        rows=[]
        for expected in original["files"]:
            actual=record(source/expected["path"])
            if actual["bytes"]!=expected["bytes"] or actual["sha256"]!=expected["sha256"]: raise RuntimeError("source mismatch "+expected["path"])
            rows.append({"path":expected["path"],"bytes":actual["bytes"],"sha256":actual["sha256"]})
        return rows
    before=check_source();put("source-before.json",before)
    verifier=source/"formal/pon-nakamoto-v1/w1_current_v3/target/release/w1-current-v3"
    backend=pathlib.Path("/home/qian-qi/trnm-w1-current-v3-20261218-tools/r0vm")
    proof=root/"proof-c1/succinct.bin"; fixture=source/"evidence/pon-w1-full-v2-20261105"
    inputs=[verifier,backend,proof,fixture/"input.bin",fixture/"guest.bin",fixture/"header.bin",fixture/"expected-artifacts.bin",root/"proof-c1/expected-journal.bin"]
    before_tools=[record(p) for p in inputs];put("tools-inputs-before.json",before_tools)
    expected={"w1-current-v3":"10f38435d233c1901912d31e5616427831ef2f3a3fa1697e374a1b6ccf0f04a4","r0vm":"5cbe854677218af734a28f47df71daf43bf552c124a296300ef724ddb726fe6a","succinct.bin":"25111b516783f7168ad5c0e0d45bdc3c3783c5feff35e5b4762aa546897dad77","expected-journal.bin":"56a5fcd0a18fc4db36aa37583dc8f7f75fe8f811482eec36d9b7121bae6f07ee"}
    for p,row in zip(inputs,before_tools):
        if p.name in expected and row["sha256"]!=expected[p.name]: raise RuntimeError("tool/proof mismatch "+str(p))
    profile=json.loads(capture("compiled-profile",[str(verifier),"--profile"]))
    version=capture("r0vm-version",[str(backend),"--version"]).decode()
    result=json.loads(capture("independent-full-verify",[str(verifier),"--verify",str(proof),str(fixture/"header.bin"),str(fixture/"expected-artifacts.bin")]))
    native=json.loads(capture("native-original-relation",[str(verifier),"--native-once",str(fixture/"input.bin"),str(fixture/"header.bin"),str(fixture/"expected-artifacts.bin")]))
    image=capture("retained-guest-image",[str(backend),"--elf",str(fixture/"guest.bin"),"--id"]).decode()
    resources=capture("original-proof-unit-final",["/usr/bin/systemctl","--user","show","hepta-runtime-job-1a2890837e2-774e-5346","--property=Id,ActiveState,SubState,Result,ExecMainCode,ExecMainStatus,MemoryCurrent,MemoryPeak,CPUUsageNSec,CPUQuotaPerSecUSec,MemoryMax,InvocationID,ExecMainStartTimestamp,ExecMainExitTimestamp"],False).decode()
    after=check_source();put("source-after.json",after)
    after_tools=[record(p) for p in inputs];put("tools-inputs-after.json",after_tools)
    if before!=after or before_tools!=after_tools: raise RuntimeError("observed source/tools/input interval changed")
    if result.get("normal_complete_proof_verified") is not True or result.get("receipt_sha256")!=expected["succinct.bin"] or result.get("journal_sha256")!=expected["expected-journal.bin"]: raise RuntimeError("unexpected verifier result")
    summary={"schema":"TRNM-W1-CURRENT-V3-INDEPENDENT-VERIFY-OBSERVATION1","started_unix_ns":start,"ended_unix_ns":time.time_ns(),"normal_complete_proof_verified":True,"independent_process_verification_performed":True,"full_source_files_checked":len(before),"full_source_unchanged":True,"observed_tools_inputs_unchanged":True,"profile":profile,"backend_version":version,"verifier_result":result,"native_relation_result":native,"retained_guest_image_output":image,"proof_job_id":"1a2890837e2-774e-5346","prover_generated_after_new_funded_owner_prepare":False,"full_funded_owner_migrated":False,"immutable_execution_identity_attested":False,"source_arbitrary_input_equivalence_proven":False,"guest_rebuilt":False,"migration_approved":False,"current_proof_use_eligible":False,"consensus_admission":False,"post_quantum_soundness_qualified":False,"production_qualified":False}
    put("result.json",summary); print(json.dumps(summary),flush=True)
except Exception as e:
    put("failure.json",{"error":repr(e),"traceback":traceback.format_exc(),"started_unix_ns":start,"ended_unix_ns":time.time_ns(),"migration_approved":False,"current_proof_use_eligible":False,"automatic_retry":False})
    raise
finally:
    put("commands.json",commands)
    bundle=root/"proof-and-independent-verify-c1.tar.xz"
    with tarfile.open(bundle,"x:xz") as t:
        t.add(root/"proof-c1",arcname="proof-c1")
        t.add(out,arcname="independent-verify-c1")
    print(json.dumps({"bundle":str(bundle),"bytes":bundle.stat().st_size,"sha256":sha(bundle.read_bytes())}),flush=True)
