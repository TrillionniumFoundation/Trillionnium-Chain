"""Actual original M13 row differential and physical private-owner controls."""
from __future__ import annotations
import argparse,ctypes,hashlib,json,os,re,shutil,struct,subprocess,time,tomllib,traceback
from pathlib import Path
from .build import Build,HERE,REPOSITORY,identity
from hia.platform.execution_state.native_io import Session,command,decode
from hia.platform.execution_state.physical import Guarded
from hia.platform.execution_state.rust_oracle import clean_build_environment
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
    generated=output/"original-rowset.rs";generated.write_bytes(raw+b"\n"+adapter)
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
    executable=output/"original-rowset"
    run([rustc,"--edition=2024","-O","-L","dependency="+str(dependency),"-L",native,*arguments,str(generated),"-o",str(executable)],output,"adapter-rustc",env=environment)
    need(source.read_bytes()==raw,"Original source changed")
    return executable,{"source":identity(raw),"adapter":identity(adapter),"compiled_source":identity(generated.read_bytes()),"executable":identity(executable.read_bytes()),"dependencies":artifacts,"rustc_version":version,"original_source_prefix_exact":generated.read_bytes().startswith(raw+b"\n"),"verified_export_constructed":False,"finality_verifier_called":False}
def fixture_leaf(fields):
    domain=b"trnm.migration.export-row.v0";raw=len(domain).to_bytes(8,"big")+domain
    raw+=b"".join(len(p).to_bytes(8,"big")+p for p in fields)
    return hashlib.sha256(raw).digest()
def row_bytes(fields,mode,supplied=None):
    raw=struct.pack("<3Q",*map(len,fields))+b"".join(fields)
    return raw+((fixture_leaf(fields) if supplied is None else supplied) if mode==1 else b"")
def original(executable,output,name,mode,rows):
    raw=bytes([mode])+struct.pack("<Q",len(rows))+b"".join(rows);(output/(name+".stdin")).write_bytes(raw)
    result=run([str(executable)],output,name,raw=raw);need(not result.stderr and len(result.stdout) in (8,104),"Original extent")
    status=struct.unpack_from("<Q",result.stdout)[0];need((status==0)==(len(result.stdout)==104),"Original status/output mismatch")
    return status,result.stdout[8:],{"input":identity(raw),"stdout":identity(result.stdout),"status":status}
def info(session,handle):
    result=session.request(7,handle);need(result["status"]==0,("info",result));raw=bytes.fromhex(result["data_hex"]);need(len(raw)==136,"Info shape")
    return struct.unpack_from("<5Q",raw),raw[40:],result
class Private:
    """Guarded native qualification; heap bytes are not production pipe inputs."""
    def __init__(self,image,path):
        import mmap
        self.code=mmap.mmap(-1,len(image),prot=3);self.code.write(image)
        pointer=ctypes.addressof(ctypes.c_ubyte.from_buffer(self.code));libc=ctypes.CDLL(None,use_errno=True)
        libc.mprotect.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int];need(libc.mprotect(pointer,len(image),5)==0,"Private RX")
        self.fn=ctypes.CFUNCTYPE(ctypes.c_uint32,ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64)(pointer)
        self.heap=Guarded(65536,bytes(65536));self.path=path;self.stream=path.open("x");self.calls=0;self.injections=0
    def invoke(self,raw,cap=4096,hcap=None):
        source=Guarded(len(raw),raw,True);output=Guarded(cap,b"\xa5"*cap);before=self.heap.read();self.calls+=1
        try:
            record={"kind":"native-start","index":self.calls,"input_hex":raw.hex(),"heap_before_hex":before.hex(),"output_capacity":cap,"heap_capacity":self.heap.n if hcap is None else hcap}
            self.stream.write(json.dumps(record,sort_keys=True)+"\n");self.stream.flush()
            code=self.fn(source.address,source.n,output.address,output.n,self.heap.address,self.heap.n if hcap is None else hcap)
            result=output.read();source.check();output.check();self.heap.check();need(source.read()==raw,"Readonly native input changed")
            record.update(kind="native-complete",code=code,output_hex=result.hex(),heap_after_hex=self.heap.read().hex())
            self.stream.write(json.dumps(record,sort_keys=True)+"\n");self.stream.flush();return code,result,before
        finally:source.close();output.close()
    def ask(self,op,a=0,arg=0,data=b"",expected=0):
        code,out,_=self.invoke(command(op,a=a,arg=arg,data=data)[8:]);need(code==(4 if op==26 else 1),("private code",op,code))
        n=64+struct.unpack_from("<Q",out,40)[0];result=decode(out[:n]);need(result["status"]==expected,("private status",result,expected));return result
    def counter(self,offset,value):
        need(offset in (48,64),"Only serial/sequence private fixtures")
        before=self.heap.read();ctypes.memmove(self.heap.address+offset,struct.pack("<Q",value),8);self.injections+=1
        self.stream.write(json.dumps({"kind":"private-counter-fixture","offset":offset,"value":value,"heap_before_hex":before.hex(),"heap_after_hex":self.heap.read().hex(),"production_input":False},sort_keys=True)+"\n");self.stream.flush()
    def close(self):
        self.stream.close();self.heap.close();self.code.close()
        return {"file":self.path.name,**identity(self.path.read_bytes()),"actual_native_calls":self.calls,"private_counter_fixtures":self.injections}
def finish_fault(child,*,monotonic=None):
    """One deadline; an overdue controller still requests termination without waiting."""
    import signal
    if child.finished:return child.receipt
    child.finished=True;clock=time.monotonic if monotonic is None else monotonic
    actual_begun=time.monotonic();begun=clock();deadline=begun+3.0;kill_at=begun+2.5
    cleanup=None
    def kill_group():
        at=time.monotonic_ns()
        try:os.killpg(child.process.pid,signal.SIGKILL);outcome="sent";error=None
        except ProcessLookupError:outcome="already_exited";error=None
        except OSError as failure:outcome="failed";error=repr(failure)
        result={"signal":"SIGKILL","outcome":outcome,"elapsed_ns":time.monotonic_ns()-at}
        if error is not None:result["signal_error"]=error
        return result
    try:
        child.process.stdin.close()
        while True:
            now=clock();exited=child.process.poll() is not None
            if exited and not child.selector.get_map():break
            if now>=deadline:
                # A scheduling pause can skip kill_at entirely. Expiry must
                # still signal the real process group, never start a new wait.
                attempt=kill_group()
                cleanup={**(cleanup or {}),"error":"shared cleanup deadline expired","deadline_expired":True,"deadline_signal":attempt}
                child.process.poll()
                break
            if not exited and now>=kill_at and cleanup is None:cleanup=kill_group()
            left=deadline-clock()
            if left<=0:continue
            for key,mask in child.selector.select(min(left,0.05)):
                if key.data=="stdin":child.selector.unregister(key.fileobj)
                else:child._read_ready(key)
        child.process.poll()
    except BaseException as error:
        cleanup={**(cleanup or {}),"error":repr(error)}
        if child.process.poll() is None:
            cleanup["final_signal"]=kill_group()
            left=deadline-clock()
            if left>0:
                try:child.process.wait(timeout=left)
                except subprocess.TimeoutExpired:cleanup["reap_error"]="shared cleanup deadline expired"
            child.process.poll()
    finally:
        child.selector.close()
        for file in (child.stdin_log,child.stdout_log,child.stderr_log):file.flush();file.close()
        child.process.stdout.close();child.process.stderr.close()
        child.process.poll()
        elapsed=time.monotonic()-actual_begun
        if cleanup is not None:
            cleanup["reaped"]=child.process.returncode is not None
            cleanup["pending_reap"]=child.process.returncode is None
        child.cleanup=cleanup
        child.receipt={"schema":"trnm.execution-state-native-process.v1","executable":child.elf_identity,"pid":child.process.pid,
         "exit_code":child.process.returncode,"clean_close":child.closed,"elapsed_ns":time.monotonic_ns()-child.started,
         "wall_limit_seconds":child.seconds,"cleanup_limit_seconds":3.0,"cleanup_actual_seconds":elapsed,
         "cleanup_deadline_elapsed_seconds":clock()-begun,"cleanup_test_clock":monotonic is not None,
         "cleanup_shared_deadline":True,"cleanup":cleanup,"failure":child.failure,
         "stdin_attempted_bytes":child.attempted,"stdin_actual_write_bytes":child.written,
         "stdout_bytes":child.received,"stderr_bytes":child.stderr_bytes,"unconsumed_stdout_hex":child.buffer.hex(),
         "files":{name:identity((child.output/name).read_bytes()) for name in ("stdin.raw","stdout.raw","stderr.raw")},
         "commands":len(child.commands),"runtime_host_proxy":False,"instrumentation":child.instrumentation}
        if (child.output/"syscalls.raw").is_file():child.receipt["syscall_trace"]=identity((child.output/"syscalls.raw").read_bytes())
        (child.output/"receipt.json").write_text(json.dumps(child.receipt,sort_keys=True,indent=2)+"\n")
    return child.receipt

def controller_deadline_probe(output):
    """Real child, explicitly synthetic clock; tests only overdue cleanup control."""
    import selectors,signal,sys,types
    output.mkdir(mode=0o700)
    process=subprocess.Popen([sys.executable,"-c","import time;time.sleep(30)"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
      stderr=subprocess.PIPE,start_new_session=True,cwd=output,env={"PATH":""},umask=0o077,bufsize=0)
    child=types.SimpleNamespace(process=process,output=output,elf_identity={"kind":"controller-regression-python-child"},
      started=time.monotonic_ns(),seconds=30,finished=False,closed=False,cleanup=None,failure="explicit synthetic scheduling-delay fixture",
      attempted=0,written=0,received=0,stderr_bytes=0,buffer=bytearray(),commands=[],instrumentation={"native_execution":False,"synthetic_controller_clock":True})
    for name in ("stdin","stdout","stderr"):setattr(child,name+"_log",(output/(name+".raw")).open("xb"))
    for file in (process.stdin,process.stdout,process.stderr):os.set_blocking(file.fileno(),False)
    child.selector=selectors.DefaultSelector()
    child.selector.register(process.stdout,selectors.EVENT_READ,"stdout");child.selector.register(process.stderr,selectors.EVENT_READ,"stderr")
    child._read_ready=lambda key:Session._read_ready(child,key)
    ticks=iter((0.0,3.1));clock=lambda:next(ticks,3.1)
    receipt=None;observed=None;fixture_cleanup=None
    try:
        need(process.poll() is None,"Deadline fixture must start with a real live child")
        receipt=finish_fault(child,monotonic=clock)
        cleanup=receipt["cleanup"]
        need(cleanup is not None and cleanup.get("deadline_expired") is True and cleanup.get("error")=="shared cleanup deadline expired","Late controller failed to retain timeout")
        need(cleanup["deadline_signal"]["signal"]=="SIGKILL" and cleanup["deadline_signal"]["outcome"]=="sent","Late controller did not signal actual live group")
        need(receipt["cleanup_test_clock"] and receipt["cleanup_deadline_elapsed_seconds"]==3.1,"Synthetic scheduling jump not disclosed")
        need(cleanup["pending_reap"]==(receipt["exit_code"] is None),"Unreaped state was not recorded")
        # This separate regression observer verifies signal delivery. It is not
        # part of finish_fault and never adds a second production cleanup window.
        observed=process.wait(timeout=1.0)
        need(observed==-signal.SIGKILL,"Overdue controller did not terminate the real child")
    finally:
        if process.poll() is None:
            fixture_cleanup="probe-finalizer-SIGKILL"
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            process.wait(timeout=1.0)
        if not child.finished:finish_fault(child)
        result={"schema":"trnm.state-import-controller-deadline-probe.v1","synthetic_clock":[0.0,3.1],
         "actual_child":True,"native_execution":False,"production_helper_wait_budget_seconds":3.0,
         "receipt":receipt,"observer_exit_code":observed,"probe_finalizer":fixture_cleanup,"child_reaped":process.returncode is not None}
        (output/"probe.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    need(fixture_cleanup is None,"Fixture finalizer, rather than production helper, terminated child")
    return result

def qualify(output,stream_rows=65_569):
    output=output.absolute();output.mkdir(mode=0o700);builder=None;primary=None;controls=[];processes=[];oracle_rows=[];journals=[];source_errors=[]
    started=time.monotonic_ns();original_receipt=None
    def passed(name,**details):
        controls.append({"name":name,"status":"PASS",**details});print(json.dumps({"control":name,"status":"PASS"},sort_keys=True),flush=True)
    def session(name,**kwargs):return Session(builder.executable,output/name,**kwargs)
    def finish(child):
        receipt=child.finish(allow_failure=not child.closed);processes.append(receipt);return receipt
    def ask(child,op,a=0,arg=0,data=b"",expected=0):
        result=child.request(op,a=a,arg=arg,data=bytes(data));need(result["status"]==expected,(op,result,expected));return result
    try:
        need(stream_rows>=65_569,"Qualification must cross old whole-message and streaming hash ceilings")
        builder=Build(output/"build");builder.build();executable,original_receipt=original_build(output/"original")
        oracle_dir=output/"oracle";oracle_dir.mkdir(mode=0o700);native=session("differential")
        try:
            total_cases=0;counts=(0,1,2,3,4,5,6,7,8,9,15,16,17,31,32,33,63,64,65,127,128,129,257)
            for count in counts:
                fields=[(b"accounts"+bytes([n//128]),n.to_bytes(4,"big"),bytes([n%251])*(n%71)) for n in range(count)]
                for mode in ((2,1) if count else (2,)):
                    name=f"positive-{mode}-{count}";rows=[row_bytes(row,mode) for row in fields]
                    status,expected,receipt=original(executable,oracle_dir,name,mode,rows);oracle_rows.append({"name":name,**receipt});need(status==0,name)
                    old=ask(native,mode,data=struct.pack("<Q",count)+(expected[:32] if mode==1 else b""))["result"]
                    ask(native,5,old,expected=68);ask(native,6,old,expected=68)
                    for index,row in enumerate(rows):need(ask(native,3,old,data=row)["result"]==index+1,"Append count")
                    sealed=ask(native,4,old)["result"];need(sealed!=old,"Seal did not consume builder");ask(native,7,old,expected=65)
                    ask(native,3,sealed,data=rows[0] if rows else b"",expected=68)
                    values,actual,observation=info(native,sealed)
                    need(values==(mode,count,count,sum(sum(map(len,row)) for row in fields),1) and actual==expected,(name,values,actual.hex(),expected.hex()))
                    cloned=ask(native,5,sealed)["result"];ask(native,8,sealed);ask(native,7,sealed,expected=65)
                    if count:
                        for index in sorted({0,count//2,count-1}):need(bytes.fromhex(ask(native,6,cloned,arg=index)["data_hex"])==row_bytes(fields[index],1),(name,"complete held row",index))
                    ask(native,6,cloned,arg=count,expected=86);ask(native,8,cloned);ask(native,8,cloned,expected=65);total_cases+=1
            passed("actual-original-odd-even-merkle-and-both-row-commitments",cases=total_cases,counts=list(counts))
            bad_cases=[
             ("empty-namespace",[(b"",b"k",b"v")]),("long-namespace",[(b"n"*129,b"k",b"v")]),
             ("empty-key",[(b"n",b"",b"v")]),("long-key",[(b"n",b"k"*65537,b"v")]),
             ("duplicate",[(b"n",b"k",b"a"),(b"n",b"k",b"b")]),
             ("descending-key",[(b"n",b"z",b"a"),(b"n",b"a",b"b")]),
             ("descending-namespace",[(b"z",b"a",b"a"),(b"a",b"z",b"b")]),
             ("earlier-order-before-later-invalid",[(b"n",b"k",b"a"),(b"n",b"k",b"b"),(b"",b"a",b"x")])]
            for prefix in RESERVED:bad_cases.extend([(prefix.decode(),[(prefix,b"k",b"v")]),(prefix.decode()+"-suffix",[(prefix+b"\0suffix",b"k",b"v")])])
            failures=0
            for label,fields in bad_cases:
                for mode in (1,2):
                    name=f"negative-{mode}-{label}";rows=[row_bytes(row,mode) for row in fields]
                    status,_,receipt=original(executable,oracle_dir,name,mode,rows);oracle_rows.append({"name":name,**receipt});need(status in (80,81,82),name)
                    handle=ask(native,mode,data=struct.pack("<Q",len(rows))+(b"\x01"*32 if mode==1 else b""))["result"];observed=None
                    for row in rows:
                        before=info(native,handle)[:2];response=native.request(3,handle,data=row)
                        if response["status"]:
                            observed=response["status"];need(info(native,handle)[:2]==before,"Rejected append changed retained rows");break
                    need(observed==status,(name,observed,status));ask(native,8,handle);failures+=1
            for name,fields in (("checksum",(b"n",b"k",b"v")),("checksum-before-forbidden",(RESERVED[0],b"k",b"v"))):
                rows=[row_bytes(fields,1,b"\0"*32)];status,_,receipt=original(executable,oracle_dir,name,1,rows);oracle_rows.append({"name":name,**receipt})
                handle=ask(native,1,data=struct.pack("<Q",1)+b"\x01"*32)["result"];ask(native,3,handle,data=rows[0],expected=status);ask(native,8,handle);failures+=1
            passed("actual-original-row-errors-order-and-authority-prefixes",cases=failures)
            for mode in (1,2):
                maximum=ask(native,mode,data=struct.pack("<Q",MAX_ROWS)+(b"\x01"*32 if mode==1 else b""))["result"];ask(native,4,maximum,expected=83);ask(native,8,maximum)
                ask(native,mode,data=struct.pack("<Q",MAX_ROWS+1)+(b"\x01"*32 if mode==1 else b""),expected=83)
            ask(native,1,data=struct.pack("<Q",0)+b"\x01"*32,expected=83);ask(native,1,data=struct.pack("<Q",1)+b"\0"*32,expected=84)
            handle=ask(native,1,data=struct.pack("<Q",1)+b"\x01"*32)["result"];ask(native,4,handle,expected=83)
            payload=row_bytes((b"n",b"k",b"v"),1);ask(native,3,handle,data=payload);before=info(native,handle)[:2]
            ask(native,4,handle,expected=84);ask(native,4,handle,expected=84);ask(native,3,handle,data=payload,expected=83)
            need(info(native,handle)[:2]==before,"Root mismatch/excess append changed builder");ask(native,8,handle)
            passed("original-row-count-domain-and-fixed-root-refusal",semantic_maximum=MAX_ROWS,actual_maximum_rows_allocated=False)
            base=command(2,data=struct.pack("<Q",0))[8:]
            for n in range(len(base)):
                raw=base[:n];response=native.request_raw(struct.pack("<Q",len(raw))+raw)
                need(response["status"]==64 and response["live_objects"]==0,("truncated frame",n,response))
            for offset,value in ((0,0),(8,9),(16,1),(24,1),(32,1),(40,1),(48,7),(56,1)):
                raw=bytearray(base);struct.pack_into("<Q",raw,offset,value);response=native.request_raw(struct.pack("<Q",len(raw))+raw)
                need(response["status"]==64 and response["live_objects"]==0,("header",offset,response))
            ask(native,7,(1<<64)-1,expected=65);passed("actual-transport-all-truncations-and-field-confusion",truncations=len(base),field_mutations=8);ask(native,26)
        finally:receipt=finish(native)
        need(receipt["exit_code"]==0 and receipt["clean_close"],"Differential process did not erase/close")

        for mode in (1,2):
            fields=[(b"n"*128,b"k"*65536,b"\x80\0full-value"*(MAX_VALUE//12)+b"z"*(MAX_VALUE%12))]
            need(len(fields[0][2])==MAX_VALUE,"Maximum value fixture")
            name=f"maximum-fields-{mode}";rows=[row_bytes(row,mode) for row in fields]
            status,expected,receipt=original(executable,oracle_dir,name,mode,rows);oracle_rows.append({"name":name,**receipt});need(status==0,name)
            native=session(name,trace=True)
            try:
                handle=ask(native,mode,data=struct.pack("<Q",1)+(expected[:32] if mode==1 else b""))["result"]
                mutable=bytearray(rows[0]);ask(native,3,handle,data=mutable);mutable[:]=b"\x5a"*len(mutable)
                sealed=ask(native,4,handle)["result"];need(info(native,sealed)[1]==expected,"Maximum field digests")
                clone=ask(native,5,sealed)["result"];ask(native,8,sealed)
                need(bytes.fromhex(ask(native,6,clone)["data_hex"])==row_bytes(fields[0],1),"Full held maximum row changed with caller")
                ask(native,26)
            finally:receipt=finish(native)
            trace=(native.output/"syscalls.raw").read_text()
            moves=re.findall(r"mremap\((0x[0-9a-f]+),\s*(\d+),\s*(\d+),\s*MREMAP_MAYMOVE\)\s*=\s*(0x[0-9a-f]+)",trace)
            need(receipt["exit_code"]==0 and moves and any(old!=new for old,oldn,newn,new in moves),"Actual relocated arena missing")
            passed(name,namespace_bytes=128,key_bytes=65536,value_bytes=MAX_VALUE,actual_mremaps=[list(row) for row in moves])
        large_invalid=(b"n",b"k",b"v"*(MAX_VALUE+1));native=session("maximum-plus-one")
        try:
            for mode in (1,2):
                rows=[row_bytes(large_invalid,mode)];name=f"value-cap-plus-one-{mode}"
                status,_,receipt=original(executable,oracle_dir,name,mode,rows);oracle_rows.append({"name":name,**receipt})
                handle=ask(native,mode,data=struct.pack("<Q",1)+(b"\x01"*32 if mode==1 else b""))["result"]
                ask(native,3,handle,data=rows[0],expected=status);need(info(native,handle)[0][2]==0,"Oversize retained");ask(native,8,handle)
            ask(native,26)
        finally:receipt=finish(native)
        need(receipt["exit_code"]==0,"Oversize process");passed("actual-original-value-cap-plus-one",value_bytes=MAX_VALUE+1)
        fields=[(b"n",n.to_bytes(8,"big"),bytes([n%251])) for n in range(stream_rows)]
        rows=[row_bytes(row,1) for row in fields]
        status,expected,receipt=original(executable,oracle_dir,"full-stream",1,rows);oracle_rows.append({"name":"full-stream",**receipt});need(status==0,"Original full stream")
        native=session("full-stream",seconds=240)
        try:
            source=ask(native,1,data=struct.pack("<Q",stream_rows)+expected[:32])["result"]
            target=ask(native,2,data=struct.pack("<Q",stream_rows))["result"]
            for n,row in enumerate(rows):
                ask(native,3,source,data=row);ask(native,3,target,data=row[:-32])
                if (n+1)%16384==0:print(json.dumps({"full_stream_rows_retained_per_owner":n+1},sort_keys=True),flush=True)
            source_sealed=ask(native,4,source)["result"];target_sealed=ask(native,4,target)["result"]
            need(info(native,source_sealed)[1]==expected and info(native,target_sealed)[1]==expected,"Full source/target stream commitment")
            for handle in (source_sealed,target_sealed):need(bytes.fromhex(ask(native,6,handle,arg=stream_rows-1)["data_hex"])==rows[-1],"Full stream last row")
            ask(native,26)
        finally:receipt=finish(native)
        need(receipt["exit_code"]==0 and receipt["clean_close"],"Full stream close")
        passed("complete-stream-beyond-prior-bounded-kernels",rows_per_owner=stream_rows,owners=2,actual_native_commands=receipt["commands"],finality_verified=False)
        private=Private(builder.images["owner"],output/"private-lifetime.jsonl")
        try:
            for cap,hcap in ((63,65536),(4096,4095)):
                code,out,before=private.invoke(command(2,data=struct.pack("<Q",0))[8:],cap=cap,hcap=hcap)
                need(code==6 and out==b"\xa5"*cap and private.heap.read()==before,"Short ABI mutated")
            handle=private.ask(2,data=struct.pack("<Q",1))["result"];large=row_bytes((b"n",b"k",b"v"*65536),2)
            code,out,before=private.invoke(command(3,handle,data=large)[8:]);after=private.heap.read()
            need(code==2 and out[:8]!=b"SVPR0001" and before[:80]==after[:80] and before[88:]==after[88:],"Reservation changed ownership")
            need(struct.unpack_from("<Q",after,80)[0]>private.heap.n,"Missing native growth request")
            data=row_bytes((b"n",b"k",b"value"),2);private.ask(3,handle,data=data)
            sealed=private.ask(4,handle)["result"];private.ask(3,handle,data=data,expected=65)
            clone=private.ask(5,sealed)["result"];private.ask(8,sealed)
            need(bytes.fromhex(private.ask(6,clone)["data_hex"])==row_bytes((b"n",b"k",b"value"),1),"Private held bytes")
            private.ask(26);need(private.heap.read()==bytes(private.heap.n),"Actual orderly close not zero")
        finally:journals.append(private.close())
        passed("guarded-readonly-input-reservation-consumption-and-zeroed-close",physical_native_calls=journals[-1]["actual_native_calls"])
        private=Private(builder.images["owner"],output/"private-counters.jsonl")
        try:
            private.ask(0);private.counter(48,(1<<64)-1);handle=private.ask(2,data=struct.pack("<Q",0))["result"]
            need(handle==(1<<64)-1,"Last serial");private.ask(2,data=struct.pack("<Q",0),expected=67);private.ask(4,handle,expected=67)
            private.ask(8,handle);private.ask(26);need(private.heap.read()==bytes(private.heap.n),"Serial cleanup")
        finally:journals.append(private.close())
        private=Private(builder.images["owner"],output/"private-sequence.jsonl")
        try:
            private.ask(0);private.counter(64,(1<<64)-1);code,out,before=private.invoke(command(2,data=struct.pack("<Q",0))[8:])
            need(code==6 and private.heap.read()==before and out==b"\xa5"*len(out),"Sequence overflow changed owner")
        finally:journals.append(private.close())
        passed("private-fixture-serial-and-sequence-never-wrap",production_counter_injection=False)
        controller_probe=controller_deadline_probe(output/"controller-deadline")
        native=session("actual-enomem",trace=True,inject_mremap=True);fault_seen=False;appended=0
        try:
            try:
                handle=ask(native,2,data=struct.pack("<Q",32))["result"]
                for index in range(32):
                    # Each frame fits the initial 4096-byte input/output maps.
                    # The first mremap therefore grows the retained private heap.
                    payload=row_bytes((b"n",index.to_bytes(2,"big"),b"v"*3500),2)
                    need(len(payload)+64<4096,"Fault fixture must not grow input")
                    need(ask(native,3,handle,data=payload)["result"]==index+1,"Fault-prefix append")
                    appended+=1
            except (RuntimeError,BrokenPipeError):fault_seen=True
        finally:
            receipt=finish_fault(native);processes.append(receipt)
        trace=(native.output/"syscalls.raw").read_text();stderr=(native.output/"stderr.raw").read_bytes()
        need(fault_seen and receipt["exit_code"]==72 and receipt["cleanup"] is None and stderr==b"SVPFAIL1"+struct.pack("<Q",72),"Allocation falsely succeeded or native terminal was not naturally observed")
        need(receipt["commands"]==appended+1 and appended<32 and receipt["cleanup_actual_seconds"]<3.0,"Fault completion/cleanup budget differs")
        heaps=re.findall(r"mmap\(NULL, 65536, PROT_READ\|PROT_WRITE, MAP_PRIVATE\|MAP_ANONYMOUS, -1, 0\)\s*=\s*(0x[0-9a-f]+)",trace)
        failed=re.search(r"mremap\((0x[0-9a-f]+), 65536, (\d+), MREMAP_MAYMOVE\)\s*=\s*-1 ENOMEM[^\n]*INJECTED",trace)
        need(len(heaps)==1 and failed and failed.group(1)==heaps[0],"Injected failure did not hit the actual private arena")
        need(re.search(r"exit\(72\)",trace),"Native FAIL72 terminal was not traced")
        passed("actual-private-arena-enomem-no-issued-success",completed_commands=receipt["commands"],retained_rows_before_refusal=appended,private_heap_address=heaps[0],requested_growth_bytes=int(failed.group(2)),cleanup_actual_seconds=receipt["cleanup_actual_seconds"],shared_cleanup_budget_seconds=3.0,explicit_fault_fixture=True,controller_deadline_probe=controller_probe)
    except BaseException as error:primary={"error":repr(error),"traceback":traceback.format_exc()}
    finally:
        if builder is not None:
            try:builder.check()
            except BaseException as error:source_errors.append(repr(error))
        report={"schema":"trnm.state-import-rows-native-qualification.v1","status":"PASS" if primary is None and not source_errors else "FAIL",
         "build":None if builder is None else getattr(builder,"report",None),"original":original_receipt,"oracle_cases":oracle_rows,
         "controls":controls,"controls_total":len(controls),"native_processes":processes,"native_commands":sum(row["commands"] for row in processes),
         "private_journals":journals,"source_after":{"status":"PASS" if not source_errors else "FAIL","errors":source_errors},
         "elapsed_ns":time.monotonic_ns()-started,"primary_error":primary,"runtime_host_proxy":False,
         "source_finality_verified":False,"verified_source_checkpoint_issued":False,"application_root_recomputed":False}
        (output/"report.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
        print(json.dumps({k:report[k] for k in ("status","controls_total","native_commands","elapsed_ns","primary_error","source_after")},sort_keys=True),flush=True)
    return report
def main():
    if not __debug__:raise RuntimeError("Optimized Python is not admitted")
    parser=argparse.ArgumentParser();parser.add_argument("--output",type=Path,required=True);parser.add_argument("--stream-rows",type=int,default=65_569)
    args=parser.parse_args();return int(qualify(args.output,stream_rows=args.stream_rows)["status"]!="PASS")
if __name__=="__main__":raise SystemExit(main())
