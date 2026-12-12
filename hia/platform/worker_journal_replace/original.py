"""Fresh locked original replace<MessageIngressRecord>, with unchanged bodies."""
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import tomllib
from hia.tests.original_locked_graph import project_original_lock
from hia.tools.ml_dsa_original import check_environment
from hia.platform.worker_journal_next_task.dependency_profile import LOCKS, profile as dependency_profile, require_current_locks

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
ORIGINAL=ROOT/'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs'
ORIGINAL_SHA256='7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08'
MAIN_SHA256='479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d'
LOCK_SHA256=LOCKS['trillionnium/Cargo.lock']['sha256']
NAME='trnm-worker-journal-replace-original'
PACKAGES=('anyhow 1.0.103','getrandom 0.4.2','hex 0.4.3','rustix 1.1.6',
          'serde 1.0.230','serde_json 1.0.157','sha2 0.10.9')
# The retained historical whole-workspace observation selects sha2's asm feature.
# Historical metadata SHA256 b097317c3113aa9e930d57d1278e2f069f05bbc75f0afafbfbad71b0b46e8b11;
# command: cargo metadata --offline --locked --manifest-path
# trillionnium/Cargo.toml --format-version 1. The standalone fixture must
# explicitly select that same profile. Current fixture metadata is freshly
# checked below; this old metadata hash is provenance, not a new-graph result.
SHA2_ORIGIN={'workspace_metadata_sha256':'b097317c3113aa9e930d57d1278e2f069f05bbc75f0afafbfbad71b0b46e8b11',
             'features':['asm','default','sha2-asm','std'],
             'dependencies':['cfg-if 1.0.4','cpufeatures 0.2.17','digest 0.10.7','sha2-asm 0.6.4']}
FUNCTIONS=('parent','open_regular','try_lock','lock_for_io','check_named_file',
           'read_locked','read_raw','encode','replace','lock_snapshot','atomic_write')
MANIFEST='''[package]
name="trnm-worker-journal-replace-original"
version="0.0.0"
edition="2021"
publish=false
[workspace]
[dependencies]
anyhow="=1.0.103"
getrandom={version="=0.4.2",features=["sys_rng"]}
hex="=0.4.3"
rustix={version="=1.1.6",features=["fs","process","event","net","rand","time"]}
serde={version="=1.0.230",features=["derive","alloc"]}
serde_json="=1.0.157"
sha2={version="=0.10.9",features=["asm"]}
'''


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')


def require(value,message):
    if not value:
        raise ValueError(message)


def identity(path):
    raw=Path(path).read_bytes()
    return {'bytes':len(raw),'sha256':digest(raw)}


def fixture_source():
    original,main=ORIGINAL.read_bytes(),ORIGINAL.with_name('main.rs').read_bytes()
    require(digest(original)==ORIGINAL_SHA256 and digest(main)==MAIN_SHA256,
            'Exact original journal and typed declarations changed')
    driver=(HERE/'rust_reference.rs').read_bytes()
    patterns={name:(original,rb'(?ms)^(?:pub\(crate\) )?fn '+name.encode()+rb'(?:<[^\n]+>)?\(.*?^\}\n')
              for name in FUNCTIONS}
    patterns.update({name:(main,rb'(?ms)^#\[derive\(Debug, Clone, Serialize, Deserialize\)\]\npub\(crate\) struct '+name.encode()+rb' \{.*?^\}\n')
                     for name in ('MessageIngressRecord','LlmProvenanceRecord')})
    patterns.update({name:(original,rb'(?m)^pub\(crate\) const '+name.encode()+rb':.*?;\n')
                     for name in ('MAX_LOG_BYTES','MAX_LOG_RECORDS')})
    declarations={}
    for name,(source,pattern) in patterns.items():
        found=re.findall(pattern,source);marker=('include_original_'+name+'!();').encode()
        require(len(found)==1 and driver.count(marker)==1,'Ambiguous unchanged declaration: '+name)
        driver=driver.replace(marker,found[0]);declarations[name]={'bytes':len(found[0]),'sha256':digest(found[0])}
    require(b'include_original_' not in driver,'Incomplete original extraction')
    return driver,declarations


def compile_original(directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=False)
    guard=check_environment(ROOT,os.environ)
    current_profile=require_current_locks(ROOT)
    driver,declarations=fixture_source()
    project=directory/'project';(project/'src').mkdir(parents=True)
    (project/'src/main.rs').write_bytes(driver);(project/'Cargo.toml').write_text(MANIFEST)
    lock=project_original_lock((ROOT/'trillionnium/Cargo.lock').read_bytes(),LOCK_SHA256,NAME,PACKAGES,
                              inactive_edges=(('hashbrown 0.16.1','foldhash 0.2.0'),))
    (project/'Cargo.lock').write_bytes(lock)
    tools={name:Path(shutil.which(name)).resolve(strict=True) for name in ('rustc','cargo')}
    require(tools['rustc'].parent==tools['cargo'].parent,'Original compiler tool families differ')
    versions=subprocess.check_output([tools['rustc'],'--version','--verbose'],timeout=15)
    require(versions.startswith(b'rustc 1.95.0 ') and b'host: x86_64-unknown-linux-gnu\n' in versions,
            'Pinned original GNU Rust1.95 required')
    (directory/'rustc-version.raw').write_bytes(versions)
    tool_inputs={name:{'path':str(path),**identity(path)} for name,path in tools.items()}
    commands=[];metadata=None
    environment={**os.environ,'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_NET_OFFLINE':'true'}
    for label,argv in (
        ('metadata',[tools['cargo'],'metadata','--offline','--locked','--format-version=1','--manifest-path',project/'Cargo.toml']),
        ('build',[tools['cargo'],'rustc','--offline','--locked','--release','--manifest-path',project/'Cargo.toml','--','-Dwarnings'])):
        start=time.monotonic();completed=subprocess.run(argv,capture_output=True,timeout=120,env=environment)
        (directory/(label+'.stdout.raw')).write_bytes(completed.stdout)
        (directory/(label+'.stderr.raw')).write_bytes(completed.stderr)
        row={'argv':list(map(str,argv)),'exit_code':completed.returncode,'seconds':time.monotonic()-start,
             'timeout_seconds':120,'stdout_sha256':digest(completed.stdout),'stderr_sha256':digest(completed.stderr)}
        commands.append(row);save(directory/(label+'.command.json'),row)
        require(completed.returncode==0 and (project/'Cargo.lock').read_bytes()==lock,
                'Original locked compilation refused: '+completed.stderr.decode(errors='replace'))
        if label=='metadata':
            metadata=json.loads(completed.stdout)
            packages={row['id']:row for row in metadata['packages']}
            features={packages[row['id']]['name']:row['features'] for row in metadata['resolve']['nodes']}
            require(features['serde_json']==['default','std']
                    and features['serde']==['alloc','default','derive','serde_derive','std']
                    and features['sha2']==['asm','default','sha2-asm','std'], 'Original serializer/digest feature selection differs')
            locked={(row['name'],row['version']):row for row in tomllib.loads(lock.decode())['package']}
            require({(row['name'],row['version']) for row in metadata['packages']}==set(locked),
                    'Complete projected original package roster differs')
            for row in metadata['packages']:
                require(row['source']==locked[(row['name'],row['version'])].get('source'),
                        'Original pinned package source differs')
            require(len(metadata['resolve']['nodes'])==len(packages)
                    and all(set(row['dependencies'])<=set(packages) for row in metadata['resolve']['nodes']),
                    'Original complete resolve graph differs')
    artifact=project/'target/release'/NAME
    require(artifact.read_bytes().startswith(b'\x7fELF\x02\x01'),'Original fixture is not native ELF64')
    require(fixture_source()==(driver,declarations),'Original declarations changed during compilation')
    require(all(identity(path)=={k:tool_inputs[name][k] for k in ('bytes','sha256')} for name,path in tools.items()),
            'Original compiler changed during execution')
    require(require_current_locks(ROOT)==current_profile,'Current replacement dependency profile changed')
    receipt={'schema':'trnm.worker-journal-replace-original.v2','status':'PASS',
        'dependency_profile':current_profile,'manifest':identity(project/'Cargo.toml'),
        'project_sources':{'src/main.rs':identity(project/'src/main.rs')},
        'original_journal_sha256':ORIGINAL_SHA256,'original_main_sha256':MAIN_SHA256,
        'declarations':declarations,'original_operation_bodies_unchanged':True,'driver_sha256':digest(driver),
        'full_lock_sha256':LOCK_SHA256,'projected_lock_sha256':digest(lock),'tools':tool_inputs,
        'commands':commands,'features':features,'sha2_profile_origin':SHA2_ORIGIN,
        'environment_guard':guard,'artifact':identity(artifact),
        'whole_original_workspace_tested':False,'whole_worker_replaced':False}
    save(directory/'receipt.json',receipt)
    save(directory/'readback.json',verify_original(directory))
    return artifact,receipt


def check_metadata(raw,lock):
    """Recheck actual metadata using the unchanged selected feature contract."""
    metadata=json.loads(raw)
    packages={row['id']:row for row in metadata['packages']}
    require(len(packages)==len(metadata['packages']),'Duplicate current metadata package identity')
    features={packages[row['id']]['name']:row['features'] for row in metadata['resolve']['nodes']}
    require(features['serde_json']==['default','std']
            and features['serde']==['alloc','default','derive','serde_derive','std']
            and features['sha2']==['asm','default','sha2-asm','std'],
            'Current original serializer/digest feature selection differs')
    locked={(row['name'],row['version']):row for row in tomllib.loads(lock.decode())['package']}
    require({(row['name'],row['version']) for row in metadata['packages']}==set(locked),
            'Complete current projected original package roster differs')
    require(all(row['source']==locked[(row['name'],row['version'])].get('source')
                for row in metadata['packages']), 'Current pinned package source differs')
    require(len(metadata['resolve']['nodes'])==len(packages)
            and all(set(row['dependencies'])<=set(packages) for row in metadata['resolve']['nodes']),
            'Current complete resolve graph differs')
    return features


def verify_project_receipt(directory,proof,*,schema,name,manifest,sources):
    """Inert current graph/tool/source admission for the two original observers."""
    directory=Path(directory);project=directory/'project'
    require(proof.get('schema')==schema
            and proof.get('dependency_profile')==require_current_locks(ROOT)==dependency_profile()
            and proof['status']=='PASS','Current original project identity/profile differs')
    require(proof['environment_guard']==check_environment(ROOT,os.environ),
            'Current original environment admission differs')
    require((project/'Cargo.toml').read_bytes()==manifest.encode()
            and proof['manifest']==identity(project/'Cargo.toml'),
            'Current original manifest identity differs')
    lock=project_original_lock((ROOT/'trillionnium/Cargo.lock').read_bytes(),LOCK_SHA256,name,PACKAGES,
                               inactive_edges=(('hashbrown 0.16.1','foldhash 0.2.0'),))
    require((project/'Cargo.lock').read_bytes()==lock
            and proof['full_lock_sha256']==LOCK_SHA256
            and proof['projected_lock_sha256']==digest(lock),
            'Current original projected lock differs')
    require(set(proof['project_sources'])==set(sources),'Current original source roster differs')
    for relative,expected in sources.items():
        require((project/relative).read_bytes()==expected
                and proof['project_sources'][relative]==identity(project/relative),
                'Current original source identity differs: '+relative)
    require(set(proof['tools'])=={'rustc','cargo'},'Current original tool roster differs')
    tools={key:Path(row['path']) for key,row in proof['tools'].items()}
    require(tools['rustc'].parent==tools['cargo'].parent,
            'Current original compiler tool families differ')
    for key,path in tools.items():
        require(path.is_absolute() and path.resolve(strict=True)==path
                and identity(path)=={field:proof['tools'][key][field] for field in ('bytes','sha256')},
                'Current original compiler bytes changed')
    versions=(directory/'rustc-version.raw').read_bytes()
    require(versions.startswith(b'rustc 1.95.0 ') and b'host: x86_64-unknown-linux-gnu\n' in versions,
            'Current original GNU Rust 1.95 identity differs')
    expected_commands=(
        ('metadata',[tools['cargo'],'metadata','--offline','--locked','--format-version=1','--manifest-path',project/'Cargo.toml']),
        ('build',[tools['cargo'],'rustc','--offline','--locked','--release','--manifest-path',project/'Cargo.toml','--','-Dwarnings']))
    require(len(proof['commands'])==len(expected_commands),'Current original command roster differs')
    for recorded,(label,argv) in zip(proof['commands'],expected_commands,strict=True):
        row=json.loads((directory/(label+'.command.json')).read_bytes())
        require(row==recorded and row['argv']==list(map(str,argv))
                and type(recorded['exit_code']) is int
                and type(row['exit_code']) is int and row['exit_code']==0
                and type(row['timeout_seconds']) is int and row['timeout_seconds']==120,
                'Current original command/budget differs')
        for stream in ('stdout','stderr'):
            require(digest((directory/(label+'.'+stream+'.raw')).read_bytes())==row[stream+'_sha256'],
                    'Current original command stream differs')
    observed=check_metadata((directory/'metadata.stdout.raw').read_bytes(),lock)
    require(observed==proof['features'] and proof['sha2_profile_origin']==SHA2_ORIGIN,
            'Current actual metadata feature/origin record differs')
    artifact=project/'target/release'/name
    require(identity(artifact)==proof['artifact'] and artifact.read_bytes().startswith(b'\x7fELF\x02\x01'),
            'Current original artifact differs')
    require(proof['original_operation_bodies_unchanged'] is True
            and proof['whole_original_workspace_tested'] is False
            and proof['whole_worker_replaced'] is False,'Current original scope expanded')
    return {'schema':'trnm.worker-current-project-original-readback.v1','status':'PASS',
            'original_receipt':identity(directory/'receipt.json'),
            'dependency_profile':dependency_profile(),'semantic_qualification':False}


def verify_original(directory,*,override=None):
    directory=Path(directory)
    proof=json.loads((directory/'receipt.json').read_bytes()) if override is None else override
    driver,declarations=fixture_source()
    require(proof['original_journal_sha256']==ORIGINAL_SHA256
            and proof['original_main_sha256']==MAIN_SHA256
            and proof['declarations']==declarations and proof['driver_sha256']==digest(driver),
            'Current original replacement declarations differ')
    return verify_project_receipt(directory,proof,schema='trnm.worker-journal-replace-original.v2',
                                  name=NAME,manifest=MANIFEST,sources={'src/main.rs':driver})
