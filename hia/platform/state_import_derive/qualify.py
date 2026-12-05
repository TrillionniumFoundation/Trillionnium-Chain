"""Complete native canonical derivation data, actual original producer, and custody failures."""
from __future__ import annotations
import argparse,ctypes,hashlib,json,os,re,shutil,struct,subprocess,sys,time,tomllib,traceback
from pathlib import Path
from .build import Build,HERE,REPOSITORY,identity
from hia.platform.execution_state.native_io import Session,command,decode
from hia.platform.execution_state.rust_oracle import clean_build_environment
from hia.platform.state_import_delta.append_pipeline import append_rows
from hia.platform.state_import_delta.qualify import fields,Journal,DeltaPrivate,row_info
from hia.platform.state_import_rows.qualify import finish_fault,controller_deadline_probe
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
    generated=output/"original-derive.rs";generated.write_bytes(raw+b"\n"+adapter)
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
    executable=output/"original-derive"
    run([rustc,"--edition=2024","-O","-L","dependency="+str(dependency),"-L",native,*arguments,str(generated),"-o",str(executable)],output,"adapter-rustc",env=environment)
    need(source.read_bytes()==raw,"Original source changed")
    return executable,{"source":identity(raw),"adapter":identity(adapter),"compiled_source":identity(generated.read_bytes()),"executable":identity(executable.read_bytes()),"dependencies":artifacts,"rustc_version":version,"original_source_prefix_exact":generated.read_bytes().startswith(raw+b"\n"),"verified_context_constructed":False,"finality_verifier_called":False}
def fixture(base,target,reject_call=0):
    return b"\0"+struct.pack("<3Q",len(base),len(target),reject_call)+b"".join(fields(row) for row in base)+b"".join(fields(row) for row in target)
def parse_oracle(raw):
    offset=0
    def take(n):
        nonlocal offset
        need(n>=0 and offset+n<=len(raw),"Truncated original output")
        result=raw[offset:offset+n];offset+=n;return result
    def u64():return struct.unpack("<Q",take(8))[0]
    need(take(8)==b"DRVORCL1","Original output magic")
    result=dict(zip(("status","root_calls","base_count","target_count"),(u64(),u64(),u64(),u64())))
    if result["status"]==0:
        result["info"]=take(272);result["header"]=take(760)
        result["count"]=u64();result["operation_digests"]=take(32*result["count"]);result["samples"]=[]
        need(struct.unpack_from("<Q",result["info"])[0]==result["count"],"Original count framing")
        need(int.from_bytes(result["header"][752:760],"big")==result["count"],"Original full BE64 count")
        need(result["info"][48:80]==result["header"][688:720],"Original delta root framing")
        for _ in range(u64()):
            index=u64();n,k,v,tag=u64(),u64(),u64(),u64()
            need(tag in (0,1) and (tag or v==0),"Original option framing")
            data=struct.pack("<4Q",n,k,v,tag)+take(n+k+v)+take(32)
            need(data[-32:]==result["operation_digests"][32*index:32*index+32],"Original operation digest table")
            result["samples"].append((index,data))
    need(offset==len(raw),"Trailing original output");return result
def original(executable,output,name,raw,timeout=180):
    (output/(name+".stdin")).write_bytes(raw)
    result=run([str(executable)],output,name,raw,timeout)
    need(not result.stderr,"Unexpected original diagnostic");parsed=parse_oracle(result.stdout)
    return parsed,{"name":name,"stdin":identity(raw),"stdout":identity(result.stdout),
      "status":parsed["status"],"root_calls":parsed["root_calls"],"base_count":parsed["base_count"],"target_count":parsed["target_count"],
      "full_original_public_derive_called":True,"original_real_row_validation":True,"fixture_root_mapping_only":True,
      "verified_context_constructed":False,"native_application_root_received":False}
def derive_info(child,handle):
    reply=child.request(17,a=handle);need(reply["status"]==0 and reply["result"]==7,("derive info",reply))
    raw=bytes.fromhex(reply["data_hex"]);need(len(raw)==272,"Derivation metadata extent");return raw
def qualify(output):
    output=output.absolute();output.mkdir(mode=0o700)
    builder=None;primary=None;controls=[];processes=[];oracle_cases=[];private_logs=[];source_errors=[];command_logs=[]
    started=time.monotonic_ns();original_receipt=None
    def passed(name,**details):
        controls.append({"name":name,"status":"PASS",**details})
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
        reply=child.request(op,a=a,b=b,arg=arg,data=bytes(data))
        need(reply["status"]==expected,(op,reply,expected));return reply
    def reference(name,raw,timeout=180):
        value,receipt=original(executable,oracle_dir,name,raw,timeout);oracle_cases.append(receipt)
        (output/"oracle-cases.json").write_text(json.dumps(oracle_cases,sort_keys=True,indent=2)+"\n");return value
    def rows_owner(child,rows):
        old=ask(child,2,data=struct.pack("<Q",len(rows)))["result"]
        for index,row in enumerate(rows):need(ask(child,3,a=old,data=fields(row))["result"]==index+1,"Target append count")
        new=ask(child,4,a=old)["result"];need(new!=old,"Seal did not consume row builder");return new
    def clear(child,handles):
        for handle in handles:ask(child,8,a=handle)
        now=ask(child,0);need(now["live_objects"]==0 and now["live_blocks"]==0,"Complete derivation release leaked")
    def compare(child,handle,observed):
        need(derive_info(child,handle)==observed["info"],"Whole derivation metadata/root/input commitments differ")
        for index,expected in observed["samples"]:
            need(bytes.fromhex(ask(child,18,a=handle,arg=index)["data_hex"])==expected,("Complete canonical operation differs",index))
        ask(child,18,a=handle,arg=observed["count"],expected=86)
    def run_case(child,name,base,target,observed=None):
        if observed is None:observed=reference(name,fixture(base,target))
        need(observed["status"]==0 and observed["root_calls"]==2,(name,"Original producer did not cross both explicit fixture roots"))
        a=rows_owner(child,base);b=rows_owner(child,target);old_a=row_info(child,a)[:2];old_b=row_info(child,b)[:2]
        d=ask(child,16,a=a,b=b)["result"];compare(child,d,observed)
        need(row_info(child,a)[:2]==old_a and row_info(child,b)[:2]==old_b,(name,"Derive mutated a sealed input"))
        clone=ask(child,5,a=d)["result"]
        for handle in (a,b,d):ask(child,8,a=handle)
        ask(child,17,a=d,expected=65);compare(child,clone,observed);clear(child,[clone]);return observed
    def invalid_rows(child,name,rows,side):
        base,target=(rows,[]) if side=="base" else ([],rows)
        observed=reference(name,fixture(base,target))
        need(observed["status"] in (80,81,82) and observed["root_calls"]==0,(name,"Original row validation order",observed))
        handle=ask(child,2,data=struct.pack("<Q",len(rows)))["result"];refused=None
        for row in rows:
            before=row_info(child,handle)[:2];reply=child.request(3,a=handle,data=fields(row))
            if reply["status"]:
                refused=reply["status"];need(row_info(child,handle)[:2]==before,"Refused input append changed private rows")
                need(reply["result"]==0 and not reply["data_hex"],"Refused input published an owner");break
        need(refused==observed["status"],(name,refused,observed["status"]))
        ask(child,16,a=handle,b=handle,expected=68);clear(child,[handle])
    try:
        builder=Build(output/"build");builder.build()
        (output/"source-inputs.before.json").write_text(json.dumps(builder.inputs,sort_keys=True,indent=2)+"\n")
        executable,original_receipt=original_build(output/"original");oracle_dir=output/"oracle";oracle_dir.mkdir(mode=0o700)
        child=session("original-canonical-derivation")
        try:
            counts=(0,1,2,3,4,5,6,7,8,9,15,16,17,31,32,33,63,64,65,127,128,129,257)
            for count in counts:
                base=[];target=[]
                for index in range(count):
                    key=(index*2).to_bytes(4,"big");next_key=(index*2+1).to_bytes(4,"big");old=bytes([index%251])*(index%9)
                    base.append((b"rows",key,old))
                    if index%4!=0:target.append((b"rows",key,old if index%4==1 else (b"" if index%4==2 else b"new"+old)))
                    if index%3!=0:target.append((b"rows",next_key,b"" if index%3==1 else b"insert"))
                run_case(child,"odd-even-canonical-"+str(count),base,target)
            examples=[
             ("all-delete",[(b"n",b"a",b""),(b"n",b"c",b"value")],[]),
             ("all-insert",[],[(b"n",b"a",b""),(b"n",b"c",b"value")]),
             ("all-unchanged",[(b"n",b"a",b""),(b"n",b"c",b"same")],[(b"n",b"a",b""),(b"n",b"c",b"same")]),
             ("empty-is-some",[(b"n",b"a",b"old")],[(b"n",b"a",b""),(b"n",b"b",b"")]),
             ("unsigned-namespace-key-prefix",[(b"a",b"\xff",b"x"),(b"a\0",b"\0",b"same"),(b"\x80",b"key",b"gone")],[(b"a",b"\0",b"front"),(b"a",b"\xff",b"new"),(b"a\0",b"\0",b"same"),(b"\xff",b"\0",b"tail")]),
             ("prefix-keys",[(b"n",b"a",b"v"),(b"n",b"a\0",b""),(b"n",b"aa",b"stay")],[(b"n",b"a",b"v"),(b"n",b"a\0",b"new"),(b"n",b"ab",b"")])]
            for name,base,target in examples:run_case(child,name,base,target)
            ask(child,26)
        finally:finish(child)
        passed("actual-original-complete-minimal-canonical-derivation",cases=len(counts)+len(examples),counts=list(counts),unchanged_omitted=True,present_empty_distinct=True)
        child=session("original-input-refusals")
        try:
            negatives=[
             ("empty-namespace",[(b"",b"k",b"v")]),("long-namespace",[(b"n"*129,b"k",b"v")]),
             ("empty-key",[(b"n",b"",b"v")]),("long-key",[(b"n",b"k"*65537,b"v")]),
             ("duplicate",[(b"n",b"k",b"a"),(b"n",b"k",b"b")]),
             ("descending-key",[(b"n",b"z",b"a"),(b"n",b"a",b"b")]),
             ("descending-namespace",[(b"z",b"a",b"a"),(b"a",b"z",b"b")]),
             ("earlier-order-before-later-invalid",[(b"n",b"k",b"a"),(b"n",b"k",b"b"),(b"",b"k",b"v")]),
             ("current-invalid-before-order",[(b"n",b"k",b"a"),(b"",b"a",b"v")])]
            for prefix in RESERVED:negatives.extend(((prefix.decode(),[(prefix,b"k",b"v")]),(prefix.decode()+"-suffix",[(prefix+b"\0suffix",b"k",b"v")])))
            for side in ("base","target"):
                for name,rows in negatives:invalid_rows(child,side+"-"+name,rows,side)
            ask(child,26)
        finally:finish(child)
        passed("actual-original-both-input-row-validation-and-error-order",cases=2*len(negatives),reserved_prefixes=7,root_callbacks_before_invalid_rows=0)
        child=session("actual-whole-maximum-values")
        try:
            maximum=(b"n"*128,b"k"*65536,b"v"*MAX_VALUE);changed=(maximum[0],maximum[1],maximum[2][:-1]+b"x")
            run_case(child,"maximum-full-insert",[],[maximum]);run_case(child,"maximum-full-delete",[maximum],[])
            run_case(child,"maximum-full-unchanged",[maximum],[maximum]);run_case(child,"maximum-late-byte-change",[maximum],[changed])
            run_case(child,"maximum-to-present-empty",[maximum],[(maximum[0],maximum[1],b"")])
            invalid_rows(child,"value-limit-plus-one",[(b"n",b"k",b"x"*(MAX_VALUE+1))],"target")
            ask(child,26)
        finally:finish(child)
        passed("actual-original-full-field-maxima-and-complete-value-comparison",namespace_bytes=128,key_bytes=65536,value_bytes=MAX_VALUE,changed_last_byte=True,unchanged_whole_value_omitted=True)
        for count in (255,256,257,65535,65536,65537):
            observed=reference("actual-count-"+str(count),b"\1"+struct.pack("<2Q",count,0))
            child=session("canonical-count-"+str(count))
            try:
                target=[(b"stream",index.to_bytes(8,"big"),bytes([index%251])) for index in range(1,count+1)]
                run_case(child,"actual-count-"+str(count),[],target,observed);ask(child,26)
            finally:finish(child)
        passed("actual-original-full-be64-count-and-merkle-boundaries",counts=[255,256,257,65535,65536,65537],all_original_operations_hashed=True)
        small_base=[(b"n",b"a",b"old")];small_target=[(b"n",b"a",b"new"),(b"n",b"b",b"")]
        baseline=reference("custody-valid-data",fixture(small_base,small_target))
        refusals=[]
        for call in (1,2):
            observed=reference("actual-root-boundary-refusal-"+str(call),fixture(small_base,small_target,call))
            need(observed["status"]==130 and observed["root_calls"]==call,"Actual original root refusal disappeared");refusals.append({"call":call,"status":130})
        child=session("private-kinds-and-framing")
        try:
            a=rows_owner(child,small_base);b=rows_owner(child,small_target);d=ask(child,16,a=a,b=b)["result"];compare(child,d,baseline)
            for op in (6,7,11,12,13,14):ask(child,op,a=d,expected=68)
            ask(child,15,a=a,b=d,data=baseline["header"][:480],expected=68)
            for op in (17,18):ask(child,op,a=a,expected=68)
            ask(child,16,a=d,b=b,expected=68);ask(child,16,a=a,b=d,expected=68)
            unsealed=ask(child,2,data=struct.pack("<Q",0))["result"]
            for op in (5,17,18):ask(child,op,a=unsealed,expected=68)
            ask(child,16,a=unsealed,b=b,expected=68);ask(child,16,a=a,b=unsealed,expected=68);ask(child,8,a=unsealed)
            prior=derive_info(child,d);before=ask(child,0)
            raw=command(16,a=a,b=b)[8:]
            for length in range(len(raw)):
                reply=child.request_raw(struct.pack("<Q",length)+raw[:length]);need(reply["status"]==64 and not reply["data_hex"],"Truncated derive frame accepted")
            malformed=[command(9),command(19),command(25),command(27),command(16,a=a,b=b,arg=1),command(16,a=a,b=b,key=b"x"),command(16,a=a,b=b,data=b"x"),command(17,a=d,b=a),command(17,a=d,arg=1),command(18,a=d,b=a),command(18,a=d,data=b"x"),command(26,a=a)]
            for wire in malformed:
                reply=child.request_raw(wire);need(reply["status"]==64 and not reply["data_hex"] and reply["result"]==0,"Malformed derive input published output")
            for offset in (40,48,56):
                wire=bytearray(command(16,a=a,b=b));struct.pack_into("<Q",wire,8+offset,(1<<64)-1)
                reply=child.request_raw(bytes(wire));need(reply["status"]==64,"Length confusion accepted")
            need(derive_info(child,d)==prior,"Rejected frames changed private derived data")
            after=ask(child,0);need((before["live_objects"],before["live_blocks"])==(after["live_objects"],after["live_blocks"]),"Rejected frames allocated")
            clone=ask(child,5,a=d)["result"]
            for handle in (a,b,d):ask(child,8,a=handle)
            compare(child,clone,baseline);ask(child,16,a=a,b=b,expected=65);clear(child,[clone]);ask(child,26)
        finally:finish(child)
        passed("typed-data-owner-cannot-issue-root-or-finality-authority",root_boundary_refusals=refusals,private_kind=7,application_root_recomputed=False,native_verified_context_issued=False)
        passed("actual-custody-complete-clone-drop-and-strict-frame-refusals",all_truncations=64,malformed_frames=len(malformed)+3,source_owners_released_before_get=True)
        private=DeltaPrivate(builder.images["owner"],output/"private-capacities-and-last-serial.jsonl")
        try:
            private.ask(0)
            a=private.ask(2,data=struct.pack("<Q",0))["result"];a=private.ask(4,a=a)["result"]
            b=private.ask(2,data=struct.pack("<Q",1))["result"];private.ask(3,a=b,data=fields((b"n",b"k",b"value")));b=private.ask(4,a=b)["result"]
            raw=command(16,a=a,b=b)[8:]
            for cap in (0,1,63):
                code,out,before=private.invoke(raw,cap=cap);need(code==6 and out==b"\xa5"*cap and private.heap.read()==before,"Short output touched private custody")
            for cap in (64,4095):
                code,out,before=private.invoke(raw,cap=cap);expected=bytearray(before);struct.pack_into("<Q",expected,88,4096)
                need(code==3 and out==b"\xa5"*cap and private.heap.read()==expected,"Output growth published data or changed ownership")
            private.counter(48,(1<<64)-1)
            d=private.ask(16,a=a,b=b)["result"];need(d==(1<<64)-1,"Derivation final serial was not exact")
            original_info=private.ask(17,a=d)["data_hex"]
            private.ask(16,a=a,b=b,expected=67);private.ask(5,a=d,expected=67)
            need(private.ask(17,a=d)["data_hex"]==original_info,"Serial refusal altered derived data")
            for handle in (a,b,d):private.ask(8,a=handle)
            private.ask(26);need(private.heap.read()==bytes(private.heap.n),"Private complete drop did not erase arena")
        finally:private_logs.append(private.close())
        private=DeltaPrivate(builder.images["owner"],output/"private-sequence-exhaustion.jsonl")
        try:
            private.ask(0);private.counter(64,(1<<64)-1)
            code,out,before=private.invoke(command(16,a=1,b=2)[8:])
            need(code==6 and private.heap.read()==before and out==b"\xa5"*len(out),"Sequence overflow wrote output or private heap")
        finally:private_logs.append(private.close())
        passed("actual-guarded-native-short-output-serial-and-sequence-boundaries",production_counter_injection=False,full_native_release=True)
        growth_rows=[(b"n",index.to_bytes(8,"big"),bytes([index])*3500) for index in range(8)]
        growth=reference("actual-derive-growth-reference",fixture([],growth_rows))
        child=session("actual-derive-relocation",trace=True)
        try:
            a=rows_owner(child,[]);b=rows_owner(child,growth_rows)
            need(all(len(fields(row))+64<4096 for row in growth_rows),"Private growth fixture must not grow transport input")
            before=ask(child,0);d=ask(child,16,a=a,b=b)["result"]
            need(before["live_objects"]==2,"Growth setup leaked objects")
            for handle in (a,b):ask(child,8,a=handle)
            compare(child,d,growth);clear(child,[d]);ask(child,26)
        finally:relocation=finish(child)
        trace=(child.output/"syscalls.raw").read_text()
        heaps=re.findall(r"mmap\(NULL, 65536, PROT_READ\|PROT_WRITE, MAP_PRIVATE\|MAP_ANONYMOUS, -1, 0\)\s*=\s*(0x[0-9a-f]+)",trace)
        moves=re.findall(r"mremap\((0x[0-9a-f]+), (\d+), (\d+), MREMAP_MAYMOVE\)\s*=\s*(0x[0-9a-f]+)",trace)
        need(len(heaps)==1 and moves and moves[0][0]==heaps[0] and moves[0][1]=="65536" and moves[0][0]!=moves[0][3],"No actual private derivation reservation relocation")
        need(relocation["exit_code"]==0 and relocation["cleanup"] is None,"Relocated native child did not exit naturally")
        passed("actual-kernel-private-derivation-reservation-relocation",rows=len(growth_rows),moves=[list(row) for row in moves],complete_operations_read=True)
        full=reference("actual-million-target-derive",b"\1"+struct.pack("<2Q",MAX_ENTRIES,0))
        over=reference("actual-million-plus-one-derived-operations",b"\1"+struct.pack("<2Q",MAX_ENTRIES,1))
        same=reference("actual-million-unchanged-derive",b"\1"+struct.pack("<2Q",MAX_ENTRIES,2))
        need(full["status"]==0 and full["count"]==MAX_ENTRIES and full["root_calls"]==2,"Original million derivation failed")
        need(over["status"]==121 and over["root_calls"]==2 and over["base_count"]==1 and over["target_count"]==MAX_ENTRIES,"Original actual overbound vector did not refuse")
        need(same["status"]==0 and same["count"]==0 and same["root_calls"]==2,"Original million unchanged rows did not omit all")
        child=session("full-million-derive-native")
        try:
            a=rows_owner(child,[]);extra=rows_owner(child,[(b"stream",bytes(8),bytes([99]))])
            builder_handle=ask(child,2,data=struct.pack("<Q",MAX_ENTRIES))["result"];begun=time.monotonic()
            def payloads():
                for index in range(1,MAX_ENTRIES+1):
                    yield fields((b"stream",index.to_bytes(8,"big"),bytes([index%251])))
            def progress(count):
                if count%131072==0:
                    print(json.dumps({"actual_target_rows":count,"seconds":time.monotonic()-begun}),flush=True)
            need(append_rows(child,3,builder_handle,payloads(),progress=progress,window=32)==MAX_ENTRIES,"Million private row append count")
            b=ask(child,4,a=builder_handle)["result"]
            d=ask(child,16,a=a,b=b)["result"];compare(child,d,full)
            before=ask(child,0)
            refusal=ask(child,16,a=extra,b=b,expected=121);after=ask(child,0)
            need(refusal["result"]==0 and not refusal["data_hex"],"Overbound producer published data")
            need((before["live_objects"],before["live_blocks"])==(after["live_objects"],after["live_blocks"]),"Overbound derivation allocated or lost inputs")
            zero=ask(child,16,a=b,b=b)["result"];compare(child,zero,same)
            clone=ask(child,5,a=d)["result"]
            for handle in (a,extra,b,d,zero):ask(child,8,a=handle)
            compare(child,clone,full);clear(child,[clone]);ask(child,26)
        finally:full_receipt=finish(child)
        need(full_receipt["exit_code"]==0 and full_receipt["cleanup"] is None,"Million derivation did not naturally close")
        passed("actual-million-canonical-operations-limit-plus-one-and-unchanged",target_rows=MAX_ENTRIES,derived_operations=MAX_ENTRIES,overbound_operations=MAX_ENTRIES+1,unchanged_operations=0,full_original_digests=True,complete_metadata_and_roots=True,child_budget_seconds=240,actual_native_seconds=full_receipt["elapsed_ns"]/1e9)
        controller=controller_deadline_probe(output/"controller-deadline")
        passed("real-child-late-controller-cleanup-single-deadline",controller=controller,production_wait_budget_seconds=3.0)
        child=session("actual-derive-enomem",trace=True,inject_mremap=True);fault_seen=False;setup=False;completed_before=None
        try:
            a=rows_owner(child,[]);b=rows_owner(child,growth_rows);completed_before=len(child.commands);setup=True
            try:ask(child,16,a=a,b=b)
            except (RuntimeError,BrokenPipeError):fault_seen=True
        finally:receipt=finish(child,True)
        trace=(child.output/"syscalls.raw").read_text();stderr=(child.output/"stderr.raw").read_bytes()
        need(setup and fault_seen and receipt["exit_code"]==72 and receipt["cleanup"] is None and stderr==b"SVPFAIL1"+struct.pack("<Q",72),"Real derivation ENOMEM was not naturally refused")
        need(receipt["commands"]==completed_before and receipt["cleanup_actual_seconds"]<3,"Failed derive published response or exceeded cleanup budget")
        heaps=re.findall(r"mmap\(NULL, 65536, PROT_READ\|PROT_WRITE, MAP_PRIVATE\|MAP_ANONYMOUS, -1, 0\)\s*=\s*(0x[0-9a-f]+)",trace)
        failed=re.search(r"mremap\((0x[0-9a-f]+), 65536, (\d+), MREMAP_MAYMOVE\)\s*=\s*-1 ENOMEM[^\n]*INJECTED",trace)
        need(len(heaps)==1 and failed and failed.group(1)==heaps[0] and re.search(r"exit\(72\)",trace),"Injected syscall did not hit private derivation reservation")
        passed("actual-private-derivation-reservation-enomem-no-issued-owner",completed_setup_commands=completed_before,cleanup_actual_seconds=receipt["cleanup_actual_seconds"],cleanup_budget_seconds=3,native_exit=72,cleanup_signal=None)
    except BaseException as error:primary={"error":repr(error),"traceback":traceback.format_exc()}
    finally:
        if builder is not None:
            try:
                builder.check();(output/"source-inputs.after.json").write_text(json.dumps(builder.inputs,sort_keys=True,indent=2)+"\n")
            except BaseException as error:source_errors.append(repr(error))
        report={"schema":"trnm.state-import-derive-native-qualification.v1","status":"PASS" if primary is None and not source_errors else "FAIL",
         "build":None if builder is None else getattr(builder,"report",None),"original":original_receipt,"oracle_cases":oracle_cases,
         "controls":controls,"controls_total":len(controls),"native_processes":processes,"native_commands":sum(p["commands"] for p in processes),
         "private_journals":private_logs,"command_journals":command_logs,"source_after":{"status":"PASS" if not source_errors else "FAIL","errors":source_errors},
         "elapsed_ns":time.monotonic_ns()-started,"primary_error":primary,"runtime_host_proxy":False,
         "source_finality_verified":False,"verified_source_checkpoint_issued":False,"application_root_recomputed":False,
         "original_authenticated_derive_success_claimed":False,"canonical_derived_data_only":True,"protocol_max_entries":MAX_ENTRIES}
        (output/"report.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
        print(json.dumps({k:report[k] for k in ("status","controls_total","native_commands","elapsed_ns","primary_error","source_after")},sort_keys=True),flush=True)
    return report
def main():
    if not __debug__:raise RuntimeError("Optimized Python is not admitted")
    parser=argparse.ArgumentParser();parser.add_argument("--output",type=Path,required=True);args=parser.parse_args()
    return int(qualify(args.output)["status"]!="PASS")
if __name__=="__main__":raise SystemExit(main())
