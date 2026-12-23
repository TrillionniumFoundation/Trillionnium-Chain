"""Prepare the existing locked Cargo cache; no build or test is invoked."""
from pathlib import Path
import gzip,hashlib,importlib.util,json,os,re,subprocess,sys,time,tomllib,traceback
ROOT=Path('/home/qian-qi/chain-audit-0fcd639f67e3-20261223')
PARENT=Path('/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223')
OUT=PARENT/'dependency-cache-restore-v1'
HEAD='a5c88c2d22a23b5a613ad8369684fb3bd09b8362'
FROZEN='hia/platform/node_init_cleanup_v1'
OUT.mkdir(mode=0o700,exist_ok=False)
sys.dont_write_bytecode=True
def require(ok,message):
    if not ok: raise ValueError(message)
def identity(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def file_id(p):
    require(p.is_file() and p.resolve()==p,'Missing or linked input: '+str(p))
    return identity(p.read_bytes())
def save(name,value):
    with (OUT/name).open('x') as f: json.dump(value,f,indent=2,sort_keys=True);f.write('\n')
def compress(name,value):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
    with (OUT/name).open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(raw)
    return file_id(OUT/name)
settings=json.loads((PARENT/'final-native-settings.json').read_bytes())
common_keys={'home','cargo_home','rust_bin','hia_compiler','hia_toolchain_root'}
common_settings={k:settings[k] for k in common_keys}
publication=json.loads((PARENT/'final-source-manifest.json').read_bytes())
require(len(publication['files'])==23,'Expected 23 final candidate sources')
workspace=tomllib.loads((ROOT/'trillionnium/Cargo.toml').read_text())
members=workspace['workspace']['members']
require(len(members)==29 and len(set(members))==29 and all('*' not in m for m in members),'Expected 29 exact workspace members')
manifests=['trillionnium/'+m+'/Cargo.toml' for m in members]
paths=sorted(set(manifests+['trillionnium/Cargo.toml','trillionnium/Cargo.lock']
    +[r['path'] for r in publication['files']]
    +[FROZEN+'/'+n for n in ('qualification_common.py','node_init_elf.py','store_original.py')]))
def sources():return {p:file_id(ROOT/p) for p in paths}
before=sources()
for row in publication['files']:
    require(before[row['path']]=={'bytes':row['bytes'],'sha256':row['sha256']},'Final source differs: '+row['path'])
require(before[FROZEN+'/qualification_common.py']['sha256']=='b32327fbcdad324453fdbaea73dd2b3a27c1582b7402ba2f0386dbbf0e0c060f','Frozen environment changed')
sys.path.insert(0,str(ROOT/FROZEN))
spec=importlib.util.spec_from_file_location('_cache_restore_common',ROOT/FROZEN/'qualification_common.py')
common=importlib.util.module_from_spec(spec);spec.loader.exec_module(common)
env=common.environment(common_settings,OUT,'default')
Path(env['TMPDIR']).mkdir(parents=True)
def git_snapshot(label):
    def git(*args):
        return subprocess.check_output(['/usr/bin/git','--no-optional-locks','--no-replace-objects',*args],cwd=ROOT,env=env,timeout=60)
    head=git('rev-parse','--verify','HEAD').decode().strip()
    index=git('ls-files','--stage','-z');status=git('status','--porcelain=v1','--untracked-files=no')
    cached=git('diff','--cached','--name-only','HEAD','--')
    require(head==HEAD and not status and not cached,'Fixed clean committed source required')
    (OUT/(label+'.index.raw')).write_bytes(index)
    return {'head':head,'index':identity(index),'tracked_status':identity(status)}
git_before=git_snapshot('before')
cargo_home=Path(settings['cargo_home'])
config_paths={cargo_home/'config',cargo_home/'config.toml'}
for base in (ROOT,*ROOT.parents,ROOT/'trillionnium'):
    config_paths.update((base/'.cargo/config',base/'.cargo/config.toml'))
def configs():
    return {str(p):file_id(p) if p.exists() else None for p in sorted(config_paths)}
config_before=configs()
input_paths=[PARENT/'final-native-settings.json',PARENT/'final-source-manifest.json']
inputs_before={str(p):file_id(p) for p in input_paths}
tools=[Path(settings['rust_bin'])/n for n in ('cargo','rustc')]
tools_before={str(p):file_id(p) for p in tools}
save('source.before.json',{'git':git_before,'files':before,'package_manifest_count':29,
    'workspace_manifest_separate':True,'candidate_source_count':23,'configs':config_before,
    'external_inputs':inputs_before,'tools':tools_before})
commands=common.Commands(ROOT,OUT)
results=[];summary={'schema':'locked-cargo-cache-preparation-v1','status':'FAIL','head':HEAD,
    'commands':commands.records,'builds_executed':False,'tests_executed':False,
    'research_executed':False,'registry_configuration_intentionally_changed':False}
def check_sources(label):
    current=sources();g=git_snapshot(label);c=configs()
    require(current==before,'Source or lock changed')
    require(g==git_before,'Git HEAD/index changed')
    require(c==config_before,'Cargo registry configuration changed')
    require({str(p):file_id(p) for p in input_paths}==inputs_before,'Input receipts changed')
    require({str(p):file_id(p) for p in tools}==tools_before,'Cargo/Rust tool changed')
    return {'sources':current,'git':g,'configs':c,'source_unchanged':True,'lock_unchanged':True}
def archive_inventory():
    base=cargo_home/'registry/cache'
    return {str(p.relative_to(cargo_home)):file_id(p) for p in sorted(base.glob('*/*.crate'))}
def source_inventory():
    result={}
    base=cargo_home/'registry/src'
    if not base.exists():return result
    for registry in sorted(base.iterdir()):
        if not registry.is_dir() or registry.is_symlink():continue
        for package in sorted(registry.iterdir()):
            if not package.is_dir() or package.is_symlink():continue
            files={}
            for p in sorted(package.rglob('*')):
                rel=p.relative_to(package).as_posix()
                if p.is_symlink():files[rel]={'symlink':os.readlink(p)}
                elif p.is_file():files[rel]=file_id(p)
            encoded=json.dumps(files,sort_keys=True,separators=(',',':')).encode()
            result[str(package.relative_to(cargo_home))]={'tree_sha256':hashlib.sha256(encoded).hexdigest(),
                'file_count':len(files),'files':files}
    return result
def changes(old,new):
    return {'added':{p:new[p] for p in sorted(new.keys()-old.keys())},
        'removed':{p:old[p] for p in sorted(old.keys()-new.keys())},
        'changed':{p:{'before':old[p],'after':new[p]} for p in sorted(old.keys()&new.keys()) if old[p]!=new[p]}}
archives_before=registry_before=None
try:
    commands.run('preflight',['/usr/bin/bash','scripts/project-preflight.sh'],env,timeout=120)
    check_sources('after-preflight')
    cargo=Path(settings['rust_bin'])/'cargo'
    version=commands.run('cargo-version',[cargo,'--version','--verbose'],env,timeout=60)
    require(version.splitlines()[0].startswith(b'cargo 1.95.0 '),'Rust 1.95 Cargo required')
    archives_before=archive_inventory();registry_before=source_inventory()
    save('cache-archives.before.json',archives_before)
    compress('registry-source-files.before.json.gz',registry_before)
    print(json.dumps({'phase':'cache-before','archives':len(archives_before),'source_packages':len(registry_before)}),flush=True)
    fetch_env=dict(env,CARGO_NET_OFFLINE='false')
    commands.run('cargo-fetch-locked',[cargo,'fetch','--locked','--manifest-path',ROOT/'trillionnium/Cargo.toml'],fetch_env,timeout=1800)
    check_sources('after-fetch')
    for mode in ('default','selected'):
        mode_env=common.environment(common_settings,OUT,mode)
        Path(mode_env['TMPDIR']).mkdir(parents=True,exist_ok=True)
        argv=common.cargo_argv(ROOT,settings['rust_bin'],mode,'metadata')
        raw=commands.run(mode+'-offline-metadata',argv,mode_env,timeout=1800)
        data=json.loads(raw);contract=common.metadata_contract(ROOT,data,mode)
        require(len(data['workspace_members'])==29,'Metadata workspace member count differs')
        results.append({'mode':mode,'argv':argv,'workspace_members':29,'resolved_packages':len(data['packages']),
            'node_features':contract['features'],'boundary_features':contract['boundary_features'],
            'offline':mode_env['CARGO_NET_OFFLINE']=='true','status':'PASS'})
        check_sources('after-'+mode+'-metadata')
        print(json.dumps(results[-1]),flush=True)
    commands.reread();summary['status']='PASS'
except BaseException as error:
    summary['error']={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
finally:
    summary['offline_metadata']=results
    try:
        after=check_sources('after')
        save('source.after.json',after)
        if archives_before is not None:
            archives_after=archive_inventory();registry_after=source_inventory()
            save('cache-archives.after.json',archives_after)
            compress('registry-source-files.after.json.gz',registry_after)
            archive_delta=changes(archives_before,archives_after)
            package_summaries=lambda rows:{p:{k:v for k,v in row.items() if k!='files'} for p,row in rows.items()}
            package_delta=changes(package_summaries(registry_before),package_summaries(registry_after))
            lock=tomllib.loads((ROOT/'trillionnium/Cargo.lock').read_text())
            checksums={}
            for row in lock['package']:
                if row.get('source','').startswith('registry+'):
                    checksums.setdefault(row['name']+'-'+row['version']+'.crate',[]).append({
                        'name':row['name'],'version':row['version'],'source':row['source'],'checksum':row.get('checksum')})
            bindings=[]
            observed={**archive_delta['added'],**{p:v['after'] for p,v in archive_delta['changed'].items()}}
            for p,pin in observed.items():
                candidates=checksums.get(Path(p).name,[])
                bindings.append({'cache_path':p,**pin,'lock_candidates':candidates,
                    'matches_current_lock_checksum':any(c['checksum']==pin['sha256'] for c in candidates)})
            save('cache-changes.json',{'archive_changes':archive_delta,'source_package_changes':package_delta,
                'new_or_changed_archive_lock_bindings':bindings,
                'attribution':'Observed existing shared cache interval; download transcript retained separately.'})
            summary['cache_changes']={'archives_added':len(archive_delta['added']),
                'archives_changed':len(archive_delta['changed']),'archives_removed':len(archive_delta['removed']),
                'source_packages_added':len(package_delta['added']),'source_packages_changed':len(package_delta['changed']),
                'source_packages_removed':len(package_delta['removed']),
                'new_or_changed_archives_matching_lock':sum(r['matches_current_lock_checksum'] for r in bindings)}
        summary.update(source_unchanged=True,lock_unchanged=True,git_unchanged=True,cargo_configs_unchanged=True)
    except BaseException as error:
        summary['status']='FAIL';summary['finalization_error']={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
    summary['ready_for_controller_v2']=summary['status']=='PASS' and len(results)==2
    save('summary.json',summary)
    print(json.dumps({k:summary.get(k) for k in ('status','ready_for_controller_v2','cache_changes','source_unchanged','lock_unchanged','git_unchanged','cargo_configs_unchanged','error','finalization_error')}),flush=True)
sys.exit(0 if summary['ready_for_controller_v2'] else 1)
