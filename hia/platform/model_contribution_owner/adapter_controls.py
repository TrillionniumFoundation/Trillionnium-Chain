"""Actual private adapter root-span controls against the original native root.

The product image supplies one private 32-byte root result span after proving
that its reusable output allocation is large enough. These controls invoke the
real adapter bytes, preserve the caller's whole output tail, and retain every
returned backing byte. They do not change the standalone root kernel's ABI.
"""
from __future__ import annotations
import hashlib,json,struct,sys,time,traceback
from pathlib import Path
from . import build
from .sha_controls import capture as sha_capture

WORKER=r'''
import ctypes,hashlib,json,mmap,os,signal,struct,sys
from pathlib import Path
request=json.loads(sys.stdin.buffer.read())
artifact=Path(request["artifact"]).read_bytes()
if hashlib.sha256(artifact).hexdigest()!=request["sha256"]:raise ValueError("Native artifact differs")
entry=request["entry"]
# Preserve the incoming SysV frame; provide the original adapter's private
# owner-heap pointer at [rbp+40]. The seventh argument is on the incoming stack.
trampoline=bytearray.fromhex("55 48 83 ec 40 48 8b 44 24 50 48 89 e5 48 89 45 28")
trampoline.append(0xe8)
trampoline.extend(struct.pack("<i",entry-(len(artifact)+len(trampoline)+4)))
trampoline.extend(bytes.fromhex("48 83 c4 40 5d c3"))
code_size=(len(artifact)+len(trampoline)+4095)&~4095
code=mmap.mmap(-1,code_size,flags=mmap.MAP_PRIVATE|mmap.MAP_ANONYMOUS,prot=mmap.PROT_READ|mmap.PROT_WRITE)
code[:len(artifact)]=artifact;code[len(artifact):len(artifact)+len(trampoline)]=trampoline
address=ctypes.addressof(ctypes.c_char.from_buffer(code))
libc=ctypes.CDLL(None);protect=libc.mprotect
protect.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int];protect.restype=ctypes.c_int
if protect(address,code_size,mmap.PROT_READ|mmap.PROT_EXEC)!=0:raise OSError("Native control mapping protection failed")
signature=ctypes.CFUNCTYPE(ctypes.c_uint32,ctypes.c_void_p,ctypes.c_uint64,
    ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p)
function=signature(address+len(artifact))
records=[]
for index,case in enumerate(request["cases"]):
    raw=bytes.fromhex(case["input_hex"]);capacity=case["output_bytes"];work_bytes=case["work_bytes"]
    input_at=64
    output_at=(input_at+len(raw)+127)&~63
    work_at=(output_at+max(capacity,32)+127)&~63
    heap_at=(work_at+max(work_bytes,1)+127)&~63
    total=heap_at+4096+64
    before=bytearray(b"\xa5"*total);before[input_at:input_at+len(raw)]=raw
    struct.pack_into("<Q",before,heap_at+112,1)
    struct.pack_into("<Q",before,heap_at+512,0)
    backing=mmap.mmap(-1,total,flags=mmap.MAP_SHARED|mmap.MAP_ANONYMOUS,prot=mmap.PROT_READ|mmap.PROT_WRITE)
    backing[:]=before
    base=ctypes.addressof(ctypes.c_char.from_buffer(backing))
    result=mmap.mmap(-1,8,flags=mmap.MAP_SHARED|mmap.MAP_ANONYMOUS,prot=mmap.PROT_READ|mmap.PROT_WRITE)
    result[:]=b"\xff"*8
    pid=os.fork()
    if pid==0:
        value=function(base+input_at,len(raw),base+output_at,capacity,base+work_at,work_bytes,base+heap_at)
        result[:]=struct.pack("<Q",value)
        os._exit(0)
    _,status=os.waitpid(pid,0)
    after=bytes(backing)
    Path("case-%03d.after.bin"%index).write_bytes(after)
    mutable=((output_at,output_at+capacity),(work_at,work_at+work_bytes))
    guards=all(x==y or any(a<=i<b for a,b in mutable) for i,(x,y) in enumerate(zip(before,after,strict=True)))
    tail=after[output_at+32:work_at]==before[output_at+32:work_at]
    row={"index":index,"name":case["name"],"output_bytes":capacity,"work_bytes":work_bytes,
        "signal":os.WTERMSIG(status) if os.WIFSIGNALED(status) else None,
        "exit_code":os.WEXITSTATUS(status) if os.WIFEXITED(status) else None,
        "status":struct.unpack("<Q",result[:])[0],
        "guards_unchanged":guards,"complete_output_tail_unchanged":tail,
        "whole_backing_unchanged":after==before,
        "before":{"bytes":len(before),"sha256":hashlib.sha256(before).hexdigest()},
        "after":{"bytes":len(after),"sha256":hashlib.sha256(after).hexdigest()},
        "input_unchanged":after[input_at:input_at+len(raw)]==raw,
        "owner_heap_unchanged":after[heap_at:heap_at+4096]==before[heap_at:heap_at+4096]}
    records.append(row);backing.close();result.close()
    print(json.dumps({"case":row},sort_keys=True),flush=True)
    if row["signal"] is not None or row["exit_code"]!=0:raise RuntimeError("Actual native adapter invocation failed")
print(json.dumps({"finished":len(records),"artifact_sha256":hashlib.sha256(artifact).hexdigest(),
    "host_compiler_modules_loaded":sorted(n for n in sys.modules if n=="hepta" or n.startswith("hepta."))},sort_keys=True),flush=True)
'''

def capture():
    return {**sha_capture(),**build.source_capture(),**build.extra_capture()}

def cases():
    def encode(rows):
        return b"SRV1"+struct.pack("<I",len(rows))+b"".join(
            struct.pack("<II",len(key),len(value))+key+value for key,value in rows)
    inputs=[
        ("empty",[],encode([])),
        ("one",[(b"account:a",b'{"balance":7,"nonce":1}')],
            encode([(b"account:a",b'{"balance":7,"nonce":1}')])),
    ]
    entries=[("linear-model-v3:fixture:%02d"%i).encode() for i in range(17)]
    rows=[(key,b'"'+bytes([97+i%20])*1952+b'"') for i,key in enumerate(entries)]
    inputs.append(("expanded-state",rows,encode(rows)))
    result=[]
    for name,rows,wire in inputs:
        needed=132288+len(rows)*64+len(wire)
        for size in range(32):
            result.append({"name":name+"-short-"+str(size),"input_hex":wire.hex(),
                "output_bytes":size,"work_bytes":needed,"kind":"short"})
        for size in (32,33,64,8128,65472,131072,196608):
            result.append({"name":name+"-output-"+str(size),"input_hex":wire.hex(),
                "output_bytes":size,"work_bytes":needed,"kind":"output"})
        for size in (0,needed-1,needed,needed+1):
            result.append({"name":name+"-work-"+str(size),"input_hex":wire.hex(),
                "output_bytes":65472,"work_bytes":size,"kind":"work"})
    if len(result)!=129:raise ValueError("Exact adapter span inventory differs")
    return result

def qualify_adapter(builder,output):
    from hia.platform.build import Build as PinnedBuild
    from hia.platform.execution_state.rust_oracle import need,write_json
    from hia.platform.pq_auth.qualification import supervision
    from hia.tools.toolchain import pinned_toolchain
    pinned_toolchain()
    output=Path(output).absolute();output.mkdir(mode=0o700)
    before=capture();write_json(output/"source-before.json",before)
    for name,row in before.items():
        raw=(build.REPOSITORY/name).read_bytes();need(build.identity(raw)==row,"Adapter source changed while retaining")
        path=output/"source-inputs"/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    started=time.monotonic_ns();compiler=None;observations={};records=[]
    try:
        root_source=(build.REPOSITORY/"hia/platform/model_evidence_admission_owner/root.hepta").read_bytes()
        (output/"original-root.hepta").write_bytes(root_source)
        compiler=PinnedBuild(output/"root-reference-build")
        reference=compiler.stage(compiler.compiler,root_source,"compile-original-root")
        (output/"original-root.flat").write_bytes(reference)
        complete=bytes(builder.executable)
        build.bind_executable(complete,builder.images,builder.tables,builder.literal)
        need(builder.adapter["root_output_span_bytes"]==32 and builder.adapter["root_minimum_output_bytes"]==32,
            "Root adapter span proof absent")
        (output/"complete-owner.elf").write_bytes(complete)
        rows=cases();write_json(output/"cases.json",rows)
        for variant,artifact,entry in (
            ("reference",output/"original-root.flat",0),
            ("adapter",output/"complete-owner.elf",2000)):
            directory=output/variant;directory.mkdir()
            request={"artifact":str(artifact),"sha256":build.identity(artifact.read_bytes())["sha256"],
                     "entry":entry,"cases":rows}
            write_json(directory/"request.json",request);(directory/"worker.py").write_text(WORKER)
            result=supervision.run([sys.executable,"-I","-S","-B","-c",WORKER],
                cwd=directory,data=json.dumps(request).encode(),execution_seconds=60)
            for stream in ("stdout","stderr"):(directory/(stream+".raw")).write_bytes(result[stream])
            write_json(directory/"supervision.json",result["receipt"])
            receipt=result["receipt"]
            need(receipt["outcome"]=="success" and receipt["exit_code"]==0 and result["stderr"]==b"",
                 "Actual adapter native worker failed: "+variant)
            need(receipt["cleanup_complete"] and not receipt["killpg_attempts"],"Adapter native worker cleanup incomplete")
            lines=[json.loads(line) for line in result["stdout"].splitlines()]
            answers=[line["case"] for line in lines if "case" in line]
            need(len(answers)==len(rows) and lines[-1]["finished"]==len(rows),"Native adapter observations incomplete")
            need(lines[-1]["artifact_sha256"]==request["sha256"] and lines[-1]["host_compiler_modules_loaded"]==[],
                 "Actual adapter artifact or runtime purity differs")
            observations[variant]=answers
        for index,(case,reference,actual) in enumerate(zip(rows,observations["reference"],observations["adapter"],strict=True)):
            for answer in (reference,actual):
                need(answer["index"]==index and answer["name"]==case["name"],"Native adapter case order differs")
                need(answer["signal"] is None and answer["exit_code"]==0,"Actual adapter trapped")
                need(answer["guards_unchanged"] and answer["complete_output_tail_unchanged"]
                     and answer["input_unchanged"] and answer["owner_heap_unchanged"],
                     "Root adapter changed input, heap, guard or complete output tail")
            left=(output/"reference"/("case-%03d.after.bin"%index)).read_bytes()
            right=(output/"adapter"/("case-%03d.after.bin"%index)).read_bytes()
            need(left==right,"Complete original/adapter backing differs: "+case["name"])
            if case["kind"]=="short":
                need(reference["status"]==100 and actual["status"]==6
                     and reference["whole_backing_unchanged"] and actual["whole_backing_unchanged"],
                     "Short root span was promoted or altered")
            else:need(reference["status"]==actual["status"],"Original root status differs")
            if case["kind"]=="output":need(actual["status"]==0,"Valid root with adequate backing refused")
            records.append({"name":case["name"],"kind":case["kind"],"status":"PASS",
                            "original_status":reference["status"],"adapter_status":actual["status"],
                            "complete_backing":actual["after"]})
        compiler.check_pin();need(capture()==before,"Adapter source fence changed");pinned_toolchain()
        report={"schema":"trnm.model-contribution-root-adapter-controls.v1","status":"PASS",
            "source_before":before,"source_after":"PASS","native_calls":len(rows)*2,
            "cases_per_variant":len(rows),"short_span_cases":sum(row["kind"]=="short" for row in rows),
            "expanded_output_cases":sum(row["kind"]=="output" for row in rows),
            "workspace_boundary_cases":sum(row["kind"]=="work" for row in rows),
            "complete_backing_bytes_compared":True,"complete_output_tail_unchanged":True,
            "short_spans_refused_without_memory_changes":True,"original_root_source_unchanged":True,
            "standalone_kernel_acceptance_changed":False,"actual_adapter_bytes_executed":True,
            "native_reference_source":build.identity(root_source),"native_reference":build.identity((output/"original-root.flat").read_bytes()),
            "complete_owner":build.identity(complete),"compiler_stages":compiler.stages,
            "records":records,"elapsed_ns":time.monotonic_ns()-started}
        write_json(output/"report.json",report);return report
    except BaseException as error:
        after=None;fence=None
        try:
            after=capture();pinned_toolchain()
            if compiler is not None:compiler.check_pin()
        except BaseException as failure:fence=repr(failure)
        report={"schema":"trnm.model-contribution-root-adapter-controls.v1","status":"FAIL",
            "failure":repr(error),"traceback":traceback.format_exc(),"source_before":before,
            "source_after":{"status":"PASS" if after==before and fence is None else "FAIL","error":fence},
            "partial_records":records,"elapsed_ns":time.monotonic_ns()-started}
        write_json(output/"report.json",report);raise
