"""Original tool/cache preparation and complete current ARM evidence sealing."""
from __future__ import annotations
import base64, gzip, hashlib, io, json, os, platform, shutil, stat, subprocess, sys, tarfile, urllib.request
from pathlib import Path
if not __debug__ or os.environ.get('PYTHONOPTIMIZE'):
    raise RuntimeError('Optimized Python is forbidden')
sys.dont_write_bytecode = True
from host import HERE, MOUNT, Commands, canonical, clean_environment, encoded, ident, need, physical, put, read, unique
from bundle import file_observation, identity_fields
TARGET='aarch64-unknown-linux-gnu'
RUST=Path('/opt/trnm/rustup/toolchains/1.95.0-'+TARGET)
COMPILER=Path('/opt/trnm/hepta-62649')
PIN='62649f3b05e84ef1309837de52958ca6df8fb923'
TREE='189b18b3532ac745743e4deed2d560ec10250f27'
RUST_COMMIT='59807616e1fa2540724bfbac14d7976d7e4a3860'

def tools():
 need(platform.system()=='Linux' and platform.machine()=='aarch64','actual native ARM tools required')
 config=json.loads(read(HERE/'route-config.json')[0],object_pairs_hook=unique)
 temporary=Path('/opt/trnm-tool-setup');temporary.mkdir(mode=0o700)
 evidence=temporary/'evidence';evidence.mkdir();commands=Commands(evidence)
 commands.run('hepta-init',['git','init','--quiet',COMPILER])
 commands.run('hepta-origin',['git','remote','add','origin','https://github.com/TrillionniumFoundation/Hepta.git'],cwd=COMPILER)
 commands.run('hepta-fetch',['git','-c','protocol.version=2','fetch','--no-tags','--depth=1','origin',PIN],cwd=COMPILER,timeout=900)
 commands.run('hepta-checkout',['git','checkout','--detach',PIN],cwd=COMPILER,timeout=180)
 need(commands.run('hepta-head',['git','rev-parse','HEAD'],cwd=COMPILER).decode().strip()==PIN,'exact Hepta commit')
 need(commands.run('hepta-tree',['git','rev-parse','HEAD^{tree}'],cwd=COMPILER).decode().strip()==TREE,'exact Hepta tree')
 need(not commands.run('hepta-clean',['git','status','--porcelain','--untracked-files=no'],cwd=COMPILER),'Hepta source changed')
 archives={}
 for name,row in config['rust_archives'].items():
  need(row['url'].startswith('https://static.rust-lang.org/dist/2026-04-16/') and row['url'].endswith('-'+TARGET+'.tar.xz'),'fixed public Rust URL')
  archive=temporary/(name+'.tar.xz');digest=hashlib.sha256();count=0
  with urllib.request.urlopen(row['url'],timeout=90) as response,archive.open('xb') as output:
   while True:
    block=response.read(1<<20)
    if not block: break
    output.write(block);digest.update(block);count+=len(block)
  need(digest.hexdigest()==row['sha256'],'complete Rust archive checksum: '+name)
  extracted=temporary/(name+'-extract');extracted.mkdir()
  with tarfile.open(archive,'r:xz') as tar: tar.extractall(extracted,filter='data')
  members=list(extracted.iterdir());need(len(members)==1 and members[0].is_dir(),'one upstream installer directory')
  commands.run('install-'+name,['/bin/sh',members[0]/'install.sh','--prefix='+str(RUST),'--disable-ldconfig'],timeout=300)
  archives[name]={'url':row['url'],'bytes':count,'sha256':digest.hexdigest()}
  # Only these newly-created, already-installed download/extraction directories
  # are disposable; no old toolchain, shared cache or evidence is touched.
  archive.unlink();shutil.rmtree(extracted)
 verbose=commands.run('rustc-actual-version',[RUST/'bin/rustc','-vV'],timeout=30).decode()
 need('release: 1.95.0\n' in verbose and 'commit-hash: '+RUST_COMMIT+'\n' in verbose
      and 'host: '+TARGET+'\n' in verbose and 'LLVM version: 22.1.2\n' in verbose,'actual pinned ARM Rust toolchain')
 cargo=commands.run('cargo-actual-version',[RUST/'bin/cargo','-vV'],timeout=30).decode()
 need(cargo.startswith('cargo 1.95.0 '),'actual pinned Cargo 1.95.0')
 packed=read(HERE/'fixtures-v1.json.gz')[0]
 need(ident(packed)==config['fixtures'],'frozen original fixture payload')
 with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream:
  raw=stream.read(65537);need(len(raw)<=65536 and not stream.read(1),'bounded fixture payload')
 fixture=json.loads(raw,object_pairs_hook=unique)
 expected={'platform.o':{'bytes':23496,'sha256':'297812e7c7e3f46f8757164a66d67bd3934753cfbb1c0e0ef6d6510e7d021c77'},
           'journal.bin':{'bytes':20480,'sha256':'a6067e5a2165f8cc3ec4540861a7338b1ff631fef9ec7ab097e3b4faa6fa9d28'}}
 need(set(fixture['files'])==set(expected),'exact two fixtures')
 for name,pin in expected.items():
  row=fixture['files'][name];raw=base64.b64decode(row['base64'],validate=True)
  need(ident(raw)==pin and {k:row[k] for k in ('bytes','sha256')}==pin and row['mode']==0o600,'exact original fixture')
  put(Path('/opt/trnm/task-inputs')/name,raw,0o600)
 versions={}
 for name,args in {'cc':['cc','--version'],'c++':['c++','--version'],'ar':['ar','--version'],
                   'objcopy':['objcopy','--version'],'python':['python3','--version'],'git':['git','--version']}.items():
  versions[name]=commands.run('native-system-tool-'+name,args,timeout=30).decode(errors='replace')
 put(HERE/'tool-setup-result.json',encoded({'status':'PASS_ACTUAL_NEW_ARM_TOOLS_AND_EXACT_ORIGINAL_FIXTURES',
  'new_environment_not_old_686b':True,'hepta_commit':PIN,'hepta_tree':TREE,'rustc':verbose,'cargo':cargo,
  'rust_archives':archives,'fixtures':expected,'native_system_tools':versions,'native_qualification_run':False}))


def cache():
 mount=Path(MOUNT);source=mount/'final-source-r1/source';out=mount/'evidence/offline-cache-r1';out.mkdir()
 environment=clean_cache_environment(mount);os.environ.clear();os.environ.update(environment)
 sys.path[:0]=[str(source),str(COMPILER)]
 from hia.platform.worker_proc_arm_source_v1 import publish as original
 from hia.platform.worker_collector_aarch64_v1 import original as references
 from hia.platform.worker_task_lock_aarch64_v1 import contract
 before=original.materialized_sources(source)
 platform_raw=read(Path('/opt/trnm/task-inputs/platform.o'))[0]
 journal_raw=read(Path('/opt/trnm/task-inputs/journal.bin'))[0]
 holes=contract.image_holes(platform_raw)
 need([list(row) for row in holes]==[[680,16384,0],[17064,4096,16384]],'exact original fixture section binding')
 need(b''.join(platform_raw[start:start+size] for start,size,offset in holes)==journal_raw,'complete original embedded journal')
 contract.lock_image(journal_raw)
 private=Path('/opt/trnm-cache-preparation');private.mkdir(mode=0o700)
 view=private/'original-reference-view';report=references.prepare_view(view)
 need(report['status']=='PASS' and not report['compiled'] and not report['executed'],'original immutable reference view')
 put(out/'original-view.json',encoded(report));commands=Commands(out);commands.environment=dict(os.environ)
 dependencies=private/'dependencies'
 script='''from pathlib import Path
import json,hashlib,sys
from hia.platform.worker_journal_next_task import original as graph
p=Path(sys.argv[1]);(p/'src').mkdir(parents=True)
lock=graph.projected_lock()
for n,b in [('Cargo.toml',graph.MANIFEST.encode()),('Cargo.lock',lock),('src/lib.rs',b'#![forbid(unsafe_code)]\\n')]:
 with (p/n).open('xb') as f:f.write(b)
print(json.dumps({'lock_bytes':len(lock),'lock_sha256':hashlib.sha256(lock).hexdigest(),'complete_original_lock_sha256':graph.LOCK_SHA256},sort_keys=True))
'''
 commands.run('original-projected-cache-inputs',[sys.executable,'-B','-c',script,dependencies],cwd=view,timeout=180)
 lock=read(dependencies/'Cargo.lock')[0]
 env=dict(os.environ,CARGO_NET_OFFLINE='false')
 commands.run('original-locked-cache-fetch',[RUST/'bin/cargo','fetch','--locked','--target',TARGET,
              '--manifest-path',dependencies/'Cargo.toml'],cwd=view,timeout=180,env=env)
 metadata=commands.run('original-locked-offline-metadata',[RUST/'bin/cargo','metadata','--offline','--locked',
              '--format-version=1','--filter-platform',TARGET,'--manifest-path',dependencies/'Cargo.toml'],cwd=view,timeout=60)
 put(out/'original-metadata.json',metadata)
 check='from hia.platform.worker_journal_next_task import original as graph;from pathlib import Path;import sys;graph.check_metadata(Path(sys.argv[1]).read_bytes())'
 commands.run('original-metadata-guard',[sys.executable,'-B','-c',check,out/'original-metadata.json'],cwd=view,timeout=60)
 need(read(dependencies/'Cargo.lock')[0]==lock and original.materialized_sources(source)==before,'cache preparation changed exact source')
 put(out/'result.json',encoded({'status':'PASS_ORIGINAL_REFERENCE_OFFLINE_CACHE_PREPARED','source_files':len(before),
   'lock':ident(lock),'metadata':ident(metadata),'original_fixture_guards':True,'native_qualification_run':False,
   'source_unchanged':True,'commands':commands.rows}))


def clean_cache_environment(mount):
 env=clean_environment()
 env.update(PATH=str(RUST/'bin')+':/usr/local/bin:/usr/bin:/bin',PYTHONPATH=str(COMPILER),
            CARGO_HOME=str(mount/'cargo-home-r2'),CARGO_NET_OFFLINE='true',CARGO_BUILD_JOBS='2',CARGO_INCREMENTAL='0')
 return env


def regular_pin(path):
 before=path.lstat();need(stat.S_ISREG(before.st_mode),'regular evidence required')
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW);digest=hashlib.sha256();count=0
 try:
  need(physical(os.fstat(fd))==physical(before),'evidence replaced before read')
  with os.fdopen(fd,'rb',closefd=False) as stream:
   for block in iter(lambda:stream.read(1<<20),b''): digest.update(block);count+=len(block)
  need(physical(os.fstat(fd))==physical(before) and physical(path.lstat())==physical(before),'evidence changed while read')
 finally: os.close(fd)
 return {'bytes':count,'sha256':digest.hexdigest(),'mode':stat.S_IMODE(before.st_mode),'physical':list(physical(before))}


def seal():
 mount=Path(MOUNT);files={};nodes={};paths={}
 selected=[mount/'arm9-output-r1',mount/'evidence',mount/'final-source-r1/source-manifest.json',
           mount/'final-source-r1/physical-source-manifest.json', mount/'final-source-r1/origin']
 def observe(path):
  name=path.relative_to(mount).as_posix();s=path.lstat()
  if stat.S_ISREG(s.st_mode): files[name]=regular_pin(path);paths[name]=path
  elif stat.S_ISDIR(s.st_mode):
   nodes[name]={'kind':'directory','mode':stat.S_IMODE(s.st_mode)}
   for child in sorted(path.iterdir()): observe(child)
  else:
   row={'kind':'symlink' if stat.S_ISLNK(s.st_mode) else 'special','mode':stat.S_IMODE(s.st_mode),
        'file_type':stat.S_IFMT(s.st_mode),'physical':list(physical(s))}
   if stat.S_ISLNK(s.st_mode): row['target']=os.readlink(path)
   else: row['device']=s.st_rdev
   nodes[name]=row
 for path in selected:
  if path.exists() or path.is_symlink(): observe(path)
 tools_path=HERE/'tool-setup-result.json'
 if tools_path.exists(): files['tool-setup-result.json']=regular_pin(tools_path);paths['tool-setup-result.json']=tools_path
 inventory={'schema':'trnm.worker-arm9-public577-complete-native-evidence.v1','files':files,'nodes':nodes,
            'all_regular_file_bytes_retained':True,'nonregular_nodes_recorded_without_opening':True,
            'original_local_git_config_copied':True,'secret_credential_files_copied':False}
 raw=encoded(inventory)
 with gzip.GzipFile(fileobj=sys.stdout.buffer,mode='wb',filename='',mtime=0) as zipped:
  with tarfile.open(fileobj=zipped,mode='w|') as tar:
   item=tarfile.TarInfo('inventory.json');item.size,item.mode,item.mtime=len(raw),0o644,0
   tar.addfile(item,io.BytesIO(raw))
   for name,pin in sorted(files.items()):
    path=paths[name];before=path.lstat()
    need(list(physical(before))==pin['physical'],'sealed evidence owner changed')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
     need(physical(os.fstat(fd))==physical(before),'sealed evidence path replaced')
     item=tarfile.TarInfo(name);item.size,item.mode,item.mtime=pin['bytes'],pin['mode'],0
     with os.fdopen(fd,'rb',closefd=False) as stream: tar.addfile(item,stream)
     need(physical(os.fstat(fd))==physical(before) and physical(path.lstat())==physical(before),'evidence changed while sealing')
    finally: os.close(fd)
    need(regular_pin(path)==pin,'complete sealed evidence content changed')
   for name,row in nodes.items():
    path=mount/name;s=path.lstat()
    if row['kind']=='directory': need(stat.S_ISDIR(s.st_mode) and stat.S_IMODE(s.st_mode)==row['mode'],'evidence directory changed')
    else:
     need(list(physical(s))==row['physical'],'evidence special node changed')
     if row['kind']=='symlink': need(os.readlink(path)==row['target'],'evidence link changed')


def verify_seal(archive, *, expected_configuration):
    """Read the entire held archive; preserve every native absolute reference."""
    from driver import SCHEMA, SUCCESS, INNER_SCHEMA, INNER_STATUS, LABELS, REPORTS
    from bundle import check_manifest, content, PUBLISHER_PATH, PUBLISHER_PIN
    before = file_observation(archive)
    seen = set(); observed = {}; documents = {}; inventory = None
    driver_name = 'evidence/arm9-launch-r1/result.json'
    native_name = 'arm9-output-r1/result.json'
    owner_name = 'final-source-r1/origin/subreaper-result.json'
    wanted = {driver_name, native_name, owner_name, 'final-source-r1/source-manifest.json'}
    with os.fdopen(os.open(archive, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as compressed:
        need(list(physical(os.fstat(compressed.fileno()))) == before['physical'], 'sealed archive descriptor owner')
        with gzip.GzipFile(fileobj=compressed, mode='rb') as zipped:
            with tarfile.open(fileobj=zipped, mode='r|') as tar:
                for member in tar:
                    name = canonical(member.name)
                    need(member.isfile() and name not in seen, 'distinct complete regular evidence member')
                    seen.add(name); stream = tar.extractfile(member)
                    if inventory is None:
                        need(name == 'inventory.json' and member.size <= 64 << 20, 'first bounded complete inventory')
                        inventory = json.loads(stream.read(), object_pairs_hook=unique)
                        need(inventory['schema'] == 'trnm.worker-arm9-public577-complete-native-evidence.v1', 'explicit current seal schema')
                        continue
                    need(name in inventory['files'], 'unlisted complete evidence member')
                    row = inventory['files'][name]
                    need(member.size == row['bytes'] and member.mode == row['mode'], 'complete member extent/mode')
                    digest = hashlib.sha256(); count = 0; parts = []
                    retain = name in wanted or (name.startswith('arm9-output-r1/commands/') and name.endswith('/command.json'))
                    for block in iter(lambda: stream.read(1 << 20), b''):
                        count += len(block); digest.update(block)
                        if retain:
                            need(count <= (64 << 20 if name.endswith('source-manifest.json') else 4 << 20), 'bounded complete control JSON')
                            parts.append(block)
                    need(count == row['bytes'] and digest.hexdigest() == row['sha256'], 'whole evidence member bytes')
                    observed[name] = {key: row[key] for key in ('bytes', 'sha256', 'mode')}
                    if retain: documents[name] = b''.join(parts)
                need(inventory is not None and seen == set(inventory['files']) | {'inventory.json'}, 'whole evidence file roster')
            need(not tar.fileobj.buf.strip(b"\0"), "unexpected buffered sealed archive suffix")
            for padding in iter(lambda: zipped.read(1 << 20), b""):
                need(not padding.strip(b"\0"), "unexpected sealed archive suffix")
        need(not compressed.read(1), 'unexpected compressed suffix')
        need(list(physical(os.fstat(compressed.fileno()))) == before['physical'], 'archive descriptor interval')
    need(file_observation(archive) == before, 'whole archive physical/content interval')
    driver = json.loads(documents.get(driver_name, b'{}'), object_pairs_hook=unique)
    native_status = driver.get('status', 'NO_NATIVE_RESULT')
    result = {'schema': 'trnm.worker-arm9-public577-verified-complete-seal.v1',
              'status': 'PASS_COMPLETE_FILE_BYTES_AND_NONREGULAR_METADATA_SEAL',
              'runtime_root': MOUNT, 'archive': identity_fields(before), 'archive_physical': before['physical'],
              'regular_file_count': len(observed), 'nonregular_node_count': len(inventory['nodes']),
              'native_status': native_status, 'original_absolute_references_rewritten': False,
              'source_configuration': expected_configuration, 'installed': False}
    if native_status != SUCCESS:
        return result
    need(driver['schema'] == SCHEMA and driver['installed'] is False and driver['returncode'] == 0
         and driver['complete_source_interval_unchanged'] is True
         and driver['complete_git_interval_unchanged'] is True
         and driver['complete_compiler_interval_unchanged'] is True, 'complete successful actual external driver')
    manifest_raw = documents['final-source-r1/source-manifest.json']
    manifest = check_manifest(json.loads(manifest_raw, object_pairs_hook=unique))
    need(ident(manifest_raw) == expected_configuration['source_manifest'] == driver['source_manifest']
         and manifest['predecessor'] == expected_configuration['predecessor']
         and driver['predecessor']['path'] == MOUNT + '/' + owner_name
         and identity_fields(driver['predecessor']) == ident(documents[owner_name]) == manifest['predecessor'],
         'actual source capsule and Subreaper predecessor binding')
    need(identity_fields(manifest['physical_sources'][PUBLISHER_PATH]) == PUBLISHER_PIN, 'unchanged actual ARM producer source')
    native_raw = documents[native_name]; native = json.loads(native_raw, object_pairs_hook=unique)
    need(native['schema'] == INNER_SCHEMA and native['status'] == INNER_STATUS
         and native['installed'] is False and native['carrier_count'] == 9 and native['file_count'] == 30
         and len(native['files']) == 30 and len(native['commands']) == 22
         and driver['actual_native_result']['path'] == MOUNT + '/' + native_name
         and identity_fields(driver['actual_native_result']) == ident(native_raw), 'original current ARM native result')
    need(driver['source_root'] == MOUNT + '/final-source-r1/source'
         and driver['output_root'] == MOUNT + '/arm9-output-r1'
         and driver['head'] == expected_configuration['source_head']
         and driver['tree'] == expected_configuration['source_tree'], 'fixed native root and actual source Git identities')
    for stream in ('stdout', 'stderr'):
        need(identity_fields(observed['evidence/arm9-launch-r1/' + stream + '.raw']) == driver[stream], 'complete original outer native stream')
    for stem in ('source', 'git', 'compiler-source', 'compiler-git', 'rust-and-fixtures'):
        need(observed['evidence/arm9-launch-r1/' + stem + '-before.json']
             == observed['evidence/arm9-launch-r1/' + stem + '-after.json'], 'whole recorded source/tool/Git interval')
    need(identity_fields(observed['final-source-r1/physical-source-manifest.json']) == driver['physical_source_manifest']
         == identity_fields(observed['evidence/arm9-launch-r1/source-before.json']), 'complete newly materialized physical epoch')
    need([row['timeout_seconds'] for row in native['commands']] == [120, 120] + [1800] * 20
         and {row['name'] for row in native['commands']} == LABELS, 'all original native command budgets and identities')
    for command in native['commands']:
        folder = 'arm9-output-r1/commands/' + command['name']
        need(json.loads(documents[folder + '/command.json'], object_pairs_hook=unique) == command,
             'complete sealed original command record')
        need(command['returncode'] == 0 and command['timed_out'] is False
             and command['launch_error'] is None and command['cleanup_error'] is None, 'successful original command')
        for stream in ('stdout', 'stderr'):
            row = command[stream]; name = folder + '/' + stream + '.raw'
            need(row['path'] == MOUNT + '/' + name and observed.get(name) == content(row), 'original absolute stream and full bytes')
    need(set(native['native_reports']) == REPORTS and set(native['additional_native_reports']) == {'flush', 'snapshot'},
         'complete original nine plus two report roster')
    for row in (native['retained_publication'], *native['native_reports'].values(), *native['additional_native_reports'].values()):
        path = Path(row['path'])
        need(path.is_absolute() and path.is_relative_to(Path(MOUNT) / 'arm9-output-r1'), 'owned original native reference')
        name = path.relative_to(MOUNT).as_posix(); canonical(name)
        need(observed.get(name) == content(row), 'complete original retained/native reference bytes and mode')
    for name, pin in native['files'].items():
        actual = observed.get('arm9-output-r1/publication/' + canonical(name))
        need(actual is not None and identity_fields(actual) == pin and actual['mode'] == 0o644,
             'complete original staged thirty-file publication')
        need(identity_fields(driver['files'][name]) == pin, 'driver actual product identity')
    result.update(actual_driver_result={'path': MOUNT + '/' + driver_name, **ident(documents[driver_name])},
                  actual_native_result={'path': MOUNT + '/' + native_name, **ident(native_raw)},
                  predecessor=driver['predecessor'], source_file_count=driver['source_file_count'],
                  carrier_count=9, file_count=30, original_command_count=22,
                  original_current_reader_after_install_pending=True,
                  current_registry_native_qualification=False, whole_worker_qualified=False, production_activation=False)
    return result


if __name__ == '__main__':
    need(len(sys.argv) == 2 and sys.argv[1] in {'tools', 'cache', 'seal'}, 'one explicit preparation/transport phase')
    {'tools': tools, 'cache': cache, 'seal': seal}[sys.argv[1]]()
