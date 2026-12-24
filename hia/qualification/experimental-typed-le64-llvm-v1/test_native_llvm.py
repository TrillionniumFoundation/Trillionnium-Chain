"""Actual isolated experimental LLVM vs retained v1 reference on x64 and ARM/QEMU."""
from collections import Counter
from pathlib import Path
import copy,hashlib,json,os,subprocess,sys

ROOT=Path(__file__).resolve().parent
V1=ROOT/"v1" if (ROOT/"v1").is_dir() else ROOT.parent/"experimental-typed-le64-reference-v1"
OUT=Path(os.environ["TRNM_EXPERIMENTAL_LE64_LLVM_EVIDENCE"])
EXPECTED_SOURCES={"reference.py":"f2bf919666d680118db84c46c2e7db41c034f8f9915333f5e1f2248f34ad67f2","schema.json":"99cbe799d837d161141a7e1295823026c75a642bf98b6a6223445d8a57d34cc4","rust_reference.rs":"05359c407bb22ef6b366a99a616f16a1b9b916980f1d21317496df86fb506a68","test_reference.py":"c160504b11e2f87a055d4eab6a989a58fc44ab02fcd19f53215642090791017e"}
def ident(path):
    raw=path.read_bytes()
    return identity(raw)
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
for p,sha in EXPECTED_SOURCES.items():assert ident(V1/p)["sha256"]==sha
sys.path.insert(0,str(V1))
import test_reference as old
from reference import MAX_U64,ProgramRejected
from native_llvm import emit_function,emit_module
p=old.program;ld=old.load;st=old.store;add=old.add
programs={"load_value":old.PROGS["load"],"store_value":old.PROGS["store"],"transform":old.PROGS["transform"],
          "late_write":p([st(0),st(9)],["write"],"scalar"),
          "late_read":p([st(0),ld(1)],["read","write"],"v"),
          "overlap_store":p([st(0),st(2,"delta")],["write"],"delta"),
          "literal_transform":p([ld(1),add(),st(3,"sum")],["read","write"],"sum"),
          "add_only":p([add("scalar","delta","sum")],[],"sum")}
def extra_rows():
    s=b"12345678";d=b"z"*16
    return [
      ("alias",s,d,0,0,1,2),("alias",b"",b"",MAX_U64,MAX_U64,0,0),
      ("late_write",s,d,0,0,1,2),("late_write",s,d+b"q",0,0,1,2),
      ("late_read",s,d,0,0,1,2),("late_read",s+b"x",d,0,0,1,2),
      ("overlap_store",s,d,0,0,0x0102030405060708,0x1122334455667788),
      ("literal_transform",b"X"+MAX_U64.to_bytes(8,"little"),d,MAX_U64,MAX_U64,1,1),
      ("literal_transform",b"X"+MAX_U64.to_bytes(8,"little"),b"short",0,0,0,1),
      ("literal_transform",b"",d,0,0,0,1),
      ("transform",s,s,0,0,0,0),("add_only",b"",b"",MAX_U64,MAX_U64,MAX_U64,1)]
def malformed_lowering():
    source=old.PROGS["transform"]
    rows=[]
    def change(k,value):
        d=copy.deepcopy(source);d[k]=value;rows.append(d)
    change("schema","hepta.hia.program.v8");change("schema","trnm.experimental.numeric-le64.program.v2")
    change("effects",["read"]);change("effects",["write","read"]);change("effects",["read","write","write"])
    change("views",{"source":"write","destination":"write"});change("parameters",["scalar"])
    change("operations",[]);change("operations",[{}]*33);change("operations",[{"op":"unknown"}])
    change("return","not_defined")
    for key,value in (("offset",-1),("offset",MAX_U64+1),("offset",True),("offset","scalar"),("view","destination"),("out","scalar")):
        d=copy.deepcopy(source);d["operations"][0][key]=value;rows.append(d)
    for d in rows:
        try:emit_function("experiment",d)
        except ProgramRejected:pass
        else:raise AssertionError("malformed program lowered")
    for name in ("", "not a symbol"):
        try:emit_function(name,source)
        except ValueError:pass
        else:raise AssertionError("invalid experimental symbol")
    try:emit_module("unknown",programs)
    except ValueError:pass
    else:raise AssertionError("unknown target")
    return len(rows)+3
def fixture_line(row):
    k,s,d,r,w,v,a=row
    return "|".join((k,s.hex(),d.hex(),str(r),str(w),str(v),str(a)))
def answer(row):
    k,s,d,r,w,v,a=row
    entry={"load":"load_value","store":"store_value","alias":"transform"}.get(k,k)
    got=old.call(programs[entry],s,d,r,w,v,a,alias=k=="alias")
    return "|".join((got.status,str(got.value) if got.value is not None else "-",got.destination.hex()))
def run():
    malformed=old.malformed(); extra=old.extra();lowering_controls=malformed_lowering()
    rows=[(k,s,d,r,w,v,a) for k,s,d,r,w,v,a,_ in old.cases()]
    original_fixture=("\n".join(map(fixture_line,rows))+"\n").encode()
    original_result=("\n".join(map(answer,rows))+"\n").encode()
    assert identity(original_fixture)=={"bytes":745104,"sha256":"8ae0bd2672633cbf5dbe287c6b144ee470119da96e3e4857d7610cd6489a4a4d"}
    assert identity(original_result)=={"bytes":398035,"sha256":"0685e0384aa7f966d1a98b054e97c2ff7c55a037a8520e71f5f558f3771c2ed2"}
    extended=extra_rows()
    fixture=original_fixture+("\n".join(map(fixture_line,extended))+"\n").encode()
    expected=original_result+("\n".join(map(answer,extended))+"\n").encode()
    (OUT/"same-public-fixture-extended.txt").write_bytes(fixture)
    (OUT/"reference-results-extended.txt").write_bytes(expected)
    compiler="/usr/bin/clang-18";gcc="/usr/bin/aarch64-linux-gnu-gcc";qemu="/usr/bin/qemu-aarch64-static"
    tools={}
    for name,path in (("clang",compiler),("aarch64_gcc",gcc),("qemu_aarch64",qemu)):
        tools[name]={"version":subprocess.check_output([path,"--version"],text=True).splitlines()[0],"binary":ident(Path(path).resolve())}
    outputs={}
    for target in ("x64","aarch64"):
        ir=OUT/(target+".ll");ir.write_text(emit_module(target,programs))
        # Actual source IR admission: no pointer formation or load/store before evaluate.
        for fn in ir.read_text().split("define i32 @")[1:]:
            pre=fn.split("evaluate:")[0]
            assert "getelementptr" not in pre and "load i64" not in pre and "store i64" not in pre
        obj=OUT/(target+".o");exe=OUT/(target+"-fixture")
        triple="x86_64-unknown-linux-gnu" if target=="x64" else "aarch64-unknown-linux-gnu"
        subprocess.run([compiler,"--target="+triple,"-O2","-c",str(ir),"-o",str(obj)],check=True)
        if target=="x64":
            subprocess.run([compiler,"-O2","-Wall","-Wextra","-Werror",str(ROOT/"native_fixture.c"),str(obj),"-o",str(exe)],check=True)
            cmd=[str(exe)];disasm="/usr/bin/objdump"
        else:
            subprocess.run([gcc,"-O2","-static","-Wall","-Wextra","-Werror",str(ROOT/"native_fixture.c"),str(obj),"-o",str(exe)],check=True)
            cmd=[qemu,str(exe)];disasm="/usr/bin/aarch64-linux-gnu-objdump"
        result=subprocess.run(cmd,input=fixture,capture_output=True,check=True,timeout=30)
        assert not result.stderr and result.stdout==expected
        raw=OUT/(target+"-result.txt");raw.write_bytes(result.stdout)
        dis=OUT/(target+"-object.disassembly");dis.write_bytes(subprocess.check_output([disasm,"-dr",str(obj)]))
        elf=subprocess.check_output(["/usr/bin/readelf","-h",str(exe)],text=True)
        machine=next(l.split(":",1)[1].strip() for l in elf.splitlines() if "Machine:" in l)
        assert ("X86-64" in machine or "X86-64" in machine.upper()) if target=="x64" else machine=="AArch64"
        outputs[target]={"ir":ident(ir),"object":ident(obj),"executable":ident(exe),"object_disassembly":ident(dis),"actual_result":ident(raw),"actual_cases":len(rows)+len(extended),"machine":machine,"physical_execution":target=="x64","qemu_execution":target=="aarch64","all_complete_source_and_destination_sentinels_checked":True,"empty_result_on_refusal":True}
    assert outputs["x64"]["actual_result"]==outputs["aarch64"]["actual_result"]
    source_ids={p:ident(ROOT/p) for p in ("native_llvm.py","native_fixture.c","test_native_llvm.py")}
    report={"schema":"trnm.experimental.numeric-le64.llvm-observation.v1","status":"PASS_EXPERIMENTAL_X64_AND_AARCH64_QEMU_ONLY","authority":"HOLD_EXPERIMENTAL_LANGUAGE_CAPABILITY","retained_v1_sources":{p:ident(V1/p) for p in EXPECTED_SOURCES},"new_source_identities":source_ids,"actual_original_8649_fixture":identity(original_fixture),"actual_original_rust_reference_result":identity(original_result),"new_backend_extra_controls":len(extended),"actual_status_counts":dict(Counter(line.split("|",1)[0] for line in expected.decode().splitlines())),"actual_extended_fixture":identity(fixture),"actual_expected_result_extended":identity(expected),"retained_interpreter_malformed_controls":malformed,"retained_interpreter_additional_controls":extra,"lowering_malformed_and_target_controls":lowering_controls,"actual_targets":outputs,"toolchain":tools,"scope":"separate experimental closed numeric schema and verifier; LLVM lowering for explicit little-endian x64 and AArch64 targets; raw native private fixture with distinct live spans and logical identity tokens, not a public ABI, no physical alias proof or general borrow graph","stock_hia_core_changed":False,"stock_hia_direct_qualified":False,"stock_hia_selfhost_qualified":False,"physical_arm64_qualified":False,"production_activation":False,"whole_chain_native":False}
    output=OUT/"public-observation.json";output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"identity":ident(output),"result":report},sort_keys=True))
if __name__=="__main__":run()
