#!/usr/bin/env python3
"""Finite source-bound M05 native replay; no complete mempool/production claim."""
from __future__ import annotations
import argparse,hashlib,io,json,re,shutil,struct,tarfile
from pathlib import Path,PurePosixPath
HELPER="hia_nds1_m04_native_replay.py"
HELPER_SHA="3ac7a47c43d3206e759f3dc4810b4280f61961b6f49b52ce9bfb88e96992803a"
_helper=Path(__file__).absolute().with_name(HELPER)
if _helper.is_symlink() or hashlib.sha256(_helper.read_bytes()).hexdigest()!=HELPER_SHA:
    raise ValueError("reviewed native replay helper identity differs")
import hia_nds1_m04_native_replay as native
need,digest,ident,ordinary,decode,git,bind_at=native.need,native.digest,native.ident,native.ordinary,native.decode,native.git,native.bind_at
EVIDENCE="hia/qualification/chain-m05-qos-cross-target-20261224/"
OBS_SHA="4e4c81f7439a53a7a9464fed2e18cc3aa172b583dc6319030f2363691e9168a0"
ARCHIVE={"bytes":2220660,"sha256":"f959a742d5c7a080463a02f14c6d2a03cf5b49adc06af9104568154bd9707c0e"}
COMMON={"bytes":1661480,"sha256":"94fe79c7babaa6b898ac8d5e28c66c89c1b9b0e3ea1408c54e8dfdd561972907"}
REFERENCE_INPUT={"bytes":109928,"sha256":"75cd7d4aff5ba1cccd9e2713e473c24c1af998e5e3a9d5dd9f41c1d6a1529e18"}
REFERENCE_OUTPUT={"bytes":12672,"sha256":"d24c77ccfb946922bfded784b5eb8320b07a78d9854ce9f1735a4e1574599e20"}
OLD="37a69c71be77a5c253ab2247f7b4fa1f84b97aab"
OLD_TREE="0e3e58b771fbbe1d1f6df3d93277f738403b104e"
RUST_PREFIX="trillionnium/crates/trnm-mempool/src/"
LIVE={"hia/src/mempool/lane_quota.hepta":"lane_quota.hepta",
      "hia/tests/rust_mempool_snapshot_reference.rs":"original_reference.rs",
      "hia/tests/test_mempool_quota.py":"original-test.py"}
LOCKS={"hia/toolchain.lock.json":"8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
       "hia/tools/toolchain.py":"c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
       "rust-toolchain.toml":"24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a",
       "hia/components.json":"94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b"}
RUNNERS=("scripts/ci/"+HELPER,"scripts/ci/hia_m05_qos_native_replay.py",
         "scripts/ci/test_hia_m05_qos_native_replay.py",".github/workflows/hia-m05-qos-native-replay.yml")
READONLY=(r"_ZN8external2RO17h[0-9a-f]+E",)
PRIVATE=(b"/home/qian-qi",b"/data/",b"/tmp/dot-",b"desktop-ts",b"rog-ts")
EXTERNAL={"bytes":58,"sha256":"8f4906e69bb30daf46ec4d9627b4f9bedc8995670bebe6e3b133ca59e5726a3a"}

def reference_rows(inputs,outputs):
    need(ident(inputs)==REFERENCE_INPUT and ident(outputs)==REFERENCE_OUTPUT,"original public oracle identity differs")
    source=[list(map(int,l.split())) for l in inputs.splitlines()]
    rows=[list(map(int,l.split())) for l in outputs.splitlines()]
    need(len(source)==len(rows)==792 and all(len(a)>=2 and len(a)%2==0 for a in source)
         and all(len(b)==8 and b[6] in (0,1) and b[7] in (0,1) for b in rows),
         "original public oracle row shape differs")
    return source,rows

def guard_records(raw,cases,inputs,outputs,case_identity):
    source,rows=reference_rows(inputs,outputs)
    need(ident(raw)==COMMON and ident(cases)==case_identity and len(raw)==5690*292 and len(cases)==5690*153,
         "M05 guarded record identity/denominator differs")
    mark=b"\xa7"; malformed=0
    for index in range(5690):
        rec=cases[index*153:(index+1)*153]; observed=raw[index*292:(index+1)*292]
        n,m,rc,used=struct.unpack_from("<4Q",rec)
        need(n<=57 and m<=72 and used<=64 and used<=m and observed[:32]==rec[:32],"guard geometry differs")
        i,o,s=observed[32:132],observed[132:244],observed[244:]
        need(i==mark*17+rec[32:32+n]+mark*(83-n) and
             o==mark*17+rec[89:89+used]+mark*(95-used) and s==mark*48,
             "borrowed input/output/scratch differs")
        if index<5544:
            row,projection=divmod(index,7)
            total,reserve=source[row][:2]; normal,critical=rows[row][:2]
            op=(13,14,15,16,17,24,25)[projection]; values=rows[row]
            if projection<5: values=[values[(5,3,4,6,7)[projection]]]
            elif projection==5: values=[values[j] for j in (5,3,4,6,7)]
            wire=struct.pack("<4sBBBB6Q",b"LQV1",op,0,0,0,total,reserve,normal,critical,0,0)
            expected=struct.pack("<"+"Q"*len(values),*values)
            need(n==56 and rc==0 and rec[32:88]==wire and used==len(expected)
                 and rec[89:89+used]==expected and m==(16 if projection<5 else 48 if projection==5 else 72),
                 "actual original Rust value projection differs")
        elif index<5553:
            need(n==56 and m==72 and rc==0 and used==64,"full-u64 contract row differs")
        elif index<5626:
            size=index-5553
            need(n==56 and m==size and rc==(2 if size<64 else 0)
                 and used==(0 if size<64 else 64),"output-span order differs")
        else:
            need(rc in (1,2,3,4) and used==0,"malformed frame published output")
            malformed+=1
    need(malformed==64,"malformed denominator differs")
    return {"records":5690,"original_public_rows":792,"original_public_fields":8,"original_value_projections":5544,
            "op25":792,"op24":792,"op13_to17":3960,"full_u64_contract":9,"output_spans":73,"malformed":64}

def original_elf(raw,host):
    # The original Rust public oracle is not an HIA f0 ELF. Admit its own
    # actual executable entry and exact target/loader/stack instead of
    # claiming it has an f0 symbol.
    machine,_,interp=native.ARCH[host]
    need(64<=len(raw)<=12<<20 and raw[:7]==b"\x7fELF\x02\x01\x01","invalid original ELF64")
    typ,m,ver,entry,phoff,shoff,_,eh,phs,phn,shs,shn,shstr=struct.unpack_from("<HHIQQQIHHHHHH",raw,16)
    need(typ==3 and m==machine and ver==1 and eh==64 and phs==56 and shs==64
         and 0<phn<=32 and 0<shn<=1024 and phoff+phs*phn<=len(raw) and shoff+shs*shn<=len(raw),
         "original ELF target/geometry differs")
    loads=[];interpreters=[];stacks=[]
    for i in range(phn):
        t,flags,off,v,_,fs,ms,align=struct.unpack_from("<IIQQQQQQ",raw,phoff+i*phs)
        if t==1:
            need(fs<=ms and off+fs<=len(raw) and not(flags&2 and flags&1),"unsafe original ELF load")
            loads.append((v,v+ms,flags))
        elif t==3:
            need(off+fs<=len(raw),"invalid original interpreter")
            interpreters.append(raw[off:off+fs])
        elif t==0x6474e551:stacks.append(flags)
    need(interpreters==[interp] and len(stacks)==1 and not stacks[0]&1
         and any(lo<=entry<hi and flags&1 for lo,hi,flags in loads),"original ELF interpreter/entry/stack differs")
    return ident(raw)|{"machine":machine,"elf_type":typ,"direct_exec":True,"original_public_rust_oracle":True}

def admit(obs,archive):
    need(digest(obs)==OBS_SHA and ident(archive)==ARCHIVE,"frozen M05 archive/observation differs")
    doc=decode(obs);artifact=doc["artifact"]
    need(artifact["archive"]==ARCHIVE and len(artifact["members"])==67
         and doc["schema"]=="trnm-hia-m05-qos-cross-target-observation-v1"
         and doc["status"]=="PASS_FINITE_STANDALONE_M05_QOS_PUBLIC_VALUE_ORACLE_HOLD_PRODUCTION",
         "frozen M05 inventory/status differs")
    authority=doc["authority"]
    need(authority["production"] is None and authority["decision"]=="HOLD" and
         all(v is False for k,v in authority.items() if k not in ("production","decision")),
         "frozen M05 authority differs")
    need(doc["source"]["chain_commit"]==OLD and doc["source"]["chain_tree"]==OLD_TREE and
         doc["source"]["exact_original_git_sources"]==38 and
         doc["compiler"]["revision"]=="f33d8da316de8fdf27b504371f1a5310997ff548" and
         doc["compiler"]["tree"]=="378bc0dc613befc7006f1514bd2229357ae0d07c" and
         doc["compiler"]["reviewed_borrowed_implementation"]=="3258dc44d0c0e679aea0571a1ef530c4c958c156e8cc98d7b7d9c850db089564",
         "original/compiler identity differs")
    files={};total=0
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:xz") as tar:
        for m in tar:
            name=m.name
            need(PurePosixPath(name).name==name and name in artifact["members"] and name not in files
                 and m.isfile() and m.type in (tarfile.REGTYPE,tarfile.AREGTYPE),"unexpected archived M05 member")
            row=artifact["members"][name]
            need(m.size==row["bytes"] and 0<=m.size<=12<<20,"M05 archive extent differs")
            total+=m.size;need(total<=64<<20,"M05 expanded archive bound exceeded")
            f=tar.extractfile(m);need(f is not None,"M05 member missing")
            raw=f.read(m.size+1)
            need(ident(raw)==row and not any(x in raw for x in PRIVATE),"M05 member identity/private marker differs")
            files[name]=raw
    need(set(files)==set(artifact["members"]),"M05 archive member roster incomplete")
    need(ident(files["chain-source-identities.json"])==doc["source"]["identities"],"original source identity map differs")
    for arch in ("x86_64","aarch64"):
        obj=decode(files[arch+"-compile.json"])
        need(obj["binary_inventory"]=={"defined":["f0"],"undefined":["abort"]} and obj["extent"]==1<<20
             and obj["core_sha256"]==doc["source"]["verified_core_sha256"]
             and obj["implementation_sha256"]==doc["compiler"]["reviewed_borrowed_implementation"]
             and obj["artifact_bytes"]==len(files[arch+".o"]) and obj["artifact_sha256"]==digest(files[arch+".o"])
             and obj["llvm_ir_sha256"]==digest(files[arch+".ll"]),"experimental object/source ABI differs")
    direct=decode(files["stock-direct-receipt.json"])
    need(direct["chain_migration"]["backend"]=="direct" and direct["binary_inventory"]=={"defined":["f0"],"undefined":["abort"]}
         and direct["core_sha256"]==doc["source"]["verified_core_sha256"]
         and direct["artifact_sha256"]==digest(files["stock-direct.o"]),"stock Direct ABI/source differs")
    for arch in ("x86_64","aarch64"):
        need(ident(files[arch+"-original.stdout"])==REFERENCE_OUTPUT and not files[arch+"-original.stderr"],"actual original stdout differs")
    for arch in ("x86_64","aarch64","stock-direct"):
        need(ident(files[arch+"-guarded.bin"])==COMMON and ident(files[arch+"-external.stdout"])==EXTERNAL
             and not files[arch+"-external.stderr"],"actual prior target streams differ")
    guard_records(files["x86_64-guarded.bin"],files["cases.bin"],files["reference-input.txt"],
                  files["x86_64-original.stdout"],doc["executed"]["hia_external"]["raw_input"])
    return doc,files

def load(root,head):
    obs=ordinary(root/(EVIDENCE+"observation.json"),1<<20);arc=ordinary(root/(EVIDENCE+"artifacts.tar.xz"),8<<20)
    bind_at(root,head,EVIDENCE+"observation.json",obs);bind_at(root,head,EVIDENCE+"artifacts.tar.xz",arc)
    return admit(obs,arc)

def binding(root,head,hosted,doc,files):
    need(re.fullmatch("[0-9a-f]{40}",head) and git(root,"rev-parse","HEAD")==head,"wrong Chain head")
    if hosted:need(not git(root,"status","--porcelain=v1","--untracked-files=no"),"tracked source drift")
    need(git(root,"rev-parse",OLD+"^{tree}")==OLD_TREE,"historical original tree differs")
    rows=decode(files["chain-source-identities.json"]);expected=set(LIVE)
    old_paths={x.split("\t",1)[1] for x in git(root,"ls-tree","-r",OLD,RUST_PREFIX).splitlines()}
    need(len(old_paths)==35 and set(rows)==old_paths|expected and len(rows)==38,"historical source roster differs")
    historical={};source={}
    for rel,row in sorted(rows.items()):
        b=git(root,"show",OLD+":"+rel,raw=True)
        need(ident(b)=={"bytes":row["bytes"],"sha256":row["sha256"]} and native.blob_id(b)==row["git_blob"],
             "historical Rust/Chain source differs")
        bind_at(root,OLD,rel,b);historical[rel]=row
        if rel in LIVE:
            actual=ordinary(root/rel,1<<20)
            need(actual==b==files[LIVE[rel]],"current HIA/original test source differs")
            bind_at(root,head,rel,actual);source[rel]=ident(actual)|{"blob":native.blob_id(actual)}
    for rel,sha in LOCKS.items():
        raw=ordinary(root/rel,2<<20);need(digest(raw)==sha,"stock toolchain source differs")
        bind_at(root,head,rel,raw);source[rel]=ident(raw)|{"blob":native.blob_id(raw)}
    gate=ordinary(root/"config/hia-migration-v1.json",2<<20);bind_at(root,head,"config/hia-migration-v1.json",gate)
    need(next(x for x in decode(gate)["blocking_gates"] if x["id"]=="cross-target")["state"]=="OPEN","stock gate must remain open")
    runners={}
    for rel in RUNNERS:
        b=ordinary(root/rel,1<<20);bind_at(root,head,rel,b);runners[rel]=ident(b)|{"blob":native.blob_id(b)}
    return {"head":head,"tree":git(root,"rev-parse","HEAD^{tree}"),"source":source,"historical":historical,
            "original_commit":OLD,"original_tree":OLD_TREE,"runner":runners,"migration_gate":ident(gate)}

def replay(root,head,mode,out):
    arch=native.native_host(mode,head);doc,files=load(root,head)
    before=binding(root,head,mode=="hosted",doc,files)
    need(out.is_absolute() and out==out.resolve(strict=False) and out!=root and root not in out.parents and not out.exists()
         and not out.is_symlink() and not any(x.is_symlink() for x in out.parents),"fresh external output required")
    out.mkdir(mode=0o700);work=out/"work";work.mkdir(mode=0o700)
    inputs=files["reference-input.txt"];key=arch+"-original";raw=files[key];exe=work/key
    original_info=original_elf(raw,arch);native.write_exe(exe,raw)
    runtime=native.native_runtime(exe,decode(files["runtime-identities.json"])[arch])
    original,stderr=native.run([exe],work,out,key,stdin=inputs)
    need(original==files[key+".stdout"] and stderr==files[key+".stderr"] and ordinary(exe,12<<20)==raw,"native original public Rust output differs")
    reference_rows(inputs,original)
    runs={}
    for lane in ([arch,"stock-direct"] if arch=="x86_64" else [arch]):
        row={}
        for role,readonly in (("replay",()),("external",READONLY)):
            key=lane+"-"+role;raw=files[key];exe=work/key
            info=native.elf(raw,arch,3,readonly);native.write_exe(exe,raw)
            rt=native.native_runtime(exe,decode(files["runtime-identities.json"])[arch])
            need(rt==runtime,"native runtime dependency identity differs")
            if role=="replay":
                stdout,stderr=native.run([exe],work,out,key,stdin=files["cases.bin"])
                need(stdout==files[lane+"-guarded.bin"] and stderr==files[key+".stderr"],"native guard result differs")
                row["records"]=guard_records(stdout,files["cases.bin"],inputs,original,doc["executed"]["hia_external"]["raw_input"])
            else:
                stdout,stderr=native.run([exe],work,out,key)
                need(stdout==files[key+".stdout"] and stderr==files[key+".stderr"],"native external ABI controls differ")
                row["external_abi_controls"]=4;row["static_readonly"]=1
            need(ordinary(exe,12<<20)==raw,"executed HIA artifact changed");row[role]=info
        runs[lane]=row
    need(binding(root,head,mode=="hosted",doc,files)==before,"source interval changed")
    need(digest(ordinary(root/(EVIDENCE+"observation.json"),1<<20))==OBS_SHA and
         ident(ordinary(root/(EVIDENCE+"artifacts.tar.xz"),8<<20))==ARCHIVE,"archive interval changed")
    shutil.rmtree(work)
    report={"schema":"trnm.hia.experimental.m05-qos-native-replay.v1","status":"finite_m05_native_public_value_replay_pass",
            "architecture":arch,"mode":mode,"native_direct_execution":True,"github_hosted_native":mode=="hosted",
            "physical_bare_metal_asserted":False,"qemu_used":False,"fresh_hia_recompile":False,
            "original_public_rust_oracle_reexecuted":True,"fresh_original_rust_recompile":False,
            "original_public_rows":792,"original_public_fields":8,"original_output":REFERENCE_OUTPUT,
            "original_executable":original_info,"observed_native_runtime":runtime,
            "ordinary_selected_consumer_qualified":False,"full_mempool_qualified":False,"whole_chain_qualified":False,
            "stock_cross_target_gate_qualified":False,"source_binding":before,"archive":ARCHIVE,"observation_sha256":OBS_SHA,"runs":runs}
    (out/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument("--head",required=True);p.add_argument("--mode",required=True,choices=("local","hosted"));p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();r=replay(a.root.resolve(strict=True),a.head,a.mode,a.output)
    print("PASS",r["architecture"],"M05 original Rust 792x8, guarded 5690")
if __name__=="__main__":main()
