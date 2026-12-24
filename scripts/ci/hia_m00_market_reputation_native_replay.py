#!/usr/bin/env python3
"""Finite native replay of exact M00 reputation values; no production claim."""
from __future__ import annotations
import argparse,hashlib,io,itertools,json,random,re,shutil,struct,tarfile
from pathlib import Path,PurePosixPath
HELPER="hia_nds1_m04_native_replay.py"
HELPER_SHA="3ac7a47c43d3206e759f3dc4810b4280f61961b6f49b52ce9bfb88e96992803a"
_helper=Path(__file__).absolute().with_name(HELPER)
if _helper.is_symlink() or hashlib.sha256(_helper.read_bytes()).hexdigest()!=HELPER_SHA:
    raise ValueError("reviewed native replay helper identity differs")
import hia_nds1_m04_native_replay as native
need,digest,ident,ordinary,decode,git,bind_at=native.need,native.digest,native.ident,native.ordinary,native.decode,native.git,native.bind_at
EVIDENCE="hia/qualification/chain-m00-market-reputation-cross-target-20261224/"
OBS_SHA="9a132d4bd5151fe641617db16e0beea55b8f2c8a8eaf60d4878dfde2f765f46a"
ARCHIVE={"bytes":3309980,"sha256":"4453415edea4fac8a72d5207625126bf28d38d0a6df61a73fe79b73ce9d8248a"}
INPUT={"bytes":484483,"sha256":"46a348a8fe7edeb28d1155c71264f7aa3453c95c978680b62d78dc748d027fcc"}
OUTPUT={"bytes":142643,"sha256":"80f40ec3cf7263ffe5d17c614f3aab4b4d55b33308489a2dad7891026084bf9a"}
OLD="3c6d6da586a1bad0d72612fc9495b2b8ea934548"
OLD_TREE="9aa96d5d7575ac029ba9f8744b9bf9090a01b99c"
ORIGINAL="trillionnium/crates/trnm-types/src/market_reputation.rs"
LIVE={"hia/src/types/market_reputation.hepta":"source.hepta","hia/tests/test_market_reputation.py":"original-test.py"}
LOCKS={"hia/toolchain.lock.json","hia/tools/toolchain.py","hia/components.json","rust-toolchain.toml"}
RUNNERS=("scripts/ci/"+HELPER,"scripts/ci/hia_m00_market_reputation_native_replay.py",
         "scripts/ci/test_hia_m00_market_reputation_native_replay.py",".github/workflows/hia-m00-market-reputation-native-replay.yml")
PRIVATE=(b"/home/qian-qi",b"/data/",b"/tmp/dot-",b"desktop-ts",b"rog-ts")
EXPORTS=("reputation_score_bps","reputation_tier")
TESTS={"tests::reputation_score_clamps_input_rates_above_bps_ceiling","tests::reputation_score_is_clamped_to_zero",
       "tests::reputation_score_never_exceeds_bps_ceiling","tests::reputation_score_penalty_events_reduce_score_monotonically",
       "tests::reputation_tier_thresholds_are_stable"}

def exact_corpus(inputs,outputs):
    need(ident(inputs)==INPUT and ident(outputs)==OUTPUT,"original M00 input/output identity differs")
    rows=[tuple(map(int,line.split())) for line in inputs.splitlines()]
    values=[int(line) for line in outputs.splitlines()]
    need(len(rows)==len(values)==71178 and rows[:65536]==[(n,) for n in range(65536)],
         "full u16 tier input denominator differs")
    explicit=[(65535,0,0,0),(9500,200,100,0),(9500,200,100,3),(10000,0,0,49),
              (10000,0,0,50),(10000,0,0,65535),(65535,65535,65535,65535),
              (10000,799,100,45),(10000,800,100,45),(10000,801,100,45)]
    rates=(0,1,4999,5000,9999,10000,10001,65535);penalties=(0,1,49,50,51,32768,65535)
    rng=random.Random(0x4D325250)
    seeded=[tuple(rng.randrange(65536) for _ in range(4)) for _ in range(1024)]
    for _ in range(1024):
        t,d,e=rng.randrange(1000),rng.randrange(1000),rng.randrange(35)
        cost=t+2*d+200*e;seeded.append((max(0,cost+rng.choice((-2,-1,0,1,2))),t,d,e))
    need(rows[65536:]==explicit+list(itertools.product(rates,rates,rates,penalties))+seeded,
         "exact original test score scenario roster differs")
    tiers=[values[:65536].count(k) for k in range(3)]
    need(tiers==[2001,3000,60535] and [values[i] for i in (4999,5000,7999,8000,10000,10001,65535)]==[2,1,1,0,0,2,2] and
         values[65536:65546]==[10000,9100,8500,200,0,0,0,1,0,0] and all(0<=x<=10000 for x in values[65536:]),
         "original test boundary/value contract differs")
    return {"rows":71178,"tier_rows":65536,"score_rows":5642,"explicit_score_rows":10,
            "cartesian_score_rows":3584,"seeded_score_rows":2048,"tier_counts":tiers}

def parse_original_tests(stdout,stderr):
    need(not stderr,"unexpected original inline Rust stderr")
    names=re.findall(rb"(?m)^test ([A-Za-z0-9_:]+) \.\.\. ok$",stdout)
    need(len(names)==5 and {x.decode() for x in names}==TESTS and
         re.search(rb"(?m)^test result: ok\. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;",stdout),
         "original inline Rust test roster differs")
    return sorted(x.decode() for x in names)

def scalar_elf(raw,host,names):
    machine,_,interp=native.ARCH[host]
    need(64<=len(raw)<=12<<20 and raw[:7]==b"\x7fELF\x02\x01\x01","invalid scalar ELF64")
    typ,m,ver,entry,phoff,shoff,_,eh,phs,phn,shs,shn,shstr=struct.unpack_from("<HHIQQQIHHHHHH",raw,16)
    need(typ==3 and m==machine and ver==1 and eh==64 and phs==56 and shs==64
         and 0<phn<=32 and 0<shn<=1024 and phoff+phs*phn<=len(raw) and shoff+shs*shn<=len(raw),"scalar ELF target/geometry differs")
    loads=[];interpreters=[];stacks=[]
    for i in range(phn):
        t,flags,off,v,_,fs,ms,align=struct.unpack_from("<IIQQQQQQ",raw,phoff+i*phs)
        if t==1:
            need(fs<=ms and off+fs<=len(raw) and not(flags&2 and flags&1),"unsafe scalar ELF load")
            loads.append((v,v+ms,flags))
        elif t==3:
            need(off+fs<=len(raw),"invalid scalar interpreter");interpreters.append(raw[off:off+fs])
        elif t==0x6474e551:stacks.append(flags)
    need(interpreters==[interp] and len(stacks)==1 and not stacks[0]&1 and
         any(lo<=entry<hi and flags&1 for lo,hi,flags in loads),"scalar ELF interpreter/entry/stack differs")
    sections=[struct.unpack_from("<IIQQQQIIQQ",raw,shoff+i*shs) for i in range(shn)]
    def section(i):
        need(0<=i<len(sections),"invalid section link");off,size=sections[i][4:6]
        need(off+size<=len(raw),"invalid section extent");return raw[off:off+size]
    symbols={}
    for j,s in enumerate(sections):
        if s[1]!=2:continue
        data=section(j);strings=section(s[6])
        need(s[9]==24 and len(data)%24==0,"invalid scalar symbol table")
        for n,info,other,idx,value,size in struct.iter_unpack("<IBBHQQ",data):
            if n>=len(strings) or idx==0:continue
            end=strings.find(b"\0",n);need(end>=0,"unterminated scalar symbol")
            name=strings[n:end].decode("ascii",errors="replace");symbols.setdefault(name,[]).append((value,size))
    for name in names:
        rows=symbols.get(name,[]);need(len(rows)==1,"missing/ambiguous scalar symbol "+name)
        value,size=rows[0];need(size>0 and any(lo<=value and value+size<=hi and flags&5==5 and not flags&2 for lo,hi,flags in loads),
                                "scalar symbol mapping invalid")
    return ident(raw)|{"machine":machine,"elf_type":typ,"executable_symbols":list(names)}

def admit(obs,archive):
    need(digest(obs)==OBS_SHA and ident(archive)==ARCHIVE,"frozen M00 archive/observation differs")
    doc=decode(obs);artifact=doc["archive"]
    need(artifact["identity"]==ARCHIVE and len(artifact["members"])==57 and
         doc["schema"]=="trnm-hia-m00-market-reputation-cross-target-observation-v1" and
         doc["status"]=="PASS_FINITE_M00_SCALAR_PUBLIC_VALUE_REPLAY_HOLD_PRODUCTION","M00 inventory/status differs")
    authority=doc["authority"]
    need(authority["production"] is None and authority["decision"]=="HOLD" and
         all(v is False for k,v in authority.items() if k not in ("production","decision")),"M00 authority differs")
    need(doc["source"]["chain_commit"]==OLD and doc["source"]["chain_tree"]==OLD_TREE and
         doc["source"]["exact_chain_git_blobs"]==7 and
         doc["compiler"]["revision"]=="f33d8da316de8fdf27b504371f1a5310997ff548" and
         doc["compiler"]["tree"]=="378bc0dc613befc7006f1514bd2229357ae0d07c" and
         doc["compiler"]["llvm_implementation_sha256"]=="8208c16a0edf5521d1eac0e3cbc39adec8ad1c2c9f20f64e7bb80984e97d3655",
         "M00 original/compiler identity differs")
    files={};total=0
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:xz") as tar:
        for m in tar:
            name=m.name
            need(PurePosixPath(name).name==name and name in artifact["members"] and name not in files and
                 m.isfile() and m.type in (tarfile.REGTYPE,tarfile.AREGTYPE),"unexpected M00 archive member")
            row=artifact["members"][name]
            need(m.size==row["bytes"] and 0<=m.size<=12<<20,"M00 member extent differs")
            total+=m.size;need(total<=64<<20,"M00 archive expanded extent differs")
            f=tar.extractfile(m);need(f is not None,"M00 member missing");raw=f.read(m.size+1)
            # The frozen standard-library test binaries contain this public
            # system terminfo default, not any private /data directory.
            checked=raw.replace(b"/boot/system/data/terminfo",b"") if name in ("x86_64-original-tests","aarch64-original-tests") else raw
            need(ident(raw)==row and not any(x in checked for x in PRIVATE),"M00 archive member identity/private marker differs")
            files[name]=raw
    need(set(files)==set(artifact["members"]),"M00 member roster differs")
    need(ident(files["chain-source-identities.json"])==doc["source"]["source_identities"] and
         ident(files["adapted-reference.rs"])==doc["source"]["original_test_exact_serde_only_adapter"],"M00 original source map differs")
    rust=files["original-rust.rs"]
    imp=b"use serde::{Deserialize, Serialize};\n";der=b", Serialize, Deserialize"
    need(rust.count(imp)==1 and rust.count(der)==2 and
         files["adapted-reference.rs"].startswith(rust.replace(imp,b"",1).replace(der,b"",2)),
         "M00 original Rust serde-only adapter differs")
    controls=decode(files["compiler-controls.json"])
    need(controls==doc["compiler"]["actual_compiler_refusals"] and
         controls=={"unsupported_target":"E_HIA_PROGRAM_LLVM: unsupported 64-bit native target",
                    "x86_64-tampered_ir":"E_HIA_PROGRAM_ORIGIN: LLVM differs from independently reverified standalone program",
                    "aarch64-tampered_ir":"E_HIA_PROGRAM_ORIGIN: LLVM differs from independently reverified standalone program"},
         "M00 compiler refusal evidence differs")
    for arch in ("x86_64","aarch64"):
        obj=decode(files[arch+"-compile-public.json"])
        need(obj["exports"]==list(EXPORTS) and obj["binary_inventory"]=={"defined":list(EXPORTS),"undefined":[]} and
             obj["core_sha256"]==doc["source"]["verified_core_sha256"] and
             obj["implementation_sha256"]==doc["compiler"]["llvm_implementation_sha256"] and
             obj["artifact_sha256"]==digest(files[arch+".o"]) and obj["llvm_ir_sha256"]==digest(files[arch+".ll"]),
             "M00 reviewed LLVM object/source identity differs")
        need(ident(files[arch+"-original.stdout"])==OUTPUT and not files[arch+"-original.stderr"],"M00 original output differs")
        parse_original_tests(files[arch+"-original-tests.stdout"],files[arch+"-original-tests.stderr"])
    direct=decode(files["stock-direct-receipt.json"])
    need(direct["chain_migration"]["backend"]=="direct" and direct["binary_inventory"]=={"defined":list(EXPORTS),"undefined":["abort"]} and
         direct["core_sha256"]==doc["source"]["verified_core_sha256"] and direct["artifact_sha256"]==digest(files["stock-direct.o"]),
         "M00 stock Direct source/object identity differs")
    for lane in ("x86_64","aarch64","stock-direct"):
        need(ident(files[lane+"-replay.stdout"])==OUTPUT,"M00 archived native stream differs")
    exact_corpus(files["reference-input.txt"],files["reference-output.txt"])
    return doc,files

def load(root,head):
    obs=ordinary(root/(EVIDENCE+"observation.json"),1<<20);arc=ordinary(root/(EVIDENCE+"artifacts.tar.xz"),8<<20)
    bind_at(root,head,EVIDENCE+"observation.json",obs);bind_at(root,head,EVIDENCE+"artifacts.tar.xz",arc)
    return admit(obs,arc)

def binding(root,head,hosted,doc,files):
    need(re.fullmatch("[0-9a-f]{40}",head) and git(root,"rev-parse","HEAD")==head,"wrong Chain head")
    if hosted:need(not git(root,"status","--porcelain=v1","--untracked-files=no"),"tracked source drift")
    need(git(root,"rev-parse",OLD+"^{tree}")==OLD_TREE,"historical M00 tree differs")
    rows=decode(files["chain-source-identities.json"])
    need(set(rows)==set(LIVE)|LOCKS|{ORIGINAL},"historical M00 source roster differs")
    historical={};current={}
    for rel,row in sorted(rows.items()):
        old=git(root,"show",OLD+":"+rel,raw=True)
        need(ident(old)=={"bytes":row["bytes"],"sha256":row["sha256"]} and native.blob_id(old)==row["git_blob"],"historical M00 source differs")
        bind_at(root,OLD,rel,old);historical[rel]=row
        if rel==ORIGINAL:need(old==files["original-rust.rs"],"frozen original Rust value source differs");continue
        here=ordinary(root/rel,2<<20);need(here==old,"current M00 source/toolchain pin differs")
        if rel in LIVE:need(here==files[LIVE[rel]],"current HIA/original test bytes differ")
        bind_at(root,head,rel,here);current[rel]=ident(here)|{"blob":native.blob_id(here)}
    gate=ordinary(root/"config/hia-migration-v1.json",2<<20);bind_at(root,head,"config/hia-migration-v1.json",gate)
    need(next(x for x in decode(gate)["blocking_gates"] if x["id"]=="cross-target")["state"]=="OPEN","stock gate must remain open")
    runners={}
    for rel in RUNNERS:
        b=ordinary(root/rel,1<<20);bind_at(root,head,rel,b);runners[rel]=ident(b)|{"blob":native.blob_id(b)}
    return {"head":head,"tree":git(root,"rev-parse","HEAD^{tree}"),"historical":historical,"current":current,
            "original_commit":OLD,"original_tree":OLD_TREE,"runner":runners,"migration_gate":ident(gate)}

def replay(root,head,mode,out):
    arch=native.native_host(mode,head);doc,files=load(root,head)
    before=binding(root,head,mode=="hosted",doc,files)
    need(out.is_absolute() and out==out.resolve(strict=False) and out!=root and root not in out.parents and not out.exists()
         and not out.is_symlink() and not any(x.is_symlink() for x in out.parents),"fresh external output required")
    out.mkdir(mode=0o700);work=out/"work";work.mkdir(mode=0o700)
    runtime=None;inputs=files["reference-input.txt"];original=None;originals={};runs={}
    expected_runtime=decode(files["runtime-identities.json"])[arch]
    for role in ("original","original-tests"):
        key=arch+"-"+role;raw=files[key];exe=work/key
        info=scalar_elf(raw,arch,("main",));native.write_exe(exe,raw)
        rt=native.native_runtime(exe,expected_runtime);need(runtime is None or rt==runtime,"M00 original runtime identity differs");runtime=rt
        stdout,stderr=native.run([exe] if role=="original" else [exe,"--test-threads=1"],work,out,key,
                                 stdin=inputs if role=="original" else None)
        if role=="original":
            need(stdout==files[key+".stdout"] and stderr==files[key+".stderr"],"native M00 original Rust output differs")
            original=stdout;info["corpus"]=exact_corpus(inputs,original)
        else:info["test_names"]=parse_original_tests(stdout,stderr)
        need(ordinary(exe,12<<20)==raw,"executed original M00 binary changed");originals[role]=info
    for lane in ([arch,"stock-direct"] if arch=="x86_64" else [arch]):
        key=lane+"-replay";raw=files[key];exe=work/key
        info=scalar_elf(raw,arch,EXPORTS);native.write_exe(exe,raw)
        need(native.native_runtime(exe,expected_runtime)==runtime,"M00 HIA native runtime identity differs")
        stdout,stderr=native.run([exe],work,out,key,stdin=inputs)
        need(stdout==original==files[key+".stdout"] and stderr==files[key+".stderr"],"native scalar HIA/original output differs")
        info["corpus"]=exact_corpus(inputs,stdout)
        need(ordinary(exe,12<<20)==raw,"executed M00 HIA artifact changed");runs[lane]=info
    need(binding(root,head,mode=="hosted",doc,files)==before,"M00 source interval changed")
    need(digest(ordinary(root/(EVIDENCE+"observation.json"),1<<20))==OBS_SHA and
         ident(ordinary(root/(EVIDENCE+"artifacts.tar.xz"),8<<20))==ARCHIVE,"M00 archive interval changed")
    shutil.rmtree(work)
    report={"schema":"trnm.hia.experimental.m00-market-reputation-native-replay.v1","status":"finite_m00_scalar_native_replay_pass",
            "architecture":arch,"mode":mode,"native_direct_execution":True,"github_hosted_native":mode=="hosted",
            "physical_bare_metal_asserted":False,"qemu_used":False,"fresh_hia_recompile":False,"original_rust_oracle_reexecuted":True,
            "fresh_original_rust_recompile":False,"original_inline_rust_tests_reexecuted":True,"original_output":OUTPUT,
            "original":originals,"observed_native_runtime":runtime,"selected_ordinary_consumer_qualified":False,
            "whole_m00_qualified":False,"whole_chain_qualified":False,"stock_cross_target_gate_qualified":False,
            "source_binding":before,"archive":ARCHIVE,"observation_sha256":OBS_SHA,"runs":runs}
    (out/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n");return report

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument("--head",required=True);p.add_argument("--mode",required=True,choices=("local","hosted"));p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();r=replay(a.root.resolve(strict=True),a.head,a.mode,a.output)
    print("PASS",r["architecture"],"M00 71178 scalar rows and five original Rust inline tests")
if __name__=="__main__":main()
