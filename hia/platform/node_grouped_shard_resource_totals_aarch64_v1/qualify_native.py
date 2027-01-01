"""Qualify the resource-total HIA path in exact committed source on native Linux aarch64."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, os, platform, re, shutil, stat, struct, subprocess, sys, time, traceback
if not __debug__ or os.environ.get('PYTHONOPTIMIZE'):raise RuntimeError('Optimized Python refused')
sys.dont_write_bytecode=True
FEATURE='hia-node-grouped-shard-resource-totals-native'
PROFILE='TRNM_NODE_GROUPED_SHARD_RESOURCE_TOTALS_PROFILE'
SYMBOL='trnm_node_grouped_shard_resource_totals_hia_v1'
NODE='trillionnium/crates/trnm-pon-node/'
# The five-addition Rust fragment is in TYPES; all original grouped sources stay in the roster.
OLD_TESTS=NODE+'src/store/storage_service/version_grouped_shard_v3_tests.rs'
ORIGINAL=(
'native_grouped_storage_keeps_six_parents_eighteen_children_and_cold_done_readback',
'native_grouped_cold_repair_uses_four_original_shards_and_preserves_done_debits',
'native_grouped_late_alias_foreign_child_and_short_caps_preflight_before_effects',
'native_grouped_pending_parent_cannot_recreate_missing_child_history',
'native_grouped_pending_and_unstarted_children_never_redispatch_initial_copy',
'native_grouped_repair_requires_distinct_complete_parent_authority_before_effects',
'native_grouped_done_reconcile_survives_unrelated_native_block_and_child_reopen')
# Reservation differential methods remain in their unchanged separate qualifier.
ROOT=Path(__file__).resolve().parents[3]
TARGET='aarch64-unknown-linux-gnu'
HERE='hia/platform/node_grouped_shard_resource_totals_aarch64_v1/'
MACHINE=183
SELECTED_PROFILE='aarch64-direct'
ARCHIVE_LINK_NAME='trnm_node_grouped_shard_resource_totals_aarch64'
BASE_HERE='hia/platform/node_grouped_shard_resource_totals_v1/'
ARM_HERE='hia/platform/node_grouped_shard_resource_totals_aarch64_v1/'
TYPES='trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/types.rs'
ADAPTER='trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/resource_totals_hia.rs'
BOUNDARY='trillionnium/crates/trnm-sqlite-io-boundary/src/grouped_shard_resource_totals.rs'
FROZEN_INPUTS={"hia/platform/node_grouped_shard_resource_totals_v1/step.hepta":{"bytes":5365,"sha256":"7f51acdc2727e538226f63213ce60e611ae509fe65365f1fc849694c7552d131"},"hia/platform/node_grouped_shard_resource_totals_v1/arithmetic_cases.rs.in":{"bytes":9712,"sha256":"5980b299b36e82a21f8bf9151c6f4ed1ed1c1efeb475d4580e4bfe126090c564"},"hia/platform/node_grouped_shard_resource_totals_v1/build_static.py":{"bytes":5911,"sha256":"ddef6544921f93acb1509a2025acba44b6a85fbbcb27dc27ea046720031f8df9"},"hia/platform/node_grouped_shard_resource_totals_aarch64_v1/build_static.py":{"bytes":15027,"sha256":"f0ed93a326057b1d2b0f9e9c9dc005f4aed5ff62e0acb6bba12614ec0b227233"},"trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/resource_totals_hia.rs":{"bytes":936,"sha256":"0843adfe8e651f7ba1283fad886317bed12d834f2003efd742092a162cf12b6e"},"trillionnium/crates/trnm-sqlite-io-boundary/src/grouped_shard_resource_totals.rs":{"bytes":3859,"sha256":"d7ddf5ffcb2764b12f805b29e77a718a777bc2c6c0c920e4873465bb4514a9e9"},"trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals.rs":{"bytes":6361,"sha256":"4de6da1e65504419a4d7d484faed012f6980d3cf1b4fc11d41862d3a5797ae98"},"trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals_aarch64.rs":{"bytes":11701,"sha256":"e232e21d354cbca1472184befbe1ecc373bc7ec7607bf059b3673611ea5acd75"}}
ORIGINAL_FUNCTION={'bytes':343,'sha256':'c2f3bf14fc176fd335d6ce573578111c93c152a394576f19ded1e7a1fa4824b8'}
X64_SOURCES=('hia/components.json', 'hia/platform/node_grouped_shard_resource_totals_v1/CONTRACT.md', 'hia/platform/node_grouped_shard_resource_totals_v1/arithmetic_cases.rs.in', 'hia/platform/node_grouped_shard_resource_totals_v1/build_static.py', 'hia/platform/node_grouped_shard_resource_totals_v1/step.hepta', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-data-availability/src/cell/erasure/custody.rs', 'trillionnium/crates/trnm-pon-node/Cargo.toml', 'trillionnium/crates/trnm-pon-node/src/lib.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/engine.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/mod.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/resource_totals_hia.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/types.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/version_grouped_shard_v3_tests.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml', 'trillionnium/crates/trnm-sqlite-io-boundary/build.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals_aarch64.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/grouped_shard_resource_totals.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs')
ARM_SOURCES=('hia/components.json', 'hia/platform/node_grouped_shard_resource_totals_aarch64_v1/CONTRACT.md', 'hia/platform/node_grouped_shard_resource_totals_aarch64_v1/build_static.py', 'hia/platform/node_grouped_shard_resource_totals_v1/CONTRACT.md', 'hia/platform/node_grouped_shard_resource_totals_v1/arithmetic_cases.rs.in', 'hia/platform/node_grouped_shard_resource_totals_v1/build_static.py', 'hia/platform/node_grouped_shard_resource_totals_v1/step.hepta', 'hia/toolchain-targets.lock.json', 'hia/toolchain.lock.json', 'hia/tools/direct_target.py', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-data-availability/src/cell/erasure/custody.rs', 'trillionnium/crates/trnm-pon-node/Cargo.toml', 'trillionnium/crates/trnm-pon-node/src/lib.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/engine.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/mod.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/resource_totals_hia.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/types.rs', 'trillionnium/crates/trnm-pon-node/src/store/storage_service/version_grouped_shard_v3_tests.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml', 'trillionnium/crates/trnm-sqlite-io-boundary/build.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals_aarch64.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/grouped_shard_resource_totals.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs')
X64_PINS={"grouped_shard_resource_totals.o":{"bytes":6024,"sha256":"85b8fe45806f35a3fa72d09d1b9560ccf9853ebf6eb51f86b937d0ecccce018c"},"libtrnm_node_grouped_shard_resource_totals_selfhost.a":{"bytes":6302,"sha256":"8852832bc3db55b2f2e1ea5f0ded5b3ed029407dcd48c2843f34afb2d0c4c794"},"original.o":{"bytes":5976,"sha256":"1dcb8fb35e9894ae4be0ab3674fc75ce693f8d5c9399a5c1107ad86d1be1fc74"}}
ARM_PINS={"original-aarch64.o":{"bytes":7944,"sha256":"207f986357115beb36be3e3c0803151dca3ec34d7a72d788c38dab6b50770926"},"grouped_shard_resource_totals_aarch64.o":{"bytes":7976,"sha256":"00c375812a19448f40d18d0d0f9ee55f2b823f2ca5a692da763a9a2bf57e11cc"},"libtrnm_node_grouped_shard_resource_totals_aarch64.a":{"bytes":8262,"sha256":"c5a06597d565d33b9b7856b1b765ed1efc9bce440de891981ae5276695aa385f"}}
SELFHOST_COMPILER='87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
ARM_COMPILER='62649f3b05e84ef1309837de52958ca6df8fb923'
ARM_COMPILER_TREE='189b18b3532ac745743e4deed2d560ec10250f27'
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

def require_elf(raw, machine, label, *, relocatable=False):
    need(type(raw) is bytes and len(raw)>=64 and raw[:7]==b'\x7fELF\x02\x01\x01',
         'Complete ELF64 little-endian '+label+' required')
    kind,actual,version=struct.unpack_from('<HHI',raw,16)
    need(actual==machine and version==1 and kind in ((1,)if relocatable else(2,3)),
         'Actual native architecture/type differs: '+label)
    return {'class':64,'byteorder':'little','machine':actual,'type':kind,'version':version}

def load_publisher(root,path,name):
    actual=root/path
    spec=importlib.util.spec_from_file_location(name,actual)
    need(spec is not None and spec.loader is not None,'Complete source publisher loader required')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    need(Path(module.__file__).resolve(strict=True)==actual and module.ROOT==root,
         'Natural actual publisher module origin required')
    return module

def profile_snapshot(root):
    for name,pin in FROZEN_INPUTS.items():
        raw,physical=read(root/name)
        need(identity(raw)==pin and physical['mode']==0o644,'Reviewed complete source input differs: '+name)
    x64=load_publisher(root,BASE_HERE+'build_static.py','actual_resource_totals_x64_publisher')
    arm=load_publisher(root,ARM_HERE+'build_static.py','actual_resource_totals_arm_publisher')
    need(x64.SOURCES==X64_SOURCES and len(x64.SOURCES)==24
         and arm.SOURCES==ARM_SOURCES and len(arm.SOURCES)==28
         and set(arm.SOURCES)==set(x64.SOURCES)|{
             ARM_HERE+'CONTRACT.md',ARM_HERE+'build_static.py',
             'hia/tools/direct_target.py','hia/toolchain-targets.lock.json'},
         'Exact independent 24/28 source domains required')
    need(x64.PINS==X64_PINS and arm.PINS==ARM_PINS
         and x64.COMPILER_SHA==SELFHOST_COMPILER
         and arm.COMPILER==ARM_COMPILER and arm.COMPILER_TREE==ARM_COMPILER_TREE
         and arm.SYMBOL==SYMBOL and arm.TARGET=='aarch64-unknown-linux-gnu',
         'Independently fixed compiler/object/archive contracts differ')
    rows={};bodies={}
    for profile,publisher,archive_name in (
        ('selfhost',x64,'libtrnm_node_grouped_shard_resource_totals_selfhost.a'),
        ('aarch64-direct',arm,'libtrnm_node_grouped_shard_resource_totals_aarch64.a')):
        need(tuple(sorted(set(publisher.SOURCES)))==publisher.SOURCES
             and publisher.ARCHIVE not in publisher.SOURCES and publisher.MANIFEST not in publisher.SOURCES,
             'Complete source/output separation required')
        source_map={name:identity(read(root/name)[0])for name in publisher.SOURCES}
        encoded,archive_pin=read(root/publisher.ARCHIVE)
        manifest,manifest_pin=read(root/publisher.MANIFEST)
        need(archive_pin['mode']==manifest_pin['mode']==0o644
             and re.fullmatch(b'[0-9a-f]+\n',encoded)is not None,'Canonical profile output bytes/modes')
        archive=bytes.fromhex(encoded.decode('ascii'))
        need(identity(archive)==publisher.PINS[archive_name] and (archive.hex()+'\n').encode()==encoded,
             'Independent complete native archive differs')
        if profile=='selfhost':
            expected=('trnm-node-grouped-shard-resource-totals-selfhost-v1\ncompiler '+SELFHOST_COMPILER+'\narchive '
                      +str(len(archive))+' '+identity(archive)['sha256']+'\n'
                      +''.join(f"source {source_map[n]['bytes']} {source_map[n]['sha256']} {n}\n"for n in publisher.SOURCES)).encode()
        else:
            expected=arm.manifest(source_map)
        need(manifest==expected,'Complete current original source-manifest contract differs: '+profile)
        rows[profile]={'source_count':len(source_map),'sources':source_map,
                       'manifest':identity(manifest),'manifest_path':publisher.MANIFEST,
                       'encoded':identity(encoded),'encoded_path':publisher.ARCHIVE,'archive':identity(archive)}
        bodies[profile]=archive
    return rows,bodies,arm

def original_function(root):
    raw=read(root/TYPES)[0]
    opening=(b'        #[cfg(not(feature = "'+FEATURE.encode('ascii')+b'"))]\n        {\n')
    closing=(b'        }\n        #[cfg(feature = "'+FEATURE.encode('ascii')+b'")]\n')
    need(raw.count(opening)==1 and raw.count(closing)==1,
         'Exact original five-addition default-branch boundaries required')
    start=raw.index(opening)+len(opening);end=raw.index(closing,start)
    lines=raw[start:end].splitlines(keepends=True)
    need(lines and all(line.startswith(b'    ') and line.endswith(b'\n') for line in lines),
         'Complete original branch indentation and line endings required')
    result=b''.join(line[4:] for line in lines)
    need(identity(result)==ORIGINAL_FUNCTION,'Complete original Rust five-addition fragment changed')
    return result

def arithmetic_sources(root):
    template=read(root/(BASE_HERE+'arithmetic_cases.rs.in'))[0]
    need(identity(template)==FROZEN_INPUTS[BASE_HERE+'arithmetic_cases.rs.in']
         and template.count(b'__EXACT_ORIGINAL_FIVE_ADDITIONS__')==1,
         'Complete original 565-case arithmetic template required')
    original=original_function(root)
    rendered=template.replace(b'__EXACT_ORIGINAL_FIVE_ADDITIONS__',original)
    adapter=read(root/ADAPTER)[0]
    boundary=read(root/BOUNDARY)[0]
    need(identity(adapter)==FROZEN_INPUTS[ADAPTER] and identity(boundary)==FROZEN_INPUTS[BOUNDARY],
         'Actual safe ABI and ordinary Node adapter bytes required')
    wrapper=b'#![forbid(unsafe_op_in_unsafe_fn)]\n#[path = "grouped_shard_resource_totals.rs"]\npub mod grouped_shard_resource_totals;\n'
    return {'client.rs':rendered,'domain/resource_totals_hia.rs':adapter,
            'boundary/lib.rs':wrapper,'boundary/grouped_shard_resource_totals.rs':boundary},original

def arithmetic_result(stdout):
    need(type(stdout)is bytes and stdout.endswith(b'\n'),'Complete native arithmetic stdout required')
    lines=stdout.decode('utf-8').splitlines()
    need(len(lines)==566,'Exact 565 record lines plus summary required')
    expected={'status':'PASS_NEW_RESOURCE_TOTALS_REAL_HIA_ARITHMETIC',
              'direct_reference_boundary_and_adapter_cases':531,'ordered_sequence_cases':14,
              'raw_shape_priority_and_no_write_cases':20,'total_cases':565}
    summary=json.loads(lines[-1])
    need(summary==expected,'Exact original 565-case counts/status required')
    values=('0','1','2','4294967295','18446744073709551614','18446744073709551615')
    step_labels=[f'lane-{lane}-{prior}-{amount}' for lane in range(5) for prior in values for amount in values]
    step_labels += ['overflow-priority-'+str(number) for number in range(1,32)]
    step_labels += ['exact-maximum-'+str(number) for number in range(64)]
    step_labels += ['fixed-seed-'+str(number) for number in range(256)]
    steps=[line.split('\t') for line in lines[:531]]
    need(len(step_labels)==531 and all(len(fields)==7 and fields[:2]==['STEP',label]
             and fields[4]==fields[5]==fields[6] for fields,label in zip(steps,step_labels)),
         'Complete ordered original-reference/safe-boundary/actual-Node-adapter stream')
    sequence_labels=['ordered-'+str(count) for count in (0,1,2,3,16,17,128,129)]
    sequence_labels += ['later-overflow-'+str(lane) for lane in range(5)]
    sequence_labels += ['monetary-before-simultaneous-resources']
    sequences=[line.split('\t') for line in lines[531:545]]
    need(all(len(fields)==5 and fields[:2]==['SEQUENCE',label] and fields[3]==fields[4]
             for fields,label in zip(sequences,sequence_labels)),
         'All original ordered accumulation and later-overflow cases required')
    labels=(['input-shape']*5+['output-shape']*3+['successful-shape']*2
            +['lane-overflow']*5+['monetary-overflow-priority','maximum-success','zero-success',
                                    'input-shape-before-overflow','output-shape-before-overflow'])
    statuses=['102']*8+['0']*2+['1']+['2']*4+['1','0','0','102','102']
    raw=[line.split('\t') for line in lines[545:565]]
    need(len(labels)==len(statuses)==20 and all(len(fields)==7 and fields[:2]==['RAW',label]
             and fields[5]==code and (fields[6].startswith('Some(') if code=='0' else fields[6]=='None')
             for fields,label,code in zip(raw,labels,statuses)),
         'All direct ABI shape/priority/complete-status/no-write records required')
    return expected

def execute_arithmetic(root,out,env,rustc,archive_path,command):
    sources,original=arithmetic_sources(root)
    capsule=out/'arithmetic-inputs'
    pins={name:save(capsule/name,raw,0o644)for name,raw in sources.items()}
    pins['original-function.rs']=save(capsule/'original-function.rs',original,0o644)
    capsule_before={name:read(Path(pin['path']))[1]for name,pin in pins.items()}
    runs=[]
    for optimization in ('0','2'):
        lib=out/('arithmetic-O'+optimization)/'libtrnm_sqlite_io_boundary.rlib'
        lib.parent.mkdir()
        exe=lib.parent/'actual-resource-totals.elf'
        command('native-rust-safe-boundary-build-O'+optimization,
                [rustc,'--edition=2024','--crate-name','trnm_sqlite_io_boundary','--crate-type','rlib',
                 '--target',TARGET,'-C','opt-level='+optimization,'-D','warnings',
                 capsule/'boundary/lib.rs','-o',lib],root,env,120)
        library,library_pin=read(lib)
        command('native-rust-arithmetic-build-O'+optimization,
                [rustc,'--edition=2024','--target',TARGET,'-C','opt-level='+optimization,'-D','warnings',
                 capsule/'client.rs','--extern','trnm_sqlite_io_boundary='+str(lib),
                 '-L','native='+str(archive_path.parent),'-l','static='+ARCHIVE_LINK_NAME,
                 '-o',exe],root,env,120)
        binary,binary_pin=read(exe)
        machine=require_elf(binary,MACHINE,'native arithmetic executable')
        symbols,_,_=command('native-rust-arithmetic-symbol-O'+optimization,
                            ['nm','-g','--defined-only',exe],root,env,30)
        names=[line.split()[-1]for line in symbols.decode().splitlines()if line.split()]
        need(names.count(SYMBOL)==1,'Exact HIA symbol in the actually executed arithmetic binary')
        stdout,stderr,_=command('native-rust-arithmetic-execute-O'+optimization,[exe],root,env,120)
        need(not stderr,'Native arithmetic assertion/panic output refused')
        counts=arithmetic_result(stdout)
        need(read(exe)[1]==binary_pin and read(lib)[1]==library_pin,
             'Actual arithmetic executable or safe-ABI library changed')
        runs.append({'optimization':'O'+optimization,'counts':counts,'machine':machine,
                     'binary':{'path':str(exe),**binary_pin},'safe_library':{'path':str(lib),**library_pin},
                     'stdout':identity(stdout),'stderr':identity(stderr)})
    need({name:read(Path(pin['path']))[1]for name,pin in pins.items()}==capsule_before,
         'Complete copied arithmetic source capsule full-nine interval changed')
    return {'cases_per_optimization':565,'optimizations':['O0','O2'],'runs':runs,'sources':pins,
            'source_full9_before':capsule_before,'source_full9_interval_unchanged':True,
            'safe_rust_adapter_executed':True,'arithmetic_domain_getters_are_explicit_typed_snapshots':True,
            'whole_node_functional_methods_separate':True}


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
    result={'schema':'trnm.node-grouped-resource-totals-native-aarch64-qualification.v1','status':'FAIL_PRESERVED',
      'source_written_by_controller':False,'native_linux_aarch64_required':True,'exact_committed_source_required':True,
      'original_method_bodies_changed':False,'original_method_deadlines_changed':False,
      'whole_node_qualified':False,'exact_final_commit_qualified':False,'production_activation':False,
      'native_runtime_executed':False,'native_arithmetic_executed':False,'arm_hardware_qualified':False,'outer_timeout_seconds':None}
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
        profiles,archives,arm_producer=profile_snapshot(root)
        archive=archives[SELECTED_PROFILE]
        archive_path=out/('lib'+ARCHIVE_LINK_NAME+'.a')
        save(archive_path,archive)
        result['current_profiles']=profiles
        result['original_producers_reexecuted']=False
        result['publication_output_sources_complete']=True
        old=read(root/OLD_TESTS)[0]
        need(identity(old)=={'bytes':28201,'sha256':'2f08c2378c3d5855faf11870a3e5b56282e1db8ae05d41647021bc7abe662167'},'Complete seven original Node methods changed')
        original_function(root)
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
        member_name='grouped_shard_resource_totals_'+('aarch64'if MACHINE==183 else'')+'.o'
        if MACHINE==62:member_name='grouped_shard_resource_totals.o'
        table,_,_=command('original-archive-table',['ar','t',archive_path],root,env,30)
        need(table.decode().splitlines()==[member_name],'Exactly one original native archive member')
        member,_,_=command('original-archive-member',['ar','p',archive_path,member_name],root,env,30)
        expected_pins=ARM_PINS if MACHINE==183 else X64_PINS
        need(identity(member)==expected_pins[member_name],'Actual archived member identity')
        result['actual_machine']=require_elf(member,MACHINE,'profile object',relocatable=True)
        member_path=out/member_name;save(member_path,member)
        if MACHINE==183:
            result['actual_machine'].update(arm_producer.machine(member,SYMBOL))
        else:
            globals_raw,_,_=command('original-x64-machine-globals',['nm','-g',member_path],root,env,30)
            undefined,_,_=command('original-x64-machine-imports',['nm','--undefined-only',member_path],root,env,30)
            need(globals_raw.decode().split()==['0000000000000000','T',SYMBOL] and not undefined,
                 'Original x64 object has only the fixed entry and no imports')
        result['native_arithmetic_execution_attempted']=True
        result['native_arithmetic_executed']=None
        result['native_arithmetic']=execute_arithmetic(root,out,env,t/'bin/rustc',archive_path,command)
        result['native_arithmetic_executed']=True
        runs=[]
        for selected in (False,True):
            label='selected-hia'if selected else'original-rust';ce=dict(env)
            if selected:ce[PROFILE]=SELECTED_PROFILE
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
            require_elf(node_binary,MACHINE,'actual Node test executable')
            listing,_,_=command(label+'-list',[exe,'--list'],root/'trillionnium',ce,30)
            ids=[line[:-6]for line in listing.decode().splitlines()if line.endswith(': test')]
            need(len(ids)==len(set(ids)),'Duplicate real test identifier')
            expected=ORIGINAL
            resolved={}
            for method in expected:
                matches=[i for i in ids if i.endswith('::'+method)]
                need(len(matches)==1,'Original exact test method not reachable: '+method);resolved[method]=matches[0]
            # The new 565-case arithmetic capsule is executed separately from these original methods.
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
                if selected:result['native_runtime_executed']=True
            actual_binary=read(exe)[0]
            need(identity(actual_binary)=={k:executable_before[k]for k in ('bytes','sha256')},'Original Node binary retention identity')
            retained_binary=save(out/('actual-node-'+label+'.elf'),actual_binary,0o755)
            runs.append({'profile':label,'methods':resolved,'count':len(expected),'actual_test_inventory_count':len(ids),
                         'binary':{'path':str(exe),**executable_before},'retained_binary':retained_binary,'actual_hia_symbol_present':selected})
        result['native_runtime_executed']=True;result['original_and_selected_methods']=runs
        ce=dict(env);ce[PROFILE]=SELECTED_PROFILE
        command('selected-strict-clippy',[cargo,'clippy','--locked','--offline','--package','trnm-pon-node','--lib','--tests','--features',FEATURE,'--','-D','warnings'],root/'trillionnium',ce)
        for label,feature,profile,message in (
          ('feature-without-profile',True,None,b'explicit selfhost grouped-shard-resource-totals profile required'),
          ('profile-without-feature',False,SELECTED_PROFILE,b'grouped-shard-resource-totals profile requested without explicit feature'),
          ('unknown-profile',True,'not-a-profile',b'explicit selfhost grouped-shard-resource-totals profile required')):
            ne=dict(env)
            if profile is not None:ne[PROFILE]=profile
            argv=[cargo,'check','--locked','--offline','--package','trnm-sqlite-io-boundary','--lib']
            if feature:argv+=['--features',FEATURE]
            _,err,code=command('negative-'+label,argv,root/'trillionnium',ne,success=False)
            need(code!=0 and message in err,'Exact original selection guard did not reject: '+label)
        result['actual_selection_negative_cases']=3
        command('final-original-dev-preflight',['bash','scripts/project-preflight.sh','--dev'],root,env,120)
        result['arm_hardware_qualified']=MACHINE==183
        result['status']='PASS_NATIVE_RESOURCE_TOTALS_565_AND_ORIGINAL_NODE_METHODS_AND_STRICT_BUILD_CHECKS'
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
