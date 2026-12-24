"""Actual native Witness request cases against a separate safe original libtest.

Only the existing tests.rs receives an extra test-module declaration in a fresh
private checkout. Original request code and forbid(unsafe_code) stay unchanged.
The native observer is a separate FFI executable; it is never compiled into Node.
"""
from __future__ import annotations
import argparse,hashlib,json,os,shutil,subprocess,sys,time,tomllib,traceback
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from hia.platform.generation_witness_current_v13.qualify import source_snapshot as predecessor_snapshot
from hia.platform.generation_witness_request_v16.binding import bind_sources
from hia.platform.generation_witness_request_v16.build import LinkedRequest
TEST_PATH="trillionnium/crates/trnm-pon-node/src/pq_rollback_witness/tests.rs"
COMPILER_SHA256="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
FORMAL_INPUTS=("formal/pon-nakamoto-v1/vectors/consensus-arithmetic-v1.json",
               "formal/pon-nakamoto-v1/vectors/consensus-domain-v2.json")

def need(ok,message):
    if not ok:raise ValueError(message)
def ident(path):
    path=Path(path);need(not path.is_symlink(),"symlinked source/artifact")
    data=path.read_bytes();return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def save(path,value):
    with Path(path).open("x") as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write("\n")

class Commands:
    def __init__(self,out,env):
        self.out=out/"commands";self.out.mkdir();self.env=env;self.rows=[]
    def __call__(self,argv,cwd=ROOT,timeout=120):
        label=str(len(self.rows)).zfill(3);rawout=rawerr=b"";code=None;problem=None
        started=time.monotonic();argv=[str(x) for x in argv]
        try:
            answer=subprocess.run(argv,cwd=cwd,env=self.env,capture_output=True,
                                  stdin=subprocess.DEVNULL,timeout=timeout)
            rawout,rawerr,code=answer.stdout,answer.stderr,answer.returncode
        except subprocess.TimeoutExpired as error:
            rawout,rawerr=error.stdout or b"",error.stderr or b"";problem=error
        except BaseException as error:problem=error
        finally:
            (self.out/(label+".stdout")).write_bytes(rawout);(self.out/(label+".stderr")).write_bytes(rawerr)
            row={"argv":argv,"cwd":str(cwd),"timeout_seconds":timeout,"exit_code":code,
                 "seconds":time.monotonic()-started,"stdout":ident(self.out/(label+".stdout")),
                 "stderr":ident(self.out/(label+".stderr")),"exception":None if problem is None else repr(problem)}
            row["selected_environment"]={key:self.env[key] for key in (
                "RUSTC","CARGO_HOME","CARGO_BUILD_JOBS","CARGO_INCREMENTAL",
                "CARGO_PROFILE_DEV_DEBUG","RUSTFLAGS","LD_LIBRARY_PATH","TMPDIR",
                "GIT_NO_LAZY_FETCH","GIT_NO_REPLACE_OBJECTS") if key in self.env}
            save(self.out/(label+".json"),row);self.rows.append(row)
        if problem is not None:raise problem
        answer.check_returncode();return answer

def snapshot(commands):
    result=predecessor_snapshot(commands)
    for path,raw in bind_sources().items():
        need(path.read_bytes()==raw,"source interval changed while capturing")
        result[str(path.relative_to(ROOT))]=ident(path)
    for name in FORMAL_INPUTS:
        raw=(ROOT/name).read_bytes()
        actual=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        original=commands(["git","rev-parse","HEAD:"+name]).stdout.decode().strip()
        need(actual==original,"original formal include Git identity differs: "+name)
        need(result[name]==ident(ROOT/name),"formal include changed while capturing")
    return result

def cargo_configuration(root,env):
    home=Path(env.get("CARGO_HOME",str(Path.home()/".cargo"))).absolute()
    roots={home,*(path/".cargo" for path in (root,*root.parents))}
    return {str(directory/name):ident(directory/name) if (directory/name).exists() else None
            for directory in sorted(roots) for name in ("config","config.toml")}

def execute_profile(out,run,env,selected_cargo,images,source_inputs):
    source=ROOT
    run(['bash','scripts/project-preflight.sh','--dev'],source)
    def git(*args):
     return run(['git','--no-replace-objects',*args],source).stdout.decode().strip()
    head=git('rev-parse','HEAD');gitdir=Path(git('rev-parse','--absolute-git-dir'))
    common=Path(git('rev-parse','--git-common-dir'))
    if not common.is_absolute():common=source/common
    run(['git','diff','--quiet','--','trillionnium'],source)
    root=out/'checkout'
    shutil.copytree(source,root,ignore=shutil.ignore_patterns('.git','__pycache__','target'))
    run(['git','init','-q',str(root)],out)
    (root/'.git/objects/info/alternates').write_text(str(common.resolve()/'objects')+'\n')
    run(['git','symbolic-ref','HEAD','refs/heads/feature/chain-hia-native'],root)
    run(['git','update-ref','refs/heads/feature/chain-hia-native',head],root)
    (root/'.git/index').write_bytes((gitdir/'index').read_bytes())
    run(['git','remote','add','origin','https://github.com/TrillionniumFoundation/Trillionnium-Chain.git'],root)
    # Check actual copied bytes, independently of Git index flags. These are the
    # files the compiler and the separate observer will consume.
    copied_inputs={name:ident(root/name) for name in source_inputs}
    need(copied_inputs==source_inputs,'actual copied build inputs differ')
    frozen=ident(source/TEST_PATH)
    tests=root/TEST_PATH;assert ident(tests)==frozen
    prefix=tests.read_bytes()
    module=root/'hia/tests/rust_generation_witness_request_v16_oracle.rs'
    delta=('\n#[path = '+json.dumps(str(module))+']\nmod hia_request_v16_differential;\n').encode()
    tests.write_bytes(prefix+delta)
    copied_inputs[TEST_PATH]=ident(tests)
    save(out/'copied-source-inputs.json',copied_inputs)
    changed=run(['git','diff','--name-only','HEAD','--','trillionnium'],root).stdout.decode().splitlines()
    need(changed==[TEST_PATH],'another original Rust source changed in test overlay')
    witness=root/'trillionnium/crates/trnm-pon-node/src/pq_rollback_witness.rs'
    assert hashlib.sha256(witness.read_bytes()).hexdigest()=='18684092d5a701e4a11587361b0181d2ce80e8ec194e3092b7e6276b9a81a561'
    (out/'test-overlay.json').write_text(json.dumps({'source_head':head,'source_checkout_read_only':True,
     'original_implementation':ident(witness),'original_test_prefix':frozen,'test_delta_utf8':delta.decode(),
     'test_after':ident(tests),'extra_test_module':ident(module),'unchanged_release_tree_claim':False},indent=2)+'\n')
    run(['bash','scripts/project-preflight.sh','--dev'],root)
    cargo=selected_cargo
    rustc=env['RUSTC']
    config_inputs=cargo_configuration(root,env)
    build_environment=hashlib.sha256(json.dumps(env,sort_keys=True).encode()).hexdigest()
    run([rustc,'--version','--verbose'],root)
    run([cargo,'--version'],root)
    result=run([cargo,'test','--locked','--offline','--manifest-path',root/'trillionnium/Cargo.toml',
     '--target-dir',out/'cargo-target','--lib','-p','trnm-pon-node','--no-run','--message-format=json'],root,900)
    events=[json.loads(line) for line in result.stdout.splitlines()]
    assert events[-1]['reason']=='build-finished' and events[-1]['success'] is True
    matches=[x for x in events if x.get('reason')=='compiler-artifact' and x.get('target',{}).get('name')=='trnm_pon_node' and x.get('profile',{}).get('test') and x.get('executable')]
    assert len(matches)==1 and matches[0]['fresh'] is False
    need(matches[0]['features']==['default'] and
         Path(matches[0]['target']['src_path'])==root/'trillionnium/crates/trnm-pon-node/src/lib.rs',
         'libtest graph/entry differs')
    binary=Path(matches[0]['executable'])
    assert binary.is_relative_to(out/'cargo-target')
    libtest=binary
    release=run([cargo,'build','--locked','--offline','--manifest-path',root/'trillionnium/Cargo.toml',
     '--target-dir',out/'cargo-target','--lib','-p','trnm-pon-node','--message-format=json'],root,900)
    events=[json.loads(line) for line in release.stdout.splitlines()]
    assert events[-1]['reason']=='build-finished' and events[-1]['success'] is True
    names=('trnm_pon_node','trnm_service_settlement','trnm_crypto_primitives','trnm_protocol','rusqlite','serde_json','libc','hex','zeroize')
    libraries={}
    for name in names:
     found=[x for x in events if x.get('reason')=='compiler-artifact' and x.get('target',{}).get('name')==name and x.get('target',{}).get('kind')==['lib'] and not x.get('profile',{}).get('test')]
     assert len(found)==1,name
     if name=='trnm_pon_node':
      need(found[0]['fresh'] is False and found[0]['features']==['default'],
           'original ordinary Node library was not freshly built with its exact features')
     paths=[Path(p) for p in found[0]['filenames'] if p.endswith('.rlib')]
     assert len(paths)==1 and paths[0].is_relative_to(out/'cargo-target')
     libraries[name]=paths[0]
    native_paths=set();static_libraries={};sqlite=[]
    for event in events:
     if event.get('reason')=='build-script-executed':
      if event['package_id'].endswith('libsqlite3-sys@0.39.1'):sqlite.append(event)
      for linked in event['linked_paths']:
       assert linked.startswith('native=')
       assert Path(linked[7:]).is_relative_to(out/'cargo-target')
       native_paths.add(linked)
       for archive in Path(linked[7:]).glob('*.a'):
        static_libraries[str(archive.relative_to(out/'cargo-target'))]=ident(archive)
    need(len(sqlite)==1 and sqlite[0]['linked_libs']==['static=sqlite3'] and
         len(sqlite[0]['linked_paths'])==1,'locked bundled SQLite build evidence differs')
    sqlite_library=ident(Path(sqlite[0]['linked_paths'][0][7:])/'libsqlite3.a')
    cmd=[rustc,'--edition=2024','-Dwarnings','-C','debuginfo=0','-L','dependency='+str(out/'cargo-target/debug/deps')]
    for name,path in libraries.items():cmd+=['--extern',name+'='+str(path)]
    for linked in sorted(native_paths):cmd+=['-L',linked]
    native=out/'native-request-v16-reference'
    run(cmd+[root/'hia/tests/rust_generation_witness_request_v16_reference.rs','-o',native],root,180)
    need(hashlib.sha256(json.dumps(env,sort_keys=True).encode()).hexdigest()==build_environment,
         'selected original build environment changed')
    need(cargo_configuration(root,env)==config_inputs,'Cargo configuration changed during build')
    build_record={'cargo_locked':True,'cargo_offline':True,'cargo_build_jobs':1,
                  'cargo_incremental':False,'dev_debuginfo':0,
                  'build_environment_sha256':build_environment,
                  'cargo_configuration_inputs':config_inputs,
                  'libraries':{name:{'artifact':str(path.relative_to(out/'cargo-target')),**ident(path)}
                               for name,path in libraries.items()},
                  'native_libraries':static_libraries,'bundled_sqlite':sqlite_library}
    save(out/'original-build-inputs.json',build_record)
    reports={}
    for backend in ('selfhost','direct'):
     image=images[backend]
     assert ident(Path(image['path']))['sha256']==image['sha256']
     env['TRNM_HIA_V16_IMAGE']=json.dumps(image)
     env['TRNM_HIA_V16_OUTPUT']=str(out/backend)
     answer=run([native],root,180)
     reports[backend]=json.loads((out/backend/'report.json').read_text())
     assert json.loads(answer.stdout)==reports[backend]
    env.pop('TRNM_HIA_V16_IMAGE')
    env['TRNM_HIA_V16_OUTPUT']=str(out/'original')
    run([libtest,'--exact','pq_rollback_witness::tests::hia_request_v16_differential::original_request_v16_oracle','--nocapture'],root,180)
    original=json.loads((out/'original/report.json').read_text())
    keys=('case','operation','has_inherited_deadline','result','unavailable','before_unavailable','last_verified','before_last_verified','durable_before','durable_after','transport_calls','finished_after_inherited')
    def projection(row):return {key:row[key] for key in keys}
    expected=[projection(x) for x in original['cases']]
    for backend,report in reports.items():
     assert [projection(x) for x in report['cases']]==expected,backend
     assert report['status']=='PASS' and report['actual_completed_unix_exchanges']==16
    assert len(expected)==26 and original['actual_completed_unix_exchanges']==16
    assert ident(witness)['sha256']=='18684092d5a701e4a11587361b0181d2ce80e8ec194e3092b7e6276b9a81a561'
    assert tests.read_bytes()==prefix+delta
    changed=run(['git','diff','--name-only','HEAD','--','trillionnium'],root).stdout.decode().splitlines()
    need(changed==[TEST_PATH] and not run(['git','ls-files','--others','--exclude-standard','--','trillionnium'],root).stdout,
         'original Rust build input changed beyond the declared test module')
    assert '#![forbid(unsafe_code)]' in (root/'trillionnium/crates/trnm-pon-node/src/lib.rs').read_text()
    assert (root/'trillionnium/crates/trnm-pon-node/src/lib.rs').read_bytes()==(source/'trillionnium/crates/trnm-pon-node/src/lib.rs').read_bytes()
    need({name:ident(root/name) for name in copied_inputs}==copied_inputs,
         'actual copied compilation or observer input changed during execution')
    need(cargo_configuration(root,env)==config_inputs,'Cargo configuration changed during execution')
    receipt={'status':'PASS','actual_fresh_libtest':ident(libtest),'native_reference':ident(native),'original_implementation_unchanged':True,'forbid_unsafe_unchanged':True,'test_overlay':ident(out/'test-overlay.json'),'cases_per_profile':26,'native_calls':52,'actual_service_exchanges':48,'actual_late_complete_receipts':6,'release_tree_unmodified_claim':False,'original_and_native_separate_processes':True,'all_error_domains_qualified':False,'whole_chain_native':False,
             'copied_source_inputs':ident(out/'copied-source-inputs.json'),
             'copied_source_count':len(copied_inputs),'copied_source_unchanged':True,
             'original_build_inputs':ident(out/'original-build-inputs.json')}
    return receipt

def qualify(output):
    output=Path(output).absolute()
    need(not output.is_relative_to(ROOT),"evidence must be outside source checkout")
    output.mkdir(mode=0o700)
    env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_NO_REPLACE_OBJECTS":"1","GIT_OPTIONAL_LOCKS":"0",
         "CARGO_BUILD_JOBS":"1","CARGO_INCREMENTAL":"0","CARGO_PROFILE_DEV_DEBUG":"0","RUSTFLAGS":"-Dwarnings"}
    env.pop("CARGO_ENCODED_RUSTFLAGS",None)
    env["RUSTC"]=os.environ.get("TRNM_HIA_RUSTC","rustc")
    cargo=os.environ.get("TRNM_HIA_CARGO","cargo")
    (output/"tmp").mkdir();env["TMPDIR"]=str(output/"tmp")
    commands=Commands(output,env);started=time.monotonic();problem=None
    report={"schema":"trnm.witness-request-qualified.v16","status":"FAIL","backends":{},
            "whole_chain_native":False,"all_error_domains_qualified":False,
            "authenticated_constructor_retired":False,"independent_administration_qualified":False,
            "runtime_c_carrier":False,"production_activation":False,"unchanged_release_tree_claim":False}
    try:
        need(not sys.flags.optimize and os.environ.get("PYTHONOPTIMIZE") in (None,"","0"),"optimized Python refused")
        compiler=os.environ.get("HIA_NATIVE_COMPILER")
        need(compiler and os.environ.get("HIA_NATIVE_COMPILER_SHA256")==COMPILER_SHA256
             and ident(compiler)["sha256"]==COMPILER_SHA256,"actual fixed HIA compiler required")
        channel=tomllib.loads((ROOT/"rust-toolchain.toml").read_text())["toolchain"]["channel"]
        tools={}
        for name,command in (("rustc",env["RUSTC"]),("cargo",cargo)):
            found=shutil.which(command);need(found is not None,"missing actual Rust tool")
            path=Path(found).resolve(strict=True)
            version=commands([path,"--version"]).stdout.decode()
            need(version.split()[1]==channel,"actual Rust/Cargo version differs")
            tools[name]={"path":str(path),**ident(path),"version":version}
        env["RUSTC"]=tools["rustc"]["path"];cargo=tools["cargo"]["path"]
        sysroot=Path(commands([env["RUSTC"],"--print","sysroot"]).stdout.decode().strip())
        need(sysroot.is_absolute() and (sysroot/"lib").is_dir(),"actual Rust sysroot missing")
        # Cargo appends its own exact target/deps and target-specific sysroot
        # paths. The pinned prefix/lib is the original loader contract's fourth
        # required directory, not an added external search path.
        env["LD_LIBRARY_PATH"]=str(sysroot/"lib")
        report["tools"]=tools
        commands(["bash","scripts/project-preflight.sh","--dev"])
        report["source_before"]=snapshot(commands)
        report["git_before"]=commands(["git","rev-parse","HEAD","HEAD^{tree}"]).stdout.decode().splitlines()
        images={};carriers={}
        for backend in ("selfhost","direct"):
            destination=output/("native-"+backend)
            with LinkedRequest(backend,output=destination) as built:
                images[backend]={"backend":backend,"path":str(built.library),"sha256":built.artifact_sha256}
                carriers[backend]=(destination/"carrier.o").read_bytes()
                report["backends"][backend]={"image":ident(built.library),"build":ident(destination/"build.json")}
        need(carriers["selfhost"]==carriers["direct"],"native carrier differs across compiler backends")
        report["actual"]=execute_profile(output,commands,env,cargo,images,report['source_before'])
        need(report["actual"]["status"]=="PASS","actual differential failed")
        for image in images.values():need(ident(image["path"])["sha256"]==image["sha256"],"native image changed")
        for tool in tools.values():need(ident(tool["path"])=={k:tool[k] for k in ("bytes","sha256")},"original Rust tool changed")
        report["status"]="PENDING_SOURCE_INTERVAL"
    except BaseException as error:
        problem=error;report.update(status="FAIL",traceback=traceback.format_exc())
    finally:
        if "source_before" in report:
            try:
                report["source_after"]=snapshot(commands)
                report["git_after"]=commands(["git","rev-parse","HEAD","HEAD^{tree}"]).stdout.decode().splitlines()
                need(report["source_before"]==report["source_after"] and report["git_before"]==report["git_after"],"source interval changed")
                report["source_unchanged"]=True
            except BaseException as error:
                report.update(status="FAIL",source_interval_traceback=traceback.format_exc())
                if problem is None:problem=error
        if report["status"]=="PENDING_SOURCE_INTERVAL":report["status"]="NORMAL_AND_DEADLINE_DOMAIN_PASS"
        report["commands"]=commands.rows;report["seconds"]=time.monotonic()-started
        save(output/"result.json",report)
    if problem is not None:raise problem
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",required=True,type=Path)
    result=qualify(parser.parse_args().output)
    print(json.dumps({"status":result["status"],"actual":result.get("actual")}))
if __name__=="__main__":main()
