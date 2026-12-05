"""Complete native delta custody, original pure validation, and untrusted row projection."""
from __future__ import annotations
import argparse,ctypes,hashlib,json,os,re,shutil,struct,subprocess,sys,time,tomllib,traceback
from pathlib import Path
from .build import Build,HERE,REPOSITORY,identity
from hia.platform.execution_state.native_io import Session,command,decode
from hia.platform.execution_state.rust_oracle import clean_build_environment
from hia.platform.state_import_rows.qualify import Private,finish_fault,controller_deadline_probe
from hia.platform.state_import_delta.append_pipeline import append_rows

MAX_ENTRIES=1_000_000
MAX_ROWS=100_000_000
MAX_VALUE=16*1024*1024
RESERVED=(b"validator_signing_state",b"consensus_private_key",b"signer_journal",b"safety_store",b"remote_signer_watermark",b"node_commit_ledger",b"operator_recovery_key")
def need(value,message):
    if not value:raise AssertionError(message)
def run(argv,output,name,raw=None,timeout=180,env=None):
    result=subprocess.run(argv,input=raw,capture_output=True,timeout=timeout,env=env)
    (output/(name+".stdout")).write_bytes(result.stdout);(output/(name+".stderr")).write_bytes(result.stderr)
    need(result.returncode==0,(name,result.returncode,result.stderr[-3000:]));return result
def original_build(output):
    output.mkdir(mode=0o700);environment=clean_build_environment();environment["CARGO_BUILD_JOBS"]="2"
    rustc=shutil.which("rustc");cargo=shutil.which("cargo");need(rustc and cargo,"Pinned Rust tools required")
    version=run([rustc,"--version"],output,"rustc-version",env=environment).stdout.decode().split()[1]
    expected=tomllib.loads((REPOSITORY/"rust-toolchain.toml").read_text())["toolchain"]["channel"];need(version==expected,"Rust pin differs")
    source=REPOSITORY/"trillionnium/crates/trnm-state-import/src/lib.rs";raw=source.read_bytes();adapter=(HERE/"rust_reference.rs").read_bytes()
    generated=output/"original-delta.rs";generated.write_bytes(raw+b"\n"+adapter)
    built=run([cargo,"build","--locked","--offline","--manifest-path",str(REPOSITORY/"trillionnium/Cargo.toml"),"--target-dir",str(output/"target"),"-p","trnm-state-import","--message-format=json"],output,"cargo",env=environment)
    events=[json.loads(line) for line in built.stdout.splitlines()]
    libraries=[r for r in events if r.get("reason")=="compiler-artifact" and r["target"]["name"]=="trnm_state_import"]
    need(len(libraries)==1 and Path(libraries[0]["target"]["src_path"])==source and not libraries[0]["features"],"Wrong original source/profile")
    arguments=[];artifacts={};dependency=None
    for name in ("sha2","rusqlite"):
        [row]=[r for r in events if r.get("reason")=="compiler-artifact" and r["target"]["name"]==name]
        [path]=[Path(p) for p in row["filenames"] if p.endswith(".rlib")]
        need(path.is_file() and not path.is_symlink(),"Original artifact differs")
        arguments.extend(["--extern",name+"="+str(path)]);artifacts[str(path)]=identity(path.read_bytes());dependency=path.parent
    [sqlite]=[r for r in events if r.get("reason")=="build-script-executed" and r["package_id"].endswith("libsqlite3-sys@0.39.1")]
    need(sqlite["linked_libs"]==["static=sqlite3"] and len(sqlite["linked_paths"])==1,"Original bundled SQLite differs")
    native=sqlite["linked_paths"][0];need(native.startswith("native="),"Native link differs")
    executable=output/"original-delta"
    run([rustc,"--edition=2024","-O","-L","dependency="+str(dependency),"-L",native,*arguments,str(generated),"-o",str(executable)],output,"adapter-rustc",env=environment)
    need(source.read_bytes()==raw,"Original source changed")
    return executable,{"source":identity(raw),"adapter":identity(adapter),"compiled_source":identity(generated.read_bytes()),"executable":identity(executable.read_bytes()),"dependencies":artifacts,"rustc_version":version,"original_source_prefix_exact":generated.read_bytes().startswith(raw+b"\n"),"verified_export_constructed":False,"finality_verifier_called":False}

def fields(row,delta=False):
    namespace,key,value=row;present=value is not None;value=b"" if value is None else value
    lengths=struct.pack("<3Q",len(namespace),len(key),len(value))
    return lengths+(struct.pack("<Q",present) if delta else b"")+namespace+key+value
def fixture(base,entries,golden,flags=0):
    return b"\0"+struct.pack("<4Q",len(base),len(golden),len(entries),flags)+b"".join(fields(r) for r in base)+b"".join(fields(r) for r in golden)+b"".join(fields(r,True) for r in entries)
def parse_oracle(raw):
    offset=0
    def take(n):
        nonlocal offset
        need(n>=0 and offset+n<=len(raw),"Truncated original output")
        result=raw[offset:offset+n];offset+=n;return result
    def u64():return struct.unpack("<Q",take(8))[0]
    need(take(8)==b"DORACLE1","Original output magic")
    result=dict(zip(("validate","apply","root_calls"),(u64(),u64(),u64())))
    result["header"]=take(760);result["contexts"]=take(480)
    result["emitted_operations"]=u64();result["operation_digests"]=take(32*result["emitted_operations"])
    present=u64();need(present in (0,1),"Original observation tag")
    if present:
        observation={"count":u64(),"digests":take(96),"samples":[]}
        for _ in range(u64()):
            index=u64();n,k,v=u64(),u64(),u64()
            data=struct.pack("<3Q",n,k,v)+take(n+k+v)+take(32)
            observation["samples"].append((index,data))
        result["observation"]=observation
    else:result["observation"]=None
    need(offset==len(raw),"Trailing original output")
    return result
def original(executable,output,name,raw,timeout=180):
    (output/(name+".stdin")).write_bytes(raw)
    result=run([str(executable)],output,name,raw,timeout)
    need(not result.stderr,"Unexpected original diagnostic")
    parsed=parse_oracle(result.stdout)
    return parsed,{"name":name,"stdin":identity(raw),"stdout":identity(result.stdout),"validate":parsed["validate"],
      "apply":parsed["apply"],"root_calls":parsed["root_calls"],"actual_original_entry_count":int.from_bytes(parsed["header"][752:760],"big"),
      "full_source_private_validate_called":True,"verified_checkpoint_constructed":False,"fixture_root_only":True}
class Journal:
    """Keep every observed command on disk without retaining a million dicts."""
    def __init__(self,path):self.path=path;self.file=path.open("x");self.count=0
    def append(self,record):
        actual=record["actual"];payload=bytes.fromhex(actual["data_hex"])
        saved={**record,"actual":{k:v for k,v in actual.items() if k!="data_hex"},"data":identity(payload)}
        self.file.write(json.dumps(saved,sort_keys=True)+"\n");self.count+=1
    def __len__(self):return self.count
    def close(self):
        self.file.flush();self.file.close();return {"file":str(self.path),**identity(self.path.read_bytes()),"commands":self.count}
def row_info(child,handle):
    result=child.request(7,a=handle);need(result["status"]==0,("row info",result))
    raw=bytes.fromhex(result["data_hex"]);need(len(raw)==136,"Row metadata extent")
    return struct.unpack_from("<5Q",raw),raw[40:],result
def delta_info(child,handle):
    result=child.request(13,a=handle);need(result["status"]==0,("delta info",result))
    raw=bytes.fromhex(result["data_hex"]);need(len(raw)==832,"Delta metadata extent")
    return struct.unpack_from("<5Q",raw),raw[40:72],raw[72:],result
class DeltaPrivate(Private):
    def ask(self,op,a=0,b=0,arg=0,data=b"",expected=0):
        code,out,_=self.invoke(command(op,a=a,b=b,arg=arg,data=data)[8:])
        need(code==(4 if op==26 else 1),("private dispatch",op,code))
        n=64+struct.unpack_from("<Q",out,40)[0];result=decode(out[:n])
        need(result["status"]==expected,("private refusal",result,expected));return result

def qualify(output):
    output=output.absolute();output.mkdir(mode=0o700)
    builder=None;primary=None;controls=[];processes=[];oracle_cases=[];private_logs=[];source_errors=[];command_logs=[]
    started=time.monotonic_ns();original_receipt=None
    def passed(name,**details):
        row={"name":name,"status":"PASS",**details};controls.append(row)
        (output/"controls.json").write_text(json.dumps(controls,sort_keys=True,indent=2)+"\n")
        print(json.dumps({"control":name,"status":"PASS"},sort_keys=True),flush=True)
    def session(name,**kwargs):
        child=Session(builder.executable,output/name,**kwargs);child.commands=Journal(child.output/"commands.jsonl");return child
    def finish(child,fault=False):
        try:
            receipt=finish_fault(child) if fault else child.finish(allow_failure=not child.closed)
            processes.append(receipt);return receipt
        finally:command_logs.append(child.commands.close())
    def ask(child,op,a=0,b=0,arg=0,data=b"",expected=0):
        result=child.request(op,a=a,b=b,arg=arg,data=bytes(data))
        need(result["status"]==expected,(op,result,expected));return result
    def reference(name,raw,timeout=180):
        value,receipt=original(executable,oracle_dir,name,raw,timeout);oracle_cases.append(receipt)
        (output/"oracle-cases.json").write_text(json.dumps(oracle_cases,sort_keys=True,indent=2)+"\n")
        return value
    def base_owner(child,rows):
        handle=ask(child,2,data=struct.pack("<Q",len(rows)))["result"]
        for row in rows:ask(child,3,a=handle,data=fields(row))
        return ask(child,4,a=handle)["result"]
    def run_case(child,name,base,entries,golden,flags=0):
        observed=reference(name,fixture(base,entries,golden,flags));pure=observed["validate"]
        b=base_owner(child,base);old_base=row_info(child,b)[:2]
        start=child.request(10,data=observed["header"])
        if pure in (113,114):
            need(start["status"]==pure and observed["apply"]==pure,(name,start,pure,observed["apply"]))
            ask(child,8,a=b);need(ask(child,0)["live_blocks"]==0,(name,"header rejection leaked"));return observed
        need(start["status"]==0,(name,"header",start,pure));d=start["result"]
        need(delta_info(child,d)[2]==observed["header"],(name,"private header changed"))
        refused=None
        for index,row in enumerate(entries):
            before=delta_info(child,d)[:3]
            wire=fields(row,True)+observed["operation_digests"][32*index:32*index+32]
            reply=child.request(11,a=d,data=wire)
            if reply["status"]:
                refused=reply["status"];need(delta_info(child,d)[:3]==before,(name,"failed append mutated custody"));break
        if refused is not None:
            need(refused==pure and pure in (101,109),(name,refused,pure))
            ask(child,8,a=d);ask(child,8,a=b);need(ask(child,0)["live_blocks"]==0,(name,"entry rejection leaked"));return observed
        sealed=child.request(12,a=d)
        if pure:
            need(pure==112 and sealed["status"]==pure,(name,"seal",sealed,pure))
            need(delta_info(child,d)[0][-1]==0,(name,"bad root published sealed owner"))
            ask(child,8,a=d);ask(child,8,a=b);need(ask(child,0)["live_blocks"]==0,(name,"root rejection leaked"));return observed
        need(sealed["status"]==0,(name,"valid seal",sealed));old=d;d=sealed["result"]
        need(d!=old,"Sealing must consume the builder");ask(child,13,a=old,expected=65)
        values,root,header,_=delta_info(child,d)
        need(values==(len(entries),len(entries),sum(sum(len(x or b"") for x in row) for row in entries),sum(r[2] is not None for r in entries),1),(name,"delta metadata",values))
        need(root==header[688:720] and header==observed["header"],(name,"delta full root/header"))
        for index in sorted({0,len(entries)//2,len(entries)-1} if entries else set()):
            exact=fields(entries[index],True)+observed["operation_digests"][32*index:32*index+32]
            need(bytes.fromhex(ask(child,14,a=d,arg=index)["data_hex"])==exact,(name,"complete delta row",index))
        clone=ask(child,5,a=d)["result"];ask(child,8,a=d);d=clone
        before=ask(child,0);prior_delta=delta_info(child,d)[:3]
        result=child.request(15,a=b,b=d,data=observed["contexts"])
        expected=0 if observed["apply"]==130 else observed["apply"]
        need(result["status"]==expected,(name,"projection",result,expected))
        need(row_info(child,b)[:2]==old_base and delta_info(child,d)[:3]==prior_delta,(name,"projection mutated inputs"))
        if expected:
            need(expected in (115,117,119),(name,"unexpected original boundary",expected))
            after=ask(child,0);need((after["live_objects"],after["live_blocks"])==(before["live_objects"],before["live_blocks"]),(name,"refused projection leaked"))
            need(not result["data_hex"] and result["result"]==0,(name,"refusal published output"))
            ask(child,8,a=b);ask(child,8,a=d)
        else:
            p=result["result"];observation=observed["observation"];need(observation is not None and observed["root_calls"]==2,(name,"original second boundary"))
            info,digests,_=row_info(child,p)
            need(info==(2,len(golden),len(golden),sum(sum(map(len,row)) for row in golden),1) and digests==observation["digests"],(name,"whole projection commitments",info))
            # Release both inputs before reading the output. The target is a real
            # independent owner, not a borrowed selector list into caller bytes.
            ask(child,8,a=b);ask(child,8,a=d)
            copied=ask(child,5,a=p)["result"];ask(child,8,a=p);p=copied
            for index,expected_row in observation["samples"]:
                need(bytes.fromhex(ask(child,6,a=p,arg=index)["data_hex"])==expected_row,(name,"complete projected row",index))
            ask(child,6,a=p,arg=len(golden),expected=86);ask(child,8,a=p)
        need(ask(child,0)["live_objects"]==0 and ask(child,0)["live_blocks"]==0,(name,"owners leaked"));return observed
    try:
        builder=Build(output/"build");builder.build()
        (output/"source-inputs.before.json").write_text(json.dumps(builder.inputs,sort_keys=True,indent=2)+"\n")
        executable,original_receipt=original_build(output/"original");oracle_dir=output/"oracle";oracle_dir.mkdir(mode=0o700)
        child=session("original-differential")
        try:
            counts=(0,1,2,3,4,5,6,7,8,9,15,16,17,31,32,33,63,64,65,127,128,129,257)
            for count in counts:
                base=[];entries=[];gold=[]
                for n in range(count):
                    key=(2*n).to_bytes(4,"big");next_key=(2*n+1).to_bytes(4,"big");old=bytes([n%251])*(n%7)
                    base.append((b"rows",key,old))
                    if n%3==0:entries.append((b"rows",key,None))
                    else:
                        value=old if n%3==2 else b"new"+bytes([n%251])
                        entries.append((b"rows",key,value));gold.append((b"rows",key,value))
                    value=b"" if n%4==0 else b"insert"
                    entries.append((b"rows",next_key,value));gold.append((b"rows",next_key,value))
                run_case(child,f"merkle-and-merge-{count}",base,entries,gold)
            cases=[
             ("empty-absent-delete",[],[(b"n",b"k",None)],[]),
             ("all-delete",[(b"n",b"a",b""),(b"n",b"c",b"v")],[(b"n",b"a",None),(b"n",b"c",None)],[]),
             ("absent-delete-around-base",[(b"n",b"b",b"b"),(b"n",b"d",b"d")],[(b"n",b"a",None),(b"n",b"c",None),(b"n",b"z",None)],[(b"n",b"b",b"b"),(b"n",b"d",b"d")]),
             ("none-vs-present-empty",[(b"n",b"a",b"old")],[(b"n",b"a",None),(b"n",b"b",b"")],[(b"n",b"b",b"")]),
             ("unchanged-present-operation",[(b"n",b"k",b"same")],[(b"n",b"k",b"same")],[(b"n",b"k",b"same")]),
             ("unsigned-binary-tuples",[(b"a",b"\xff",b"old"),(b"a\0",b"\0",b"old"),(b"\x80",b"k",b"old")],[(b"a",b"\xff",None),(b"a\0",b"\0",b""),(b"\xff",b"\0",b"tail")],[(b"a\0",b"\0",b""),(b"\x80",b"k",b"old"),(b"\xff",b"\0",b"tail")])]
            for name,base,entries,golden in cases:run_case(child,name,base,entries,golden)
            passed("actual-original-full-pure-delta-and-complete-owned-merge",cases=len(counts)+len(cases),counts=list(counts),original_second_boundary_refused=True)
            common=([(b"n",b"a",b"old")],[(b"n",b"a",b"new"),(b"n",b"b",b"")],[(b"n",b"a",b"new"),(b"n",b"b",b"")])
            flags=(1,2,4,8,16,32,64,128,256,512,1024,2048,4096,8192,16384,32768,65536,131072,262144,524288,1048576,2097152,
              256|1,512|2,1024|1,1|2,4|16|64,8|128,16|64,128|32)
            for flag in flags:run_case(child,f"actual-refusal-precedence-{flag}",*common,flags=flag)
            passed("actual-original-context-header-row-root-base-target-error-order",cases=len(flags),saturating_epoch_max=True,reference_root_authority=False)
            negatives=[
             ("empty-ns",[(b"",b"k",b"v")]),("long-ns",[(b"x"*129,b"k",b"v")]),
             ("empty-key",[(b"n",b"",b"v")]),("long-key",[(b"n",b"k"*65537,b"v")]),
             ("duplicate",[(b"n",b"k",b"a"),(b"n",b"k",b"b")]),
             ("descending-key",[(b"n",b"z",None),(b"n",b"a",b"b")]),
             ("descending-ns",[(b"z",b"a",b"v"),(b"a",b"z",b"v")]),
             ("current-invalid-before-order",[(b"n",b"k",b"v"),(b"",b"a",b"v")]),
             ("earlier-order-before-later-invalid",[(b"n",b"k",b"a"),(b"n",b"k",None),(b"",b"k",b"v")])]
            for prefix in RESERVED:
                negatives.extend(((prefix.decode(),[(prefix,b"k",b"v")]),(prefix.decode()+"-suffix",[(prefix+b"\0suffix",b"k",None)])))
            for name,entries in negatives:run_case(child,"operation-"+name,[],entries,[])
            passed("actual-original-complete-operation-validation-and-strict-order",cases=len(negatives),reserved_prefixes=7)
            maxrow=(b"n"*128,b"k"*65536,b"v"*MAX_VALUE)
            run_case(child,"all-field-maxima-present",[],[maxrow],[maxrow])
            run_case(child,"max-key-namespace-delete",[],[(maxrow[0],maxrow[1],None)],[])
            run_case(child,"value-max-plus-one",[],[(b"n",b"k",b"x"*(MAX_VALUE+1))],[])
            passed("actual-full-namespace-key-and-16mib-delta-value",namespace_bytes=128,key_bytes=65536,value_bytes=MAX_VALUE,extra_delta_transcript_bytes=20,value_max_plus_one=True)
            for count in (255,256,257,65535,65536,65537,MAX_ENTRIES,MAX_ENTRIES+1):
                observed=reference(f"actual-operation-count-{count}",bytes([2])+struct.pack("<Q",count))
                need(observed["validate"]==(101 if count<=MAX_ENTRIES else 114),"Actual original count precedence")
                result=child.request(10,data=observed["header"])
                if count<=MAX_ENTRIES:
                    need(result["status"]==0,"Protocol maximum was replaced by a private cap");ask(child,8,a=result["result"])
                else:need(result["status"]==114,"Maximum-plus-one accepted")
            passed("actual-original-million-operation-count-bound",at_limit=MAX_ENTRIES,over_limit=MAX_ENTRIES+1,be64_boundaries=[255,256,257,65535,65536,65537],original_allocated_actual_entry_vectors=True)
            ask(child,26)
        finally:finish(child)

        baseline=reference("custody-baseline",fixture([],[(b"n",b"a",b"one"),(b"n",b"b",b"two")],[(b"n",b"a",b"one"),(b"n",b"b",b"two")]))
        empty=reference("custody-empty",fixture([],[],[]))
        child=session("framing-and-custody")
        try:
            b=base_owner(child,[])
            mutable_header=bytearray(baseline["header"]);d=ask(child,10,data=mutable_header)["result"];mutable_header[:]=bytes(len(mutable_header))
            need(delta_info(child,d)[2]==baseline["header"],"Header did not enter private custody")
            for op in (5,6,7,14):ask(child,op,a=d,expected=68)
            ask(child,12,a=d,expected=83)
            ask(child,15,a=b,b=d,data=baseline["contexts"],expected=68)
            before=delta_info(child,d)[:3]
            for wire in (b"",b"\0"*31,fields((b"n",b"a",b"one"),True)+b"\0"*31,fields((b"n",b"a",b"one"),True)+b"\0"*33):
                ask(child,11,a=d,data=wire,expected=64)
                need(delta_info(child,d)[:3]==before,"Malformed payload changed custody")
            for tag,val in ((2,b""),(0,b"x"),((1<<64)-1,b"")):
                wire=struct.pack("<4Q",1,1,len(val),tag)+b"na"+val+b"\0"*32
                ask(child,11,a=d,data=wire,expected=64)
            for index,row in enumerate(((b"n",b"a",b"one"),(b"n",b"b",b"two"))):
                wire=bytearray(fields(row,True)+baseline["operation_digests"][index*32:index*32+32])
                ask(child,11,a=d,data=wire);wire[:]=bytes(len(wire))
            ask(child,11,a=d,data=b"",expected=83)
            old=d;d=ask(child,12,a=d)["result"];ask(child,12,a=old,expected=65)
            ask(child,11,a=d,data=b"",expected=68);ask(child,12,a=d,expected=68)
            for op in (6,7):ask(child,op,a=d,expected=68)
            ask(child,14,a=b,expected=68);ask(child,13,a=b,expected=68);ask(child,14,a=d,arg=2,expected=86)
            prior=delta_info(child,d)[:3];blocks=ask(child,0)["live_blocks"]
            for length in (0,1,479,481):
                ask(child,15,a=b,b=d,data=(baseline["contexts"]+b"x")[:length],expected=64)
            for length in (0,1,759,761):
                ask(child,10,data=(baseline["header"]+b"x")[:length],expected=64)
            for which in (0,239,240,479):
                context=bytearray(baseline["contexts"]);context[which]^=1;ask(child,15,a=b,b=d,data=context,expected=117)
            malformed=[
             command(9),command(16),command(27),command(10,a=b,data=baseline["header"]),
             command(11,a=d,b=b,data=b""),command(13,a=d,arg=1),command(15,a=b,b=d,arg=1,data=baseline["contexts"]),
             command(14,a=d,key=b"x"),command(26,a=b)]
            for raw in malformed:
                result=child.request_raw(raw);need(result["status"]==64 and not result["data_hex"],"Malformed command accepted")
            for offset in (40,48,56):
                raw=bytearray(command(13,a=d));struct.pack_into("<Q",raw,8+offset,1)
                result=child.request_raw(bytes(raw));need(result["status"]==64,"Malformed fixed header accepted")
            need(delta_info(child,d)[:3]==prior and ask(child,0)["live_blocks"]==blocks,"Transport refusal changed retained entries")
            p=ask(child,15,a=b,b=d,data=baseline["contexts"])["result"]
            ask(child,8,a=b);ask(child,8,a=d)
            for index,expected in baseline["observation"]["samples"]:need(bytes.fromhex(ask(child,6,a=p,arg=index)["data_hex"])==expected,"Owned projection changed after input release")
            ask(child,8,a=p);ask(child,26)
        finally:finish(child)
        passed("private-custody-type-boundaries-consume-clone-and-malformed-frames",caller_success_flags=False,raw_pointer_inputs=False,whole_private_header_bytes=760)
        # Coherent but false claimed target counts must not drive reservation.
        seed=reference("allocation-bound-seed",fixture([],[(b"n",b"absent",None)],[]))
        child=session("declared-count-and-digest-refusals")
        try:
            b=base_owner(child,[])
            for count in (4096,MAX_ROWS):
                header=bytearray(seed["header"]);header[680:688]=count.to_bytes(8,"big")
                # Ask the unchanged original to validate a fully typed delta with
                # an actually recomputed canonical digest. Hashing test metadata
                # does not provide any result to the native implementation.
                def framed_hash(domain,*parts):return hashlib.sha256(len(domain).to_bytes(8,"big")+domain+b"".join(len(p).to_bytes(8,"big")+p for p in parts)).digest()
                def context_digest(raw):
                    widths=(32,32,32,32,8,8,32,32,32);parts=[];at=0
                    for width in widths:parts.append(raw[at:at+width]);at+=width
                    return framed_hash(b"trnm.migration.source-checkpoint-context.v0",*parts)
                header[720:752]=framed_hash(b"trnm.migration.incremental-delta.v0",header[480:512],header[512:544],context_digest(header[:240]),context_digest(header[240:480]),header[544:576],header[576:608],header[608:640],header[640:672],header[672:680],header[680:688],header[688:720],header[752:760])
                op=fields((b"n",b"absent",None),True)+seed["operation_digests"]
                raw=b"\1"+struct.pack("<Q",1)+header+seed["contexts"]+struct.pack("<Q",0)+op
                expected=reference(f"actual-target-reservation-{count}",raw)
                need(expected["validate"]==0 and expected["apply"]==119 and expected["root_calls"]==1,"Original reservation boundary")
                d=ask(child,10,data=header)["result"];ask(child,11,a=d,data=op);d=ask(child,12,a=d)["result"]
                before=ask(child,0);ask(child,15,a=b,b=d,data=seed["contexts"],expected=119);after=ask(child,0)
                need((before["live_objects"],before["live_blocks"])==(after["live_objects"],after["live_blocks"]),"Untrusted count caused allocation")
                ask(child,8,a=d)
            # Digest failure occurs after actual row materialization. Repeat it
            # against immutable inputs to expose leaks or accidental publication.
            bad=reference("actual-target-digest-rollback",fixture([],[(b"n",b"k",b"value")],[(b"n",b"k",b"value")],32))
            d=ask(child,10,data=bad["header"])["result"];ask(child,11,a=d,data=fields((b"n",b"k",b"value"),True)+bad["operation_digests"]);d=ask(child,12,a=d)["result"]
            before=ask(child,0)
            for _ in range(65):ask(child,15,a=b,b=d,data=bad["contexts"],expected=119)
            after=ask(child,0);need((before["live_objects"],before["live_blocks"])==(after["live_objects"],after["live_blocks"]),"Failed target digest leaked groups")
            ask(child,8,a=d);ask(child,8,a=b);ask(child,26)
        finally:finish(child)
        passed("actual-target-reservation-bound-and-materialized-refusal-cleanup",claimed_counts=[4096,MAX_ROWS],repeated_digest_refusals=65,no_successful_root_callback_native=True)
        growth_rows=[(b"n",index.to_bytes(2,"big"),bytes([index])*3500) for index in range(64)]
        growth=reference("actual-relocation-complete-rows",fixture([],growth_rows,growth_rows))
        child=session("actual-private-relocation",trace=True)
        try:
            b=base_owner(child,[]);d=ask(child,10,data=growth["header"])["result"]
            for index,row in enumerate(growth_rows):
                wire=fields(row,True)+growth["operation_digests"][index*32:index*32+32];need(len(wire)+64<4096,"Growth must be private heap only")
                ask(child,11,a=d,data=wire)
            d=ask(child,12,a=d)["result"];p=ask(child,15,a=b,b=d,data=growth["contexts"])["result"]
            ask(child,8,a=b);ask(child,8,a=d)
            for index,expected in growth["observation"]["samples"]:need(bytes.fromhex(ask(child,6,a=p,arg=index)["data_hex"])==expected,"Relocated full projected bytes differ")
            ask(child,8,a=p);ask(child,26)
        finally:relocation_receipt=finish(child)
        trace=(child.output/"syscalls.raw").read_text()
        moves=re.findall(r"mremap\((0x[0-9a-f]+), (\d+), (\d+), MREMAP_MAYMOVE\)\s*=\s*(0x[0-9a-f]+)",trace)
        need(any(old!=new for old,_,_,new in moves),"No actual arena relocation observed")
        need(relocation_receipt["cleanup"] is None and relocation_receipt["exit_code"]==0,"Relocation terminal")
        passed("actual-kernel-relocation-and-all-complete-output-rows",rows=len(growth_rows),moves=[list(x) for x in moves])
        # This is the actual original protocol maximum, not a raised fixture cap.
        full=reference("actual-million-entry-original",bytes([3])+struct.pack("<Q",MAX_ENTRIES),timeout=180)
        need(full["validate"]==0 and full["apply"]==130 and full["root_calls"]==2,"Original full stream failed")
        child=session("full-million-entry-native")
        try:
            b=base_owner(child,[]);d=ask(child,10,data=full["header"])["result"];begun=time.monotonic()
            def payloads():
                for index in range(MAX_ENTRIES):
                    row=(b"stream",index.to_bytes(8,"big"),bytes([index%251]))
                    yield fields(row,True)+full["operation_digests"][index*32:index*32+32]
            def progress(count):
                if count%131072==0:print(json.dumps({"stream_entries":count,"seconds":time.monotonic()-begun}),flush=True)
            need(append_rows(child,11,d,payloads(),progress=progress)==MAX_ENTRIES,"Full native append count")
            need(delta_info(child,d)[0][:2]==(MAX_ENTRIES,MAX_ENTRIES),"Full builder count")
            d=ask(child,12,a=d)["result"];need(delta_info(child,d)[1]==full["header"][688:720],"Actual million-entry Merkle mismatch")
            p=ask(child,15,a=b,b=d,data=full["contexts"])["result"]
            info,digests,_=row_info(child,p);need(info==(2,MAX_ENTRIES,MAX_ENTRIES,15*MAX_ENTRIES,1),"Full projected metadata")
            need(digests==full["observation"]["digests"],"Full target root and both complete stream digests")
            for index in (0,MAX_ENTRIES//2,MAX_ENTRIES-1):
                expected=fields((b"stream",index.to_bytes(8,"big"),bytes([index%251])),True)+full["operation_digests"][index*32:index*32+32]
                need(bytes.fromhex(ask(child,14,a=d,arg=index)["data_hex"])==expected,"Retained million-entry operation")
            ask(child,8,a=d);ask(child,8,a=b)
            for index,expected in full["observation"]["samples"]:need(bytes.fromhex(ask(child,6,a=p,arg=index)["data_hex"])==expected,"Retained complete million-row output")
            ask(child,8,a=p);ask(child,26)
        finally:full_receipt=finish(child)
        need(full_receipt["exit_code"]==0 and full_receipt["cleanup"] is None,"Full native process did not end naturally")
        passed("actual-protocol-maximum-million-entries-and-million-owned-targets",entries=MAX_ENTRIES,target_rows=MAX_ENTRIES,complete_target_digests=True,child_budget_seconds=240,actual_native_seconds=full_receipt["elapsed_ns"]/1e9)
        private=DeltaPrivate(builder.images["owner"],output/"private-kinds-and-serial.jsonl")
        try:
            private.ask(0);private.counter(48,(1<<64)-1)
            d=private.ask(10,data=empty["header"])["result"];need(d==(1<<64)-1,"Last serial was not exact")
            private.ask(10,data=empty["header"],expected=67);private.ask(12,a=d,expected=67);private.ask(5,a=d,expected=68)
            private.ask(8,a=d);private.ask(26);need(private.heap.read()==bytes(private.heap.n),"Last serial cleanup left private data")
        finally:private_logs.append(private.close())
        private=DeltaPrivate(builder.images["owner"],output/"private-clone-exhaustion.jsonl")
        try:
            private.ask(0);d=private.ask(10,data=empty["header"])["result"];d=private.ask(12,a=d)["result"]
            private.counter(48,(1<<64)-1);clone=private.ask(5,a=d)["result"];need(clone==(1<<64)-1,"Clone serial wrapped")
            before=private.ask(13,a=d);private.ask(5,a=d,expected=67);after=private.ask(13,a=d)
            need(before["data_hex"]==after["data_hex"],"Failed clone altered delta")
            private.ask(8,a=d);private.ask(13,a=clone);private.ask(8,a=clone);private.ask(26)
            need(private.heap.read()==bytes(private.heap.n),"Clone release did not erase arena")
        finally:private_logs.append(private.close())
        private=DeltaPrivate(builder.images["owner"],output/"private-sequence-exhaustion.jsonl")
        try:
            private.ask(0);private.counter(64,(1<<64)-1)
            code,out,before=private.invoke(command(10,data=empty["header"])[8:])
            need(code==6 and private.heap.read()==before and out==b"\xa5"*len(out),"Sequence overflow changed heap or published output")
        finally:private_logs.append(private.close())
        passed("actual-guarded-native-kind-serial-sequence-and-complete-release",production_counter_injection=False)
        controller_probe=controller_deadline_probe(output/"controller-deadline")
        child=session("actual-enomem",trace=True,inject_mremap=True);fault_seen=False;appended=0
        try:
            try:
                d=ask(child,10,data=growth["header"])["result"]
                for index,row in enumerate(growth_rows):
                    wire=fields(row,True)+growth["operation_digests"][index*32:index*32+32]
                    need(len(wire)+64<4096,"Fault must grow private arena only")
                    ask(child,11,a=d,data=wire);appended+=1
            except (RuntimeError,BrokenPipeError):fault_seen=True
        finally:receipt=finish(child,True)
        trace=(child.output/"syscalls.raw").read_text();stderr=(child.output/"stderr.raw").read_bytes()
        need(fault_seen and receipt["exit_code"]==72 and receipt["cleanup"] is None and stderr==b"SVPFAIL1"+struct.pack("<Q",72),"Allocation failure was not naturally refused")
        need(receipt["commands"]==appended+1 and appended<64 and receipt["cleanup_actual_seconds"]<3,"Fault cleanup budget differs")
        heaps=re.findall(r"mmap\(NULL, 65536, PROT_READ\|PROT_WRITE, MAP_PRIVATE\|MAP_ANONYMOUS, -1, 0\)\s*=\s*(0x[0-9a-f]+)",trace)
        failed=re.search(r"mremap\((0x[0-9a-f]+), 65536, (\d+), MREMAP_MAYMOVE\)\s*=\s*-1 ENOMEM[^\n]*INJECTED",trace)
        need(len(heaps)==1 and failed and failed.group(1)==heaps[0],"Failure did not hit real private heap")
        need(re.search(r"exit\(72\)",trace),"Native FAIL72 missing")
        passed("actual-private-arena-enomem-without-issued-success",completed_commands=receipt["commands"],retained_entries=appended,cleanup_actual_seconds=receipt["cleanup_actual_seconds"],shared_cleanup_budget_seconds=3,controller_deadline_probe=controller_probe)
    except BaseException as error:primary={"error":repr(error),"traceback":traceback.format_exc()}
    finally:
        if builder is not None:
            try:
                builder.check()
                (output/"source-inputs.after.json").write_text(json.dumps(builder.inputs,sort_keys=True,indent=2)+"\n")
            except BaseException as error:source_errors.append(repr(error))
        report={"schema":"trnm.state-import-delta-native-qualification.v1","status":"PASS" if primary is None and not source_errors else "FAIL",
         "build":None if builder is None else getattr(builder,"report",None),"original":original_receipt,"oracle_cases":oracle_cases,
         "controls":controls,"controls_total":len(controls),"native_processes":processes,"native_commands":sum(p["commands"] for p in processes),
         "private_journals":private_logs,"command_journals":command_logs,"source_after":{"status":"PASS" if not source_errors else "FAIL","errors":source_errors},
         "elapsed_ns":time.monotonic_ns()-started,"primary_error":primary,"runtime_host_proxy":False,
         "source_finality_verified":False,"verified_source_checkpoint_issued":False,"application_root_recomputed":False,
         "original_apply_success_claimed":False,"data_projection_only":True,"protocol_max_entries":MAX_ENTRIES}
        (output/"report.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
        print(json.dumps({k:report[k] for k in ("status","controls_total","native_commands","elapsed_ns","primary_error","source_after")},sort_keys=True),flush=True)
    return report
def main():
    if not __debug__:raise RuntimeError("Optimized Python is not admitted")
    parser=argparse.ArgumentParser();parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args();return int(qualify(args.output)["status"]!="PASS")
if __name__=="__main__":raise SystemExit(main())
