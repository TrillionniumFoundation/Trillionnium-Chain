"""Qualify only the grouped reservation path on a real Linux AArch64 runner."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, os, platform, re, shutil, stat, struct, subprocess, sys, time, traceback
if not __debug__ or os.environ.get('PYTHONOPTIMIZE'):raise RuntimeError('Optimized Python refused')
sys.dont_write_bytecode=True
FEATURE='hia-node-grouped-shard-reservation-native'
PROFILE='TRNM_NODE_GROUPED_SHARD_RESERVATION_PROFILE'
SYMBOL='trnm_node_grouped_shard_reservation_hia_v1'
NODE='trillionnium/crates/trnm-pon-node/'
ENGINE=NODE+'src/store/storage_service/shard/plan/grouped_v3/engine.rs'
OLD_TESTS=NODE+'src/store/storage_service/version_grouped_shard_v3_tests.rs'
ORIGINAL=(
'native_grouped_storage_keeps_six_parents_eighteen_children_and_cold_done_readback',
'native_grouped_cold_repair_uses_four_original_shards_and_preserves_done_debits',
'native_grouped_late_alias_foreign_child_and_short_caps_preflight_before_effects',
'native_grouped_pending_parent_cannot_recreate_missing_child_history',
'native_grouped_pending_and_unstarted_children_never_redispatch_initial_copy',
'native_grouped_repair_requires_distinct_complete_parent_authority_before_effects',
'native_grouped_done_reconcile_survives_unrelated_native_block_and_child_reopen')
DIFFERENTIAL=(
'ordinary_reservation_exact_limits_and_prior_cache',
'ordinary_reservation_all_original_overflow_edges',
'ordinary_reservation_each_limit_refuses_without_consuming',
'ordinary_reservation_boundary_cross_product_matches_complete_original')
ROOT=Path(__file__).resolve().parents[3]
TARGET='aarch64-unknown-linux-gnu'
HERE='hia/platform/node_grouped_shard_reservation_aarch64_v1/'
def need(ok,message):
    if not ok:raise ValueError(message)
def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def state(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_uid,s.st_gid]
def read(p):
    need(p.resolve(strict=True)==p,'Canonical input required')
    s=p.lstat();need(stat.S_ISREG(s.st_mode)and s.st_nlink>=1,'Regular input required')
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),'rb')as f:
        need(state(os.fstat(f.fileno()))==state(s),'Held input FD differs');raw=f.read()
        need(state(os.fstat(f.fileno()))==state(s),'Input changed during read')
    need(state(p.lstat())==state(s),'Input path changed')
    return raw,{**identity(raw),'mode':stat.S_IMODE(s.st_mode),'physical':state(s)}
def save(p,value,mode=0o600):
    raw=value if isinstance(value,bytes)else(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    with os.fdopen(fd,'wb')as f:f.write(raw);os.fchmod(f.fileno(),mode)
    need(read(p)[0]==raw,'Written evidence differs')
    return {'path':str(p),**identity(raw)}
def inventory(root):
    rows={}
    for parent,dirs,files in os.walk(root,followlinks=False):
        parent=Path(parent)
        if parent==root:dirs[:]=[n for n in dirs if n!='.git']
        for name in dirs:
            p=parent/name;need(p.resolve(strict=True)==p and p.is_dir(),'Source directory differs')
        for name in files:
            p=parent/name;rows[p.relative_to(root).as_posix()]=read(p)[1]
    return dict(sorted(rows.items()))
def git_metadata(root):
    rows={}
    for parent,dirs,files in os.walk(root/'.git',followlinks=False):
        parent=Path(parent)
        if parent==root/'.git':dirs[:]=[n for n in dirs if n!='objects']
        for name in dirs:
            p=parent/name;need(p.resolve(strict=True)==p and p.is_dir(),'Git directory differs')
        for name in files:
            p=parent/name;rows[p.relative_to(root).as_posix()]=read(p)[1]
    alt=root/'.git/objects/info/alternates'
    if alt.exists():rows[alt.relative_to(root).as_posix()]=read(alt)[1]
    need('.git/index'in rows and '.git/HEAD'in rows,'Actual private index/head required')
    return dict(sorted(rows.items()))
def native_platform():
    need(platform.system()=='Linux' and platform.machine()=='aarch64'
         and struct.calcsize('P')==8 and sys.byteorder=='little'
         and os.sysconf('SC_PAGE_SIZE')==4096,'Native Linux AArch64 LP64 little-endian/4096 required')
    raw=Path('/proc/meminfo').read_bytes()
    line=next((line for line in raw.splitlines()if line.startswith(b'MemTotal:')),None)
    need(line is not None and int(line.split()[1])*1024>=6*1024**3,'At least six GiB native runner memory required')
    return {'system':platform.system(),'machine':platform.machine(),'pointer_bytes':8,
            'byteorder':sys.byteorder,'page_bytes':4096,'meminfo':identity(raw),
            'runner':{k:os.environ[k]for k in ('RUNNER_NAME','RUNNER_OS','RUNNER_ARCH',
                      'GITHUB_REPOSITORY','GITHUB_SHA','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','GITHUB_JOB')if k in os.environ}}

def committed_sources(root, physical, raw_tree):
    entries={}
    for row in raw_tree.split(b'\0'):
        if not row:continue
        header,name=row.split(b'\t',1);mode,kind,oid=header.split()
        name=name.decode('utf-8')
        need(name not in entries and not Path(name).is_absolute()and '..'not in Path(name).parts,
             'Canonical unique actual committed tree path')
        entries[name]=(mode,kind,oid)
    selected={}
    for name,pin in physical.items():
        need(name in entries,'Every materialized source is committed: '+name)
        mode,kind,oid=entries[name]
        need(kind==b'blob'and mode in (b'100644',b'100755'),'Regular committed source class: '+name)
        body,current=read(root/name)
        actual=hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()
        need(current==pin and actual.encode()==oid and pin['mode']==int(mode,8)&0o777,
             'Exact current committed source bytes and mode: '+name)
        selected[name]={'bytes':pin['bytes'],'sha256':pin['sha256'],'mode':pin['mode'],'git_blob':actual}
    return {'complete_tree_entries':len(entries),'materialized_sources':selected,
            'all_materialized_source_bytes_modes_match_head':True,'whole_git_history_claimed':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('rust-toolchain','cargo-home','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--expected-head',required=True);p.add_argument('--expected-tree',required=True)
    a=p.parse_args();out=a.output
    need(out.is_absolute()and out.parent.resolve(strict=True)==out.parent and not out.exists(),'Fresh canonical output')
    need(not(os.statvfs(out.parent).f_flag&(os.ST_NOEXEC|os.ST_RDONLY)),'Executable output filesystem')
    space=os.statvfs(out.parent)
    need(space.f_bavail*space.f_frsize>=8*1024**3,'Eight GiB available native qualification output space required')
    need(re.fullmatch('[0-9a-f]{40}',a.expected_head)and re.fullmatch('[0-9a-f]{40}',a.expected_tree),'Exact expected source commit/tree')
    out.mkdir(mode=0o700);(out/'tmp').mkdir()
    watched={};commands=[];before=gb=None;root=None;start=time.monotonic()
    result={'schema':'trnm.node-grouped-reservation-native-aarch64-qualification.v1','status':'FAIL_PRESERVED',
      'source_written_by_controller':False,'native_linux_aarch64_required':True,'exact_committed_source_required':True,
      'original_method_bodies_changed':False,'original_method_deadlines_changed':False,
      'whole_node_qualified':False,'exact_final_commit_qualified':False,'production_activation':False,
      'native_runtime_executed':False,'native_c_abi_executed':False,'outer_timeout_seconds':None}
    def fixed(path):
        raw,row=read(path);need(str(path)not in watched or watched[str(path)]==row,'Repeated fixed input differs')
        watched[str(path)]=row;return raw
    def command(label,argv,cwd,env,timeout=None,success=True):
        base=out/'commands';base.mkdir(exist_ok=True)
        so=base/(label+'.stdout.raw');se=base/(label+'.stderr.raw')
        row={'label':label,'argv':[str(x)for x in argv],'cwd':str(cwd),'timeout_seconds':timeout,
             'selected_hia_profile':env.get(PROFILE),'returncode':None}
        commands.append(row)
        print(json.dumps({'stage':label,'status':'STARTED'}),flush=True)
        t=time.monotonic()
        try:
            with so.open('xb')as stdout,se.open('xb')as stderr:
                proc=subprocess.run(row['argv'],cwd=cwd,env=env,stdout=stdout,stderr=stderr,timeout=timeout)
            row['returncode']=proc.returncode
        finally:
            row['seconds']=time.monotonic()-t
            for path,key in ((so,'stdout'),(se,'stderr')):
                if path.is_file():row[key]={'path':str(path),**identity(read(path)[0])}
        if success:need(row['returncode']==0,'Original command failed: '+label)
        return read(so)[0],read(se)[0],row['returncode']
    try:
        fixed(Path(__file__).resolve())
        result['platform']=native_platform()
        root=ROOT
        need(root.resolve(strict=True)==root and not out.is_relative_to(root)
             and not root.is_relative_to(out),'Canonical disjoint exact committed source')
        result['source_root']=str(root)
        before=inventory(root);gb=git_metadata(root)
        result['complete_source_before']=save(out/'source-before.json',before)
        result['complete_nonobject_git_before']=save(out/'git-before.json',gb)
        producer_path=root/(HERE+'build_static.py')
        spec=importlib.util.spec_from_file_location('actual_grouped_arm_source_producer',producer_path)
        producer=importlib.util.module_from_spec(spec);spec.loader.exec_module(producer)
        need(Path(producer.__file__).resolve(strict=True)==producer_path and producer.ROOT==root,
             'Actual current ARM producer module origin')
        need(len(producer.SOURCES)==29 and tuple(sorted(set(producer.SOURCES)))==producer.SOURCES,
             'Original complete ARM source domain')
        sources={n:identity(read(root/n)[0])for n in producer.SOURCES}
        manifest=read(root/producer.MANIFEST)[0]
        need(manifest==producer.manifest(sources),'Complete current 29-source original manifest')
        encoded=read(root/producer.ARCHIVE)[0]
        need(re.fullmatch(b'[0-9a-f]+\n',encoded)is not None,'Canonical fixed ARM archive encoding')
        archive=bytes.fromhex(encoded.decode())
        need(identity(archive)==producer.PINS['libtrnm_node_grouped_shard_reservation_aarch64.a']
             and (archive.hex()+'\n').encode()==encoded,'Exact independently emitted ARM archive')
        archive_path=out/'libtrnm_node_grouped_shard_reservation_aarch64.a'
        save(archive_path,archive)
        result['current_profile']={'source_count':len(sources),'sources':sources,
                                  'manifest':identity(manifest),'encoded':identity(encoded),'archive':identity(archive)}
        result['original_producer_reexecuted']=False
        old=read(root/OLD_TESTS)[0]
        need(identity(old)=={'bytes':28201,'sha256':'2f08c2378c3d5855faf11870a3e5b56282e1db8ae05d41647021bc7abe662167'},'Complete seven original Node methods changed')
        engine=read(root/ENGINE)[0];s=engine.index(b'fn storage_reservation(');e=engine.index(b'\nimpl Node {',s)
        need(identity(engine[s:e])=={'bytes':1583,'sha256':'fec3b4b2404448378a1df9dae5d53f07666177609eb4fbe45573d885dff46a42'},'Complete original Rust oracle changed')
        env={k:v for k,v in os.environ.items()if not k.startswith(('GIT_','PYTHON','CARGO_','RUSTUP_','HIA_','TRNM_','HEPTA_'))
             and k not in {'LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT','RUSTC','RUSTFLAGS','RUSTDOCFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','RUSTC_BOOTSTRAP'}}
        t=a.rust_toolchain
        need(t.resolve(strict=True)==t and t.name=='1.95.0-aarch64-unknown-linux-gnu','Actual fixed Rust toolchain')
        env.update(PATH=str(t/'bin')+':/usr/bin:/bin',LD_LIBRARY_PATH=str(t/'lib'),RUSTC=str(t/'bin/rustc'),
          CARGO_HOME=str(a.cargo_home.resolve(strict=True)),CARGO_NET_OFFLINE='true',
          CARGO_BUILD_JOBS='4',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',CARGO_PROFILE_TEST_DEBUG='0',
          CARGO_TARGET_DIR=str(out/'target'),TMPDIR=str(out/'tmp'),PYTHONPATH=str(root),PYTHONDONTWRITEBYTECODE='1',
          GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_NO_REPLACE_OBJECTS='1',GIT_TERMINAL_PROMPT='0',LANG='C',LC_ALL='C')
        for n in ('cargo','rustc','rustfmt','cargo-fmt','cargo-clippy','clippy-driver'):fixed(t/'bin'/n)
        for n in ('nm','cc','ar','ld'):fixed(Path(shutil.which(n,path=env['PATH'])).resolve(strict=True))
        cargo=t/'bin/cargo'
        version,_,_=command('actual-rustc-version',[t/'bin/rustc','-vV'],root,env,30)
        need(b'release: 1.95.0\n'in version and b'host: aarch64-unknown-linux-gnu\n'in version,'Actual Rust version/host')
        for name,arg,value in (('head','HEAD',a.expected_head),('tree','HEAD^{tree}',a.expected_tree)):
            data,_,_=command('private-'+name,['git','--no-replace-objects','rev-parse',arg],root,env,30)
            need(data.decode().strip()==value,'Private source Git identity')
        status,_,_=command('actual-committed-status',['git','--no-replace-objects','status','--porcelain=v1','-z','--untracked-files=all'],root,env,30)
        need(status==b'','Clean actual committed source required')
        tree_rows,_,_=command('complete-committed-tree',['git','--no-replace-objects','ls-tree','-r','-z','--full-tree','HEAD'],root,env,30)
        committed=committed_sources(root,before,tree_rows)
        result['committed_source_proof']=save(out/'committed-source.json',committed)
        result['actual_source_head']=a.expected_head;result['actual_source_tree']=a.expected_tree
        command('original-dev-preflight' ,['bash','scripts/project-preflight.sh','--dev'],root,env,120)
        command('original-cargo-format',[cargo,'fmt','--package','trnm-pon-node','--package','trnm-sqlite-io-boundary','--','--check'],root/'trillionnium',env)
        member,_,_=command('original-archive-member',['ar','p',archive_path,'grouped_shard_reservation_aarch64.o'],root,env,30)
        need(identity(member)==producer.PINS['grouped_shard_reservation_aarch64.o'],'Actual archived member identity')
        result['actual_machine']=producer.machine(member,SYMBOL)
        expected_c={'status':'PASS','ordinary_cases':773,'common_shape_cases':9,
                    'original_direct_abi_cases':5,'additional_abi_cases':18,'total_cases':805,
                    'input_bytes':72,'output_bytes':32,'original_node_methods_executed':False}
        c_runs=[]
        for optimization in ('O0','O2'):
            executable=out/('native-abi-'+optimization)
            command('native-c-build-'+optimization,['cc','-std=c11','-'+optimization,'-Wall','-Wextra','-Werror',
                    root/(HERE+'abi_client.c'),archive_path,'-o',executable],root,env,120)
            binary,pin=read(executable)
            need(binary[:7]==b'\x7fELF\x02\x01\x01'and struct.unpack_from('<H',binary,18)[0]==183,
                 'Actual native AArch64 ABI executable')
            result['native_c_abi_execution_attempted']=True;result['native_c_abi_executed']=None
            stdout,stderr,_=command('native-c-execute-'+optimization,[executable],root,env,120)
            need(not stderr and json.loads(stdout)==expected_c and read(executable)[1]==pin,
                 'All original and additional real ARM ABI cases')
            c_runs.append({'optimization':optimization,'counts':json.loads(stdout),'binary':{'path':str(executable),**pin}})
        result['native_c_abi_executed']=True;result['native_c_abi_runs']=c_runs
        runs=[]
        for selected in (False,True):
            label='selected-hia'if selected else'original-rust';ce=dict(env)
            if selected:ce[PROFILE]='aarch64-direct'
            args=[cargo,'test','--locked','--offline','--package','trnm-pon-node','--lib']
            if selected:args+=['--features',FEATURE]
            args+=['--no-run','--message-format=json']
            data,_,_=command(label+'-build',args,root/'trillionnium',ce)
            records=[json.loads(line)for line in data.splitlines()if line]
            candidates=[r for r in records if r.get('reason')=='compiler-artifact'and r.get('executable')
                and r.get('target',{}).get('name')=='trnm_pon_node'and r.get('profile',{}).get('test')is True]
            need(len(candidates)==1 and any(r.get('reason')=='build-finished'and r.get('success')is True for r in records),'Exactly one actual Node test executable')
            exe=Path(candidates[0]['executable']);need(exe.resolve(strict=True)==exe and exe.is_relative_to(out/'target'),'Owned actual compiled test binary')
            node_binary,executable_before=read(exe)
            need(len(node_binary)>=20 and node_binary[:7]==b'\x7fELF\x02\x01\x01'
                 and struct.unpack_from('<H',node_binary,18)[0]==183,
                 'Actual native AArch64 Node test executable')
            listing,_,_=command(label+'-list',[exe,'--list'],root/'trillionnium',ce,30)
            ids=[line[:-6]for line in listing.decode().splitlines()if line.endswith(': test')]
            need(len(ids)==len(set(ids)),'Duplicate real test identifier')
            expected=ORIGINAL+DIFFERENTIAL if selected else ORIGINAL
            resolved={}
            for method in expected:
                matches=[i for i in ids if i.endswith('::'+method)]
                need(len(matches)==1,'Original exact test method not reachable: '+method);resolved[method]=matches[0]
            if not selected:need(not any(i.endswith('::'+n)for i in ids for n in DIFFERENTIAL),'Native differential should require explicit feature')
            nm,_,_=command(label+'-global-symbols',['nm','-g','--defined-only',exe],root,ce,30)
            symbols=[line.split()[-1]for line in nm.decode().splitlines()if line.split()]
            need(symbols.count(SYMBOL)==(1 if selected else 0),'Actual native selection/linking differs')
            for i,method in enumerate(expected):
                if selected:
                    result['native_execution_attempted']=True
                    if result['native_runtime_executed'] is False:result['native_runtime_executed']=None
                text,err,_=command(label+'-method-'+str(i),[exe,'--exact',resolved[method],'--nocapture','--test-threads=1'],root/'trillionnium',ce)
                need(b'running 1 test\n'in text and b'test result: ok. 1 passed; 0 failed; 0 ignored;'in text,'Exact one original method did not pass')
                need(read(exe)[1]==executable_before,'Actual method executable changed')
                if selected and method in DIFFERENTIAL:result['native_runtime_executed']=True
            actual_binary=read(exe)[0]
            need(identity(actual_binary)=={k:executable_before[k]for k in ('bytes','sha256')},'Original Node binary retention identity')
            retained_binary=save(out/('actual-node-'+label+'.elf'),actual_binary,0o755)
            runs.append({'profile':label,'methods':resolved,'count':len(expected),'actual_test_inventory_count':len(ids),
                         'binary':{'path':str(exe),**executable_before},'retained_binary':retained_binary,'actual_hia_symbol_present':selected})
        result['native_runtime_executed']=True;result['original_and_selected_methods']=runs
        ce=dict(env);ce[PROFILE]='aarch64-direct'
        command('selected-strict-clippy',[cargo,'clippy','--locked','--offline','--package','trnm-pon-node','--lib','--tests','--features',FEATURE,'--','-D','warnings'],root/'trillionnium',ce)
        for label,feature,profile,message in (
          ('feature-without-profile',True,None,b'explicit selfhost grouped-shard-reservation profile required'),
          ('profile-without-feature',False,'aarch64-direct',b'grouped-shard-reservation profile requested without explicit feature'),
          ('unknown-profile',True,'not-a-profile',b'explicit selfhost grouped-shard-reservation profile required')):
            ne=dict(env)
            if profile is not None:ne[PROFILE]=profile
            argv=[cargo,'check','--locked','--offline','--package','trnm-sqlite-io-boundary','--lib']
            if feature:argv+=['--features',FEATURE]
            _,err,code=command('negative-'+label,argv,root/'trillionnium',ne,success=False)
            need(code!=0 and message in err,'Exact original selection guard did not reject: '+label)
        result['actual_selection_negative_cases']=3
        command('final-original-dev-preflight',['bash','scripts/project-preflight.sh','--dev'],root,env,120)
        result['status']='PASS_NATIVE_AARCH64_GROUPED_METHODS_ABI_AND_STRICT_BUILD_CHECKS'
    except BaseException:result['error']=traceback.format_exc()
    finally:
        try:
            if before is not None:
                after=inventory(root);ga=git_metadata(root)
                result['complete_source_after']=save(out/'source-after.json',after)
                result['complete_nonobject_git_after']=save(out/'git-after.json',ga)
                need(after==before and ga==gb,'Whole committed source/nonobject Git interval changed')
                result['source_files']=len(before);result['complete_source_full9_unchanged']=True
                result['complete_nonobject_git_full9_unchanged']=True
            need(all(read(Path(path))[1]==row for path,row in watched.items()),'Complete external input/tool interval changed')
            result['external_inputs_unchanged']=True;result['external_inputs']=save(out/'external-inputs.json',watched)
        except BaseException:result['status']='FAIL_PRESERVED';result['interval_error']=traceback.format_exc()
        result.update(commands=commands,seconds=time.monotonic()-start)
        pin=save(out/'result.json',result)
        print(json.dumps({'status':result['status'],'result':pin}),flush=True)
    return 0 if result['status'].startswith('PASS_')else 1
if __name__=='__main__':raise SystemExit(main())
