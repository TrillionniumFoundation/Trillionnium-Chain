#!/usr/bin/env python3
"""Source-bound native ARM64 execution of the finite archived tile quantization object.
No compiler re-emission, stock target change, owner execution or production authority.
"""
from __future__ import annotations
import argparse, ast, hashlib, io, json, os, pathlib, platform, re, stat, struct, subprocess, sys, tarfile, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[2]
REPO="TrillionniumFoundation/Trillionnium-Chain"
BRANCH="refs/heads/feature/chain-hia-native"
SOURCE_PARENT="1b25848bf5db26fa990039872fc076c0617745c1"
SOURCE_TREE="cc15fbbbc9b38b5fe6868cbe42338299b97f486b"
HEPTA_PIN="f33d8da316de8fdf27b504371f1a5310997ff548"
HEPTA_TREE="378bc0dc613befc7006f1514bd2229357ae0d07c"
EVIDENCE="hia/qualification/checkpoint-tile-quantize-cross-target-20261224"
OBS_SHA="25d914d36c7eabcea77c802cdfa780af68a545d8730d4b29124553f0b130f660"
ARC_SHA="518817607d657a9157e458e2a9a4236b50103e3808dd0a30341981be28fc4093"
OBJECT_SHA="26f610001abaec0bf96c7e418e3bfd9f336584712a918c92c4ef5ff4984bb4bf"
CORE_SHA="ff85de78cc0fe6b4cf2ea5b3e02175861cf075305031f522e24ffc07f0f278eb"
EXPECTED_OUTPUT_SHA="07b936b388eb7601f57fc20cf5782abe6c94ab85cf2c7259cf0ff455789ca65f"
EXPECTED_INPUT_SHA="cc47749707db8b5cdc52589b68cfbbf8712b6f7f65adb5e19234310042eea2e4"
PINNED_RUSTC_COMMIT="59807616e1fa2540724bfbac14d7976d7e4a3860"
SOURCE_PINS={'hia/components.json': {'bytes': 1100655, 'git_blob': 'c90fc158da92ac97bf57b749a66a949882e62005', 'sha256': '94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b'}, 'hia/src/checkpoint/tile_quantize.hepta': {'bytes': 7437, 'git_blob': '46950b65de7068e58ce95ef835bcae894d12c058', 'sha256': 'c4e36511b86346227ed2b22b0f52e6a74ddd4342c3f55de5d4b10bd65591199d'}, 'hia/src/crypto/sha256_stream.hepta': {'bytes': 115632, 'git_blob': '94b234b26a3a094f496829ef8bafdeb4ea7c8732', 'sha256': 'a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe'}, 'hia/tests/rust_checkpoint_tile_quantize_reference.rs': {'bytes': 855, 'git_blob': '55ecfb4122d47f5b9875f51c686bc6a4c745d1b0', 'sha256': 'f5a43e70f894f47814565ece560111faf88e0578746add4f1eb73df3c67eb6eb'}, 'hia/tests/test_checkpoint_tile_quantize.py': {'bytes': 7336, 'git_blob': '82479d2410ace1b02edc3862197e5ff1a439d7a5', 'sha256': 'dceec3bd586311de1045d1821b2ff5f343f94c1b809527457a4ab707a8429d30'}, 'hia/toolchain.lock.json': {'bytes': 221, 'git_blob': '72455394a26b79b134218b1f3a6d010ac9f7c0f6', 'sha256': '8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71'}, 'hia/tools/toolchain.py': {'bytes': 14370, 'git_blob': 'fcb35ce207397b5b0bf78dec5ba8b2a38a3424e8', 'sha256': 'c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63'}, 'rust-toolchain.toml': {'bytes': 86, 'git_blob': '8770b1d875864c5356dc4abad904b69ec484817f', 'sha256': '24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a'}, 'trillionnium/Cargo.lock': {'bytes': 42774, 'git_blob': '6427d6a15c34747ca49768ef271b6fd102e67e4f', 'sha256': '7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae'}, 'trillionnium/crates/trnm-mvcc-fee/src/checkpoint_tile_material_v1.rs': {'bytes': 37020, 'git_blob': 'a6a85234ead46189ef32993d5af530afbd69b9b2', 'sha256': '6643eb9536eacbc2a29a463ca76ded72d8c06669f889cbd750499be473db1720'}}
MEMBERS=('aarch64-compile-public.json', 'aarch64.ll', 'aarch64.o', 'aarch64/native-output.bin', 'aarch64/native.stderr', 'aarch64/original-output.bin', 'aarch64/original.stderr', 'actual-result.json', 'composed.hepta', 'frozen_tile_material.rs', 'original-test.py', 'quantize_reference.rs', 'replay.rs', 'source-identities.json', 'source.hepta', 'stimulus.bin', 'stock-direct-public-receipt.json', 'stock-direct.o', 'stock-direct/native-output.bin', 'stock-direct/native.stderr', 'x86_64-compile-public.json', 'x86_64.ll', 'x86_64.o', 'x86_64/native-output.bin', 'x86_64/native.stderr', 'x86_64/original-output.bin', 'x86_64/original.stderr')

COMPONENTS_HISTORY_PIN = {"bytes":1100655,"git_blob":"c90fc158da92ac97bf57b749a66a949882e62005","sha256":"94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b"}
COMPONENTS_CURRENT_VERSIONS = (
    ({"bytes":1101333,"git_blob":"297d7f953eb4ff4b94708d32f4a1b5f16a652eec","sha256":"ddd5d3e0dcaaa4743c1dec364e146ca36011694e1d85fef43af0d59e0599ff4e"}, {"platform/oracle_id_callable_v1/entry.hepta":[{"functions":["or_char_size","or_character","or_error_str","or_id","or_normalize","or_space","or_trim_end","or_trim_start"],"source":"src/oracle/values.hepta"},{"functions":["cp_copy","cp_equal","cp_get","cp_put","cp_wout"],"source":"src/control_plane/core.hepta"},{"functions":["value_utf8"],"source":"src/codec/json_primitives.hepta"}]}),
    ({"bytes":1101573,"git_blob":"4fe454773746513a42fec7cebc1a6113b29d206e","sha256":"817317cbc295f58f31d38ddd43e2f35bdc4c292b982a7958d30e094d47c11d68"}, {"platform/confirmation_query_v1/query.hepta":[],"platform/oracle_deviation_callable_v1/entry.hepta":[],"platform/oracle_id_callable_v1/entry.hepta":[{"functions":["or_char_size","or_character","or_error_str","or_id","or_normalize","or_space","or_trim_end","or_trim_start"],"source":"src/oracle/values.hepta"},{"functions":["cp_copy","cp_equal","cp_get","cp_put","cp_wout"],"source":"src/control_plane/core.hepta"},{"functions":["value_utf8"],"source":"src/codec/json_primitives.hepta"}],"platform/oracle_policy_callable_v1/entry.hepta":[],"platform/oracle_snapshot_guards_callable_v1/entry.hepta":[]}),
)

def need(ok, reason):
    if not ok: raise ValueError(reason)

def ident(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def strict_json(raw):
    def pairs(rows):
        result={}
        for k,v in rows:
            need(k not in result,"duplicate JSON key");result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=pairs)

def regular(root,rel,limit=4<<20):
    p=pathlib.PurePosixPath(rel);need(not p.is_absolute() and p.as_posix()==rel and all(x not in (".","..","") for x in p.parts),"source path")
    q=root
    for part in p.parts:q=q/part;need(not q.is_symlink(),"source symlink")
    m=q.stat();need(stat.S_ISREG(m.st_mode) and m.st_nlink==1 and 0<m.st_size<=limit,"source extent/type")
    b=q.read_bytes();need(len(b)==m.st_size,"source read changed");return b

def git(root,*args,raw=False):
    x=subprocess.check_output(["git","--no-replace-objects",*args],cwd=root,timeout=45,env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
    return x if raw else x.decode().strip()

def checked_registry_history(raw):
    """Project two exact reviewed registry versions onto the unchanged archive."""
    need(SOURCE_PINS["hia/components.json"] == COMPONENTS_HISTORY_PIN,
         "historical components pin changed")
    manifest = strict_json(raw)
    need(isinstance(manifest, dict) and set(manifest) == {"schema", "includes"}
         and manifest["schema"] == "trnm.hia.component-includes.v1"
         and isinstance(manifest["includes"], dict), "components registry schema")
    observed = ident(raw) | {"git_blob": blob(raw)}
    if observed == COMPONENTS_HISTORY_PIN:
        need(len(manifest["includes"]) == 767, "historical components roster")
        return raw
    versions = [additions for pin, additions in COMPONENTS_CURRENT_VERSIONS if observed == pin]
    need(len(versions) == 1, "current components whole-file pin")
    additions = versions[0]
    need(len(manifest["includes"]) == 767 + len(additions), "current components roster")
    for name, rows in additions.items():
        need(name in manifest["includes"] and manifest["includes"][name] == rows,
             "reviewed component registration differs")
        del manifest["includes"][name]
    # The historical registry contains deliberately preserved unsorted entries.
    historical = (json.dumps(manifest, indent=2) + "\n").encode()
    need(ident(historical) | {"git_blob": blob(historical)} == COMPONENTS_HISTORY_PIN,
         "historical components projection differs")
    return historical

def checked_composition_input(root, path, raw):
    if path.relative_to(root).as_posix() != "hia/components.json":
        return raw
    need(raw == regular(root, "hia/components.json"), "current registry capture changed")
    need(git(root, "rev-parse", "HEAD:hia/components.json") == blob(raw),
         "current registry Git blob")
    return checked_registry_history(raw)


def verify_source(root,head):
    need(re.fullmatch("[0-9a-f]{40}",head) is not None and git(root,"rev-parse","HEAD")==head,"current head")
    need(git(root,"rev-parse",SOURCE_PARENT+"^{tree}")==SOURCE_TREE,"historical public source tree")
    for rel,r in SOURCE_PINS.items():
        current=regular(root,rel)
        b=checked_registry_history(current) if rel=="hia/components.json" else current
        need(ident(b)|{"git_blob":blob(b)}==r,"exact source identity")
        for revision in (head,SOURCE_PARENT):
            expected=blob(current) if revision==head else r["git_blob"]
            need(git(root,"rev-parse",revision+":"+rel)==expected,"source Git blob")
    for rel in (EVIDENCE+"/observation.json",EVIDENCE+"/artifacts.tar.xz"):
        b=regular(root,rel);need(git(root,"rev-parse",head+":"+rel)==blob(b),"artifact Git blob")

def verify_archive(observation,archive):
    need(ident(observation)=={"bytes":13763,"sha256":OBS_SHA},"observation identity")
    need(ident(archive)=={"bytes":46472,"sha256":ARC_SHA},"archive identity")
    obs=strict_json(observation)
    need(obs["source_parent"]==SOURCE_PARENT and obs["source_tree"]==SOURCE_TREE and obs["hepta_revision"]==HEPTA_PIN and obs["hepta_tree"]==HEPTA_TREE,"source/compiler binding")
    need(obs["source_parent"]==SOURCE_PARENT and obs["actual_execution"]["total_rows_each_backend"]==69900
         and obs["actual_execution"]["actual_original_bf16_rows"]==65536 and obs["actual_execution"]["actual_original_f32_rows"]==4364
         and obs["actual_execution"]["batch_calls_each"]==18 and obs["actual_execution"]["malformed_original_refusals_each"]==6
         and obs["physical_arm64_qualified"] is False and obs["production_activation"] is False,"archival scope")
    roster=obs["archive_members"];need(set(roster)==set(MEMBERS),"archive roster")
    need(obs["public_artifact_archive"]==ident(archive),"archive binding")
    members={}
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:xz") as tar:
        for i,entry in enumerate(tar):
            need(i<len(MEMBERS) and entry.name in MEMBERS and entry.name not in members and entry.isreg() and not entry.issym() and not entry.islnk(),"archive member kind/name")
            need(entry.size==roster[entry.name]["bytes"] and entry.size<=2<<20,"archive extent")
            b=tar.extractfile(entry).read(entry.size+1);need(ident(b)==roster[entry.name],"archive member bytes")
            members[entry.name]=b
    need(set(members)==set(MEMBERS),"archive member completeness")
    need(ident(members["stimulus.bin"])=={"bytes":349500,"sha256":EXPECTED_INPUT_SHA},"stimulus identity")
    for name in ("x86_64/original-output.bin","aarch64/original-output.bin","x86_64/native-output.bin","aarch64/native-output.bin","stock-direct/native-output.bin"):
        need(ident(members[name])=={"bytes":1118400,"sha256":EXPECTED_OUTPUT_SHA},"original archived exact output")
    receipt=strict_json(members["aarch64-compile-public.json"])
    need(receipt==obs["actual_compilation"]["aarch64"] and receipt["target"]=="aarch64-unknown-linux-gnu" and receipt["core_sha256"]==CORE_SHA
         and receipt["artifact_sha256"]==OBJECT_SHA and receipt["artifact_bytes"]==2304 and receipt["binary_inventory"]=={"defined":["f0"],"undefined":["abort"]}
         and receipt["native_execution_qualified"] is False and receipt["stock_scalar_abi_changed"] is False,"compiler object receipt")
    need(ident(members["aarch64.o"])=={"bytes":2304,"sha256":OBJECT_SHA},"exact object")
    elf_machine(members["aarch64.o"],1,183)
    return obs,members

def elf_machine(raw, expected_type, machine):
    need(len(raw)>=64 and raw[:7]==b"\x7fELF\x02\x01\x01","ELF LP64 little endian")
    kind,arch=struct.unpack_from("<HH",raw,16)
    need(kind==expected_type if isinstance(expected_type,int) else kind in expected_type,"ELF object kind")
    need(arch==machine,"ELF machine")

def verify_composition(root,hepta,members):
    need(git(hepta,"rev-parse","HEAD")==HEPTA_PIN and git(hepta,"rev-parse","HEAD^{tree}")==HEPTA_TREE and not git(hepta,"status","--porcelain","--untracked-files=no"),"locked Hepta tree")
    # Re-use locked Chain composition exactly. This is not stock native build,
    # and the x64-only stock compiler admission remains unchanged.
    sys.path[:0]=[str(root),str(hepta)]
    from hia.tools.toolchain import compose_source
    from hepta.hia_agent_assembly import assemble_program
    import hia.tools.toolchain as toolchain
    import hepta as hepta_module
    need(pathlib.Path(toolchain.__file__).resolve()==root/"hia/tools/toolchain.py" and pathlib.Path(hepta_module.__file__).resolve().parent==hepta/"hepta","locked Python source")
    composed,rows=compose_source(root/"hia/src/checkpoint/tile_quantize.hepta")
    need(composed==members["composed.hepta"] and regular(root,"hia/src/checkpoint/tile_quantize.hepta")==members["source.hepta"],"exact composition")
    core=assemble_program(composed)
    need(core.sha256==CORE_SHA and not core.scalar_entrypoints and core.structured_bytes is None,"verified exact Core contract")
    source_pins=strict_json(members["source-identities.json"])
    for f,b in rows:
        b=checked_composition_input(root,f,b)
        rel=f.relative_to(root).as_posix();need(ident(b)|{"git_blob":blob(b)}==source_pins[rel],"composition source pin")
    # Recreate original pure math declaration closure; no rewriting and no
    # complete checkpoint/owner call. Exact test witness remains original.
    material=regular(root,"trillionnium/crates/trnm-mvcc-fee/src/checkpoint_tile_material_v1.rs")
    test=regular(root,"hia/tests/test_checkpoint_tile_quantize.py")
    adapter=regular(root,"hia/tests/rust_checkpoint_tile_quantize_reference.rs")
    [alias]=re.findall(rb"(?m)^pub type MaterialResult<T>[^\n]+\n",material)
    [require]=re.findall(rb"(?ms)^fn require\(.*?^}\n",material)
    [quant]=re.findall(rb"(?ms)^fn quantize\(.*?^}\n",material)
    [witness]=[ast.literal_eval(x.value) for x in ast.parse(test.decode()).body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="WITNESS" for t in x.targets)]
    need(alias+require+quant+witness==members["frozen_tile_material.rs"] and adapter==members["quantize_reference.rs"] and test==members["original-test.py"],"exact original Rust fragment")


def hosted_binding(root,head,env=os.environ):
    need(env.get("GITHUB_EVENT_NAME")=="push" and env.get("GITHUB_REPOSITORY")==REPO and env.get("GITHUB_REF")==BRANCH and env.get("GITHUB_SHA")==head,"hosted event binding")
    need(env.get("RUNNER_OS")=="Linux" and env.get("RUNNER_ARCH")=="ARM64" and platform.system()=="Linux" and platform.machine()=="aarch64","physical ARM64 runner")
    eventpath=pathlib.Path(env["GITHUB_EVENT_PATH"]);event=strict_json(eventpath.read_bytes())
    need(event["ref"]==BRANCH and event["after"]==head and event["repository"]["full_name"]==REPO and event.get("forced") is False,"exact push tuple")
    need(git(root,"rev-parse","HEAD")==head and not git(root,"status","--porcelain","--untracked-files=no"),"exact clean hosted head")

def execute_native(members,work):
    rust=subprocess.check_output(["rustc","-Vv"],text=True,timeout=15)
    need(rust.startswith("rustc 1.95.0 ") and "host: aarch64-unknown-linux-gnu" in rust and ("commit-hash: "+PINNED_RUSTC_COMMIT) in rust,"native pinned Rust")
    for name in ("frozen_tile_material.rs","quantize_reference.rs","replay.rs","aarch64.o"):
        f=work/name
        with f.open("xb") as stream:stream.write(members[name])
    for name,source,extra in (("original","quantize_reference.rs",[]),("native","replay.rs",["-C","link-arg="+str(work/"aarch64.o")])):
        output=work/name
        build=subprocess.run(["rustc","--edition=2021","-D","warnings","-O",*extra,str(work/source),"-o",str(output)],capture_output=True,timeout=120)
        need(build.returncode==0 and not build.stdout and not build.stderr,"native Rust link")
        elf_machine(output.read_bytes(),(2,3),183)
    original=subprocess.run([str(work/"original")],input=members["stimulus.bin"],capture_output=True,timeout=60)
    native=subprocess.run([str(work/"native")],input=members["stimulus.bin"],capture_output=True,timeout=60)
    need(original.returncode==native.returncode==0 and not original.stderr and native.stderr==b"18 original corpus blocks, six original refusal controls, all input/output/scratch canaries exact\n","native driver result")
    need(original.stdout==native.stdout==members["aarch64/original-output.bin"]==members["aarch64/native-output.bin"],"native original/data parity")
    values=list(struct.iter_unpack("<qQ",original.stdout));need(len(values)==69900 and sum(s==2 for _,s in values[:65536])==256 and values[0x3f80]==(16384,0) and values[0x4000]==(32767,1) and values[0x7f80]==(0,2),"original boundary values")
    return {"original_executable":ident((work/"original").read_bytes()),"native_executable":ident((work/"native").read_bytes()),"output":ident(original.stdout),"original_bf16_rows":65536,"original_f32_rows":4364,"actual_guarded_batches":18,"actual_original_refusals":6}

def main():
    a=argparse.ArgumentParser();a.add_argument("--mode",choices=("hosted-arm64","local-audit"),required=True);a.add_argument("--head",required=True);a.add_argument("--hepta",type=pathlib.Path,required=True);a.add_argument("--output",type=pathlib.Path,required=True);args=a.parse_args()
    output=args.output.absolute();need(not output.exists() and not output.is_relative_to(ROOT) and output.parent.is_dir(),"fresh external sanitized report")
    stage="source"
    try:
        verify_source(ROOT,args.head)
        stage="archive";o,m=verify_archive(regular(ROOT,EVIDENCE+"/observation.json"),regular(ROOT,EVIDENCE+"/artifacts.tar.xz"))
        stage="composition";verify_composition(ROOT,args.hepta.resolve(strict=True),m)
        result={"schema":"TRNM-CHECKPOINT-TILE-QUANTIZE-HOSTED-ARM64-OBSERVATION-v1","head":args.head,"artifact_sha256":OBJECT_SHA,"scope":"finite original pure math only","hosted_physical_arm64_qualified":False,"native_compiler_reemitted":False,"production_activation":False,"whole_chain_qualified":False}
        if args.mode=="hosted-arm64":
            stage="host";hosted_binding(ROOT,args.head)
            stage="execution"
            with tempfile.TemporaryDirectory(prefix="tile-quantize-arm64-") as t:result["actual"]=execute_native(m,pathlib.Path(t))
            stage="final_identity";hosted_binding(ROOT,args.head);verify_source(ROOT,args.head)
            result.update(status="PASS_NATIVE_ARM64_FINITE_VALUE_REPLAY",hosted_physical_arm64_qualified=True)
        else:result["status"]="PASS_LOCAL_SOURCE_ARCHIVE_AUDIT_NO_NATIVE_EXECUTION"
    except Exception:
        result={"schema":"TRNM-CHECKPOINT-TILE-QUANTIZE-HOSTED-ARM64-OBSERVATION-v1","status":"FAIL_CLOSED","stage":stage,"hosted_physical_arm64_qualified":False,"production_activation":False,"whole_chain_qualified":False}
        with output.open("x") as f:f.write(json.dumps(result,sort_keys=True,indent=2)+"\n")
        raise SystemExit(1)
    with output.open("x") as f:f.write(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(result["status"])

if __name__=="__main__":main()
