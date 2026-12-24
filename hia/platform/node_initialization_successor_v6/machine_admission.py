"""Explicit V6 Worker V4 byte extent and current selected M04/DA admission.
No historical V3/V4 producer or evidence is modified by this module.
"""
from __future__ import annotations
import re,struct
from pathlib import Path
from hia.platform.node_initialization_successor_v3 import admission as a

NATIVE='trillionnium/crates/trnm-worker-task-state-boundary/native/'
V3=NATIVE+'current_profiles_v4/'
LABELS=('ack_append','ingress_flush_update','log_append','task_lock','worker_clock','worker_decisions')
WORKER_ARCHIVES={
 **{n:{'path':V3+n+'_selfhost.hex','receipt':V3+n+'_source.json','binding':V3+n+'_binding.rs'} for n in LABELS},
 'shell':{'path':V3+'shell_program_archive.hex','receipt':V3+'shell_program_manifest.json','binding':V3+'shell_program_binding.rs'},
 'journal':{'path':V3+'journal_record_capacity_archive.hex','receipt':V3+'journal_record_capacity_manifest.json','binding':V3+'journal_record_capacity_binding.rs'},
 'byte_extent':{'path':NATIVE+'journal_byte_extent_archive.hex','receipt':NATIVE+'journal_byte_extent_manifest.json','binding':NATIVE+'journal_byte_extent_binding.rs'},
}
LINKERS={'task_lock':V3+'task_lock_sections.ld','ack_append':V3+'ack_append_sections.ld'}
CLI_LOCK='hia/platform/worker_decisions/audit_journal_extent_current_v3_sources.json'
CLI_BINDING='hia/platform/worker_decisions/audit_journal_extent_current_v3_binding.json'
CLI_SCHEMA='trnm.worker-audit-journal-extent-current-source-lock.v3'
CLI_BINDING_SCHEMA='trnm.worker-audit-journal-extent-current-source-binding.v3'
OLD_CLI_LOCK='hia/platform/worker_decisions/audit_journal_current_v2_sources.json'
OLD_CLI_LOCK_ID={'bytes':301944,'sha256':'49203cbc9eaaf1dd459f9db7e64ff93e194bbbc3ac63e5926c2774a6c169cd7c'}
M04='trillionnium/crates/trnm-transport/build.rs'
DA_BUILD='trillionnium/crates/trnm-data-availability/build.rs'
WORKER_AGENT='trillionnium/crates/trnm-worker-agent/build.rs'
WORKER_BOUNDARY='trillionnium/crates/trnm-worker-task-state-boundary/build.rs'
NONBLOCK_ARCHIVE='trillionnium/crates/trnm-transport/native/socket_nonblocking_selfhost.hex'
NONBLOCK_MANIFEST='trillionnium/crates/trnm-transport/native/socket_nonblocking_selfhost.manifest'
NONBLOCK_SOURCES=frozenset((
 'hia/components.json','hia/platform/socket_nonblocking_v1/CONSUMER.md','hia/platform/socket_nonblocking_v1/CONTRACT.md',
 'hia/platform/socket_nonblocking_v1/abi_check.c','hia/platform/socket_nonblocking_v1/consumer_publish.py',
 'hia/platform/socket_nonblocking_v1/ingress-callers-original.txt','hia/platform/socket_nonblocking_v1/linux_x64.S',
 'hia/platform/socket_nonblocking_v1/qualify.py','hia/platform/socket_nonblocking_v1/rust-std-set-nonblocking-exact.rs',
 'hia/platform/socket_nonblocking_v1/socket_nonblocking.rs','hia/platform/socket_nonblocking_v1/step.hepta',
 'hia/toolchain.lock.json','hia/tools/toolchain.py','trillionnium/Cargo.lock','trillionnium/crates/trnm-pon-node/Cargo.toml',
 'trillionnium/crates/trnm-pon-node/src/ingress.rs','trillionnium/crates/trnm-transport/Cargo.toml',
 'trillionnium/crates/trnm-transport/build.rs','trillionnium/crates/trnm-transport/build_socket_nonblocking.rs',
 'trillionnium/crates/trnm-transport/src/lib.rs','trillionnium/crates/trnm-transport/src/socket_nonblocking.rs'))
SCHEDULE_PREFIX='trillionnium/crates/trnm-pon-node/src/research_work_schedule_native/'
SCHEDULE_PATHS={'image':SCHEDULE_PREFIX+'image.elf','binding':SCHEDULE_PREFIX+'binding.rs','manifest':SCHEDULE_PREFIX+'manifest.json'}
SCHEDULE_SOURCES=frozenset((
 'hia/components.json','hia/platform/research_work_schedule_history_precheck/README.md',
 'hia/platform/research_work_schedule_history_precheck/build.py','hia/platform/research_work_schedule_history_precheck/transport.S',
 'hia/platform/worker_journal_write/contract.py','hia/platform/worker_journal_file/contract.py',
 'hia/src/consensus/work_schedule_history_precheck.hepta','hia/toolchain.lock.json','hia/tools/toolchain.py',
 'formal/pon-nakamoto-v1/vectors/quantum-daa-asert-bchn-v1.json','trillionnium/Cargo.lock',
 'trillionnium/crates/trnm-pon-node/Cargo.toml','trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs',
 'trillionnium/crates/trnm-pon-node/src/research_work_schedule_native.rs','trillionnium/crates/trnm-pon-node/tests/research_work_schedule.rs'))
FORBIDDEN_IN_INDEPENDENT_SOURCE_MAP=a.GENERATED|frozenset((
 'config/pon/pq-cross-branch-corpus-v1.json','config/hia-migration-additions-v2.json',
 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
))

def verify_current_sources(root,sources,expected_map,extra_forbidden=()):
    names=set(sources);a.require(not names & (FORBIDDEN_IN_INDEPENDENT_SOURCE_MAP|set(extra_forbidden)),
       "independent source map depends on generated central/Node output")
    a.require(names<=set(expected_map),"independent current source not in explicit caller union")
    for n,p in sources.items():
        a.pin(p);a.require(a.identity(a.read_regular(root,n)[0])==p==expected_map[n],"independent source drift: "+n)
    return names

def verify_worker(root,scope,expected_map,prior_worker_artifacts):
    a.require(set(scope)==set(WORKER_ARCHIVES),"exact current Worker seven+standalone journal artifact roster differs")
    names=set()
    for label,record in scope.items():
        expected=WORKER_ARCHIVES[label]
        a.require(record['path']==expected['path'] and record['receipt']['path']==expected['receipt'] and record['binding']['path']==expected['binding'],
           "Worker current archive/manifest role path differs: "+label)
        arc=a.verify_artifact(root,record);raw=a.read_regular(root,record['receipt']['path'])[0];j=a.json_exact(raw)
        binding=a.read_regular(root,record['binding']['path'])[0]
        a.require(a.identity(binding)==record['binding']['identity']==expected_map[record['binding']['path']], 'current Worker generated binding bytes differ')
        if label=='byte_extent':
            a.require(j['schema']=='trnm.worker-journal-byte-extent-static.v1'
                      and arc=={'bytes':2700,'sha256':'96ad0bc6225acbc223ec2cb64b8c96f1733bac80c4a33f93618cfb7d7888ee9f'},
                      'current byte extent exact independently emitted archive differs')
        else:
            old=prior_worker_artifacts[label]
            a.require(all(record[k]==old[k] for k in ('encoded','archive','members')),
                      'existing Worker machine bytes changed in V4 carrier: '+label)
        sources=a.source_manifest(root,record['receipt']['path'],arc)
        names.update(verify_current_sources(root,sources,expected_map,{record['path'],record['receipt']['path'],record['binding']['path']}))
        names.update((record['path'],record['receipt']['path'],record['binding']['path']))
    a.require(names<=set(expected_map),"Worker active artifact/source map not bound")
    return names

def verify_nonblocking_archive(root,record,expected_map):
    a.require(record['path']==NONBLOCK_ARCHIVE and record['receipt']['path']==NONBLOCK_MANIFEST,
        'selected nonblocking current archive/manifest role path differs')
    arc=a.verify_artifact(root,record)
    a.require(arc=={'bytes':7018,'sha256':'47a3f1e326faea3ba7b029baf8eae4010afaa444ecc9538ca7ef3f6e9f505150'}
       and len(record['members'])==2,'selected nonblocking native machine archive/object identity differs')
    raw=a.read_regular(root,NONBLOCK_MANIFEST)[0];lines=raw.decode('utf-8').splitlines()
    a.require(len(lines)>=4 and lines[:3]==[
       'trnm-socket-nonblocking-selfhost-v1','compiler 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54',
       'archive 7018 47a3f1e326faea3ba7b029baf8eae4010afaa444ecc9538ca7ef3f6e9f505150'],
       'selected nonblocking manifest actual compiler/machine archive differs')
    sources={}
    for line in lines[3:]:
        match=re.fullmatch(r'source ([0-9]+) ([0-9a-f]{64}) (.+)',line)
        a.require(match is not None,'malformed selected nonblocking source row')
        size,sha,n=match.groups();a.safe_path(n);a.require(n not in sources,'duplicate nonblocking source row')
        sources[n]={'bytes':int(size),'sha256':sha}
    a.require(list(sources)==sorted(sources) and set(sources)==NONBLOCK_SOURCES,'selected nonblocking canonical source roster differs')
    names=verify_current_sources(root,sources,expected_map,{NONBLOCK_ARCHIVE,NONBLOCK_MANIFEST})
    return names|{NONBLOCK_ARCHIVE,NONBLOCK_MANIFEST}

def current_worker_dynamic(root,raw,producer_root,package,generated,target_root=None):
    # V3's historical resolver is immutable and names its historical v2 linker
    # scripts. V5 admits only the two actual v4 target copies, not a broad
    # external source allowance.
    if not generated:
        a.require(target_root is None,"unexpected target locator")
        paths,env=a.dynamic_paths(raw,producer_root,package);return paths,env,()
    a.require(package==WORKER_AGENT.rsplit('/',1)[0] and type(target_root) is str
        and len(generated)==2 and {r['source'] for r in generated.values()}==set(LINKERS.values()),
        "exact Worker-agent v4 generated linker roster required")
    producer=Path(producer_root);target=Path(target_root)
    a.require(producer.is_absolute() and target.is_absolute() and producer.resolve()==producer
        and target.resolve()==target and target.is_dir() and target!=producer
        and not target.is_relative_to(producer) and not producer.is_relative_to(target),
        "external target must be separate canonical directory")
    records={}
    for rel,row in generated.items():
        a.safe_path(rel);a.require(set(row)=={'source','identity'} and row['source'] in LINKERS.values(),
           "unknown generated linker source")
        a.pin(row['identity']);label=next(k for k,p in LINKERS.items() if p==row['source'])
        suffix=label+'_'+row['identity']['sha256'][:16]+'.ld'
        a.require(re.fullmatch(r"debug/build/trnm-worker-task-state-boundary-[0-9a-f]{16}/out/"+re.escape(suffix),rel),
            "unknown generated target path")
        records[str(target/rel)]=(rel,row)
    names=set();env=set();observed=set()
    for line in raw.decode('utf-8').splitlines():
        match=re.fullmatch(r"cargo::?rerun-if-changed=(.*)",line)
        if match:
            path=match[1]
            if path in records:
                rel,row=records[path];t=a.read_regular(target,rel)[0];s=a.read_regular(root,row['source'])[0]
                a.require(a.identity(t)==row['identity'] and t==s,"generated current v4 linker bytes differ")
                observed.add(rel)
            else:names.add(a.resolve_rerun(producer_root,package,path))
        match=re.fullmatch(r"cargo::?rerun-if-env-changed=(.*)",line)
        if match:
            a.require(re.fullmatch("[A-Za-z_][A-Za-z0-9_]*",match[1]) is not None,"invalid dynamic env")
            env.add(match[1])
    a.require(observed==set(generated),"missing reviewed current generated linker artifact")
    return tuple(sorted(names)),tuple(sorted(env)),tuple(sorted(observed))

DYNAMIC_ROLES={'worker-agent':WORKER_AGENT,'worker-boundary':WORKER_BOUNDARY,
               'transport-tcp':M04,'transport-nonblock':M04,'transport-nodelay':M04,'transport-peer':M04,'transport-timeout':M04,'transport-combined':M04,'da':DA_BUILD}

def verify_dynamic(root,rows,locators,expected_map,da_mode,transport_roles):
    a.require(da_mode in ('fresh','prior-machine-source-only'),'DA open scope must be explicit')
    a.require(transport_roles=={'transport-tcp','transport-nonblock','transport-nodelay','transport-peer','transport-timeout','transport-combined'},
        'all five explicit transport profiles and combined current selector require actual raw output')
    required={'worker-agent','worker-boundary'}|transport_roles|({'da'} if da_mode=='fresh' else set())
    a.require(set(rows)==set(locators)==required,"actual dynamic Cargo build-entry/profile roster differs")
    names=set()
    for role,row in rows.items():
        name=DYNAMIC_ROLES[role]
        a.require(set(row)=={'build_script','paths','env','cfgs','link_libs','rerun_line_count','raw','generated'} and row['build_script']==name,'dynamic row or build-entry role differs')
        generated=row['generated']
        if role!='worker-agent':a.require(not generated,"unknown generated outside Worker-agent")
        else:a.require(len(generated)==2,"current Worker-agent generated linker pair missing")
        item=locators[role];a.require(set(item)==({'producer_root','output'}|({'target_root'} if generated else set())),"dynamic locator shape")
        p=Path(item['output']).absolute();raw=a.read_regular(p.parent,p.name)[0]
        a.require(a.identity(raw)==row['raw'],"actual dynamic raw output identity differs")
        paths,env,seen=current_worker_dynamic(root,raw,item['producer_root'],name.rsplit('/',1)[0],generated,item.get('target_root'))
        cfgs=sorted({match[1] for line in raw.decode('utf-8').splitlines() if (match:=re.fullmatch(r"cargo::?rustc-cfg=(.*)",line))})
        libs=sorted({match[1] for line in raw.decode('utf-8').splitlines() if (match:=re.fullmatch(r'cargo::?rustc-link-lib=(.*)',line))})
        rerun_count=sum(bool(re.fullmatch(r'cargo::?rerun-if-changed=(.*)',line)) for line in raw.decode('utf-8').splitlines())
        a.require(list(paths)==row['paths'] and list(env)==row['env'] and cfgs==row['cfgs'] and libs==row['link_libs'] and rerun_count==row['rerun_line_count'] and set(seen)==set(generated),
            "actual dynamic path/env/selected cfg roster differs")
        if role.startswith('transport-'):
            want={'transport-tcp':{'tcp_frame'},'transport-nonblock':{'socket_nonblocking'},'transport-nodelay':{'socket_nodelay'},'transport-peer':{'socket_peer_addr'},'transport-timeout':{'socket_timeout'},'transport-combined':{'tcp_frame','socket_nonblocking','socket_nodelay','socket_peer_addr','socket_timeout'}}[role]
            actual={label for label in ('tcp_frame','socket_nonblocking','socket_nodelay','socket_peer_addr','socket_timeout') if label+'_hia' in cfgs}
            actual_libs={label for label in ('tcp_frame','socket_nonblocking','socket_nodelay','socket_peer_addr','socket_timeout') if 'static=trnm_'+label+'_selfhost' in libs}
            a.require(actual==actual_libs==want,'actual selected transport feature cfg/link role differs')
        names.update(paths);names.update(v['source'] for v in generated.values())
        if role=='worker-boundary':
            a.require({p for rec in WORKER_ARCHIVES.values() for p in (rec['path'],rec['receipt'])}<=set(paths),
                'current selected Worker raw dynamic output omits active archive/manifest source path')
    a.require(names<=set(expected_map),"dynamic current source absent from explicit caller union")
    for n in names:a.require(a.identity(a.read_regular(root,n)[0])==expected_map[n],"dynamic current source bytes differ")
    return names

def verify_cli(root,record,parent,expected_map,review):
    a.require(record['lock']['path']==CLI_LOCK and record['binding']['path']==CLI_BINDING,"current journal CLI exact lock/binding paths differ")
    lock_raw=a.read_regular(root,CLI_LOCK)[0];binding_raw=a.read_regular(root,CLI_BINDING)[0]
    a.require(a.identity(lock_raw)==record['lock']['identity'] and a.identity(binding_raw)==record['binding']['identity'],"current journal CLI lock/binding bytes differ")
    lock=a.json_exact(lock_raw);binding=a.json_exact(binding_raw)
    a.require(binding=={'schema':CLI_BINDING_SCHEMA,'lock':a.identity(lock_raw)},"journal CLI binding does not bind actual lock")
    a.require(set(lock)=={'schema','parent_commit','sources','build_sources','producer_manifests','frozen_helpers','ordinary_native_symbols','import_free_objects','predecessor_lock','reviewed_delta'}
      and lock['schema']==CLI_SCHEMA and lock['parent_commit']==parent,"journal CLI lock exact namespace/parent differs")
    a.require(lock['predecessor_lock']==OLD_CLI_LOCK_ID and a.identity(a.read_regular(root,OLD_CLI_LOCK)[0])==OLD_CLI_LOCK_ID,
        "journal CLI historical exact V1 lock identity differs")
    old=a.json_exact(a.read_regular(root,OLD_CLI_LOCK)[0]);old_sources=old['sources'];sources=lock['sources']
    a.require(type(sources) is dict and set(old_sources)<=set(sources) and len(old_sources)==980,"journal CLI predecessor source roster lost")
    changed={n for n in old_sources if old_sources[n]!=sources[n]}
    a.require(changed==set(old_sources)&set(review['modified']),"journal CLI existing changed source roster not exact reviewed")
    for n in changed:
        a.require(old_sources[n]==review['modified'][n]['before'] and sources[n]==review['modified'][n]['after'],
           "journal CLI old/current source transition differs")
    a.require(len(sources)==record['source_count'] and len(lock['build_sources'])==record['build_source_count']
       and len(lock['frozen_helpers'])==record['frozen_helper_count'] and len(lock['ordinary_native_symbols'])==record['native_symbol_count']
       and len(lock['import_free_objects'])==record['import_free_object_count'],"journal CLI exact current native/source roster differs")
    a.require(set(lock['producer_manifests'])=={r['receipt'] for r in WORKER_ARCHIVES.values()},"current CLI nine exact producer manifests differ")
    for group in ('build_sources','frozen_helpers'):
        a.require(all(n in sources and sources[n]==p for n,p in lock[group].items()),"journal CLI subgroup not bound")
    a.pin(lock['reviewed_delta'])
    a.require(set(lock['producer_manifests'])<=set(sources),"current CLI producer manifest unbound")
    names=verify_current_sources(root,sources,expected_map,{CLI_LOCK,CLI_BINDING,record['report']['path']})
    report=a.read_regular(root,record['report']['path'])[0];j=a.json_exact(report)
    a.require(a.identity(report)==record['report']['identity'] and all(k in j and j[k]==p for k,p in record['report']['fields'].items()),
       "current journal CLI independent actual report differs")
    a.require(j['schema']=='trnm.worker-journal-extent-wave11-combined-3c6d-qualification.v1' and j['status']=='PASS'
              and j['actual_parent']['commit']==parent and all(j[k] is False for k in (
                'whole_worker_native','whole_chain_native','production_activation','retirement_accepted','cross_target_qualification','node_integration_complete')),
              'fresh current Worker V4 report authority/scope differs')
    cli=j['actual_cli'];ordinary=j['ordinary_worker']
    a.require(cli['actual_invocations']==cli['global_raw_readback']['actual_invocations']==556
              and cli['global_raw_readback']['status']=='PASS' and cli['source_lock']==a.identity(lock_raw)
              and cli['source_binding']==a.identity(binding_raw) and cli['source_count']==len(sources)
              and cli['build_source_count']==len(lock['build_sources']) and cli['producer_manifest_count']==9
              and cli['declared_actual_native_symbols']==43 and cli['frozen_helper_count']==9,
              'fresh current Worker V4 actual CLI count/source/readback differs')
    a.require(ordinary['default_all_targets_tests_passed']==427 and ordinary['selected_all_targets_tests_passed']==501
              and ordinary['default_clippy_strict']==ordinary['selected_clippy_strict']=='PASS'
              and ordinary['native_symbol_count']==43 and ordinary['complete_linked_import_free_text_count']==32,
              'fresh current Worker V4 native/runtime scope differs')
    return names|{CLI_LOCK,CLI_BINDING,record['report']['path'],OLD_CLI_LOCK}

M04_PROFILES={'tcp': {'stem': 'tcp_frame', 'schema': 'trnm-tcp-frame-selfhost-v1', 'archive': {'bytes': 17182, 'sha256': 'b16f1edf019c8d53f203ceb0ba26bc57c62a64db973241ac5fe856eed641f676'}, 'sources': ['hia/components.json', 'hia/platform/tcp_frame_io_v1/CONTRACT.md', 'hia/platform/tcp_frame_io_v1/PUBLIC_CLIENT_WRITE.md', 'hia/platform/tcp_frame_io_v1/consumer_publish.py', 'hia/platform/tcp_frame_io_v1/frame_io.rs', 'hia/platform/tcp_frame_io_v1/ingress-original-exact.rs', 'hia/platform/tcp_frame_io_v1/ingress-slow-original-exact.rs', 'hia/platform/tcp_frame_io_v1/linux_x64.S', 'hia/platform/tcp_frame_io_v1/public-client-write-actual.rs', 'hia/platform/tcp_frame_io_v1/public_v2-client-write-original.rs', 'hia/platform/tcp_frame_io_v1/public_v3-client-write-original.rs', 'hia/platform/tcp_frame_io_v1/qualify.py', 'hia/platform/tcp_frame_io_v1/qualify_public_client_write.py', 'hia/platform/tcp_frame_io_v1/step.hepta', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-pon-node/Cargo.toml', 'trillionnium/crates/trnm-pon-node/src/ingress.rs', 'trillionnium/crates/trnm-pon-node/src/ingress/public_v2.rs', 'trillionnium/crates/trnm-pon-node/src/ingress/public_v3.rs', 'trillionnium/crates/trnm-transport/Cargo.toml', 'trillionnium/crates/trnm-transport/build.rs', 'trillionnium/crates/trnm-transport/src/lib.rs', 'trillionnium/crates/trnm-transport/src/tcp_frame.rs']}, 'nonblock': {'stem': 'socket_nonblocking', 'schema': 'trnm-socket-nonblocking-selfhost-v1', 'archive': {'bytes': 7018, 'sha256': '47a3f1e326faea3ba7b029baf8eae4010afaa444ecc9538ca7ef3f6e9f505150'}, 'sources': ['hia/components.json', 'hia/platform/socket_nonblocking_v1/CONSUMER.md', 'hia/platform/socket_nonblocking_v1/CONTRACT.md', 'hia/platform/socket_nonblocking_v1/abi_check.c', 'hia/platform/socket_nonblocking_v1/consumer_publish.py', 'hia/platform/socket_nonblocking_v1/ingress-callers-original.txt', 'hia/platform/socket_nonblocking_v1/linux_x64.S', 'hia/platform/socket_nonblocking_v1/qualify.py', 'hia/platform/socket_nonblocking_v1/rust-std-set-nonblocking-exact.rs', 'hia/platform/socket_nonblocking_v1/socket_nonblocking.rs', 'hia/platform/socket_nonblocking_v1/step.hepta', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-pon-node/Cargo.toml', 'trillionnium/crates/trnm-pon-node/src/ingress.rs', 'trillionnium/crates/trnm-transport/Cargo.toml', 'trillionnium/crates/trnm-transport/build.rs', 'trillionnium/crates/trnm-transport/build_socket_nonblocking.rs', 'trillionnium/crates/trnm-transport/src/lib.rs', 'trillionnium/crates/trnm-transport/src/socket_nonblocking.rs']}, 'nodelay': {'stem': 'socket_nodelay', 'schema': 'trnm-socket-nodelay-selfhost-v1', 'archive': {'bytes': 7582, 'sha256': '21e2454b87dbd2d3061d3ec8491ac7a0f089b6087d6ad8f07ec34558101cae66'}, 'sources': ['hia/components.json', 'hia/platform/socket_nodelay_v1/CONSUMER.md', 'hia/platform/socket_nodelay_v1/CONTRACT.md', 'hia/platform/socket_nodelay_v1/abi_check.c', 'hia/platform/socket_nodelay_v1/consumer_publish.py', 'hia/platform/socket_nodelay_v1/guards.rs', 'hia/platform/socket_nodelay_v1/ingress-callers-original.txt', 'hia/platform/socket_nodelay_v1/linux_x64.S', 'hia/platform/socket_nodelay_v1/rust-std-cvt-exact.rs', 'hia/platform/socket_nodelay_v1/rust-std-nodelay-exact.rs', 'hia/platform/socket_nodelay_v1/rust-std-setsockopt-exact.rs', 'hia/platform/socket_nodelay_v1/socket_nodelay.rs', 'hia/platform/socket_nodelay_v1/std-source-identities.json', 'hia/platform/socket_nodelay_v1/step.hepta', 'hia/platform/socket_nodelay_v1/verify_original.py', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-pon-node/Cargo.toml', 'trillionnium/crates/trnm-pon-node/src/ingress.rs', 'trillionnium/crates/trnm-transport/Cargo.toml', 'trillionnium/crates/trnm-transport/build.rs', 'trillionnium/crates/trnm-transport/build_socket_nodelay.rs', 'trillionnium/crates/trnm-transport/src/lib.rs', 'trillionnium/crates/trnm-transport/src/socket_nodelay.rs']}, 'peer': {'stem': 'socket_peer_addr', 'schema': 'trnm-socket-peer-addr-selfhost-v1', 'archive': {'bytes': 10800, 'sha256': 'efe5dd29debb87f19237fb17de45b67304213ac5471a2d9d6990e8a70cce0a59'}, 'sources': ['hia/components.json', 'hia/platform/socket_peer_addr_v1/CONSUMER.md', 'hia/platform/socket_peer_addr_v1/CONTRACT.md', 'hia/platform/socket_peer_addr_v1/abi_check.c', 'hia/platform/socket_peer_addr_v1/consumer_publish.py', 'hia/platform/socket_peer_addr_v1/external_guards.rs', 'hia/platform/socket_peer_addr_v1/ingress-caller-original.txt', 'hia/platform/socket_peer_addr_v1/linux_x64.S', 'hia/platform/socket_peer_addr_v1/original-binding.json', 'hia/platform/socket_peer_addr_v1/replay.rs', 'hia/platform/socket_peer_addr_v1/socket_peer_addr.rs', 'hia/platform/socket_peer_addr_v1/stdlib-conversion-original.rs', 'hia/platform/socket_peer_addr_v1/stdlib-cvt-original.rs', 'hia/platform/socket_peer_addr_v1/stdlib-ipv4-original.rs', 'hia/platform/socket_peer_addr_v1/stdlib-ipv6-original.rs', 'hia/platform/socket_peer_addr_v1/stdlib-peer-original.rs', 'hia/platform/socket_peer_addr_v1/stdlib-sockname-original.rs', 'hia/platform/socket_peer_addr_v1/stdlib-v4-original.rs', 'hia/platform/socket_peer_addr_v1/stdlib-v6-original.rs', 'hia/platform/socket_peer_addr_v1/step.hepta', 'hia/platform/socket_peer_addr_v1/verify_original.py', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-pon-node/Cargo.toml', 'trillionnium/crates/trnm-pon-node/src/ingress.rs', 'trillionnium/crates/trnm-transport/Cargo.toml', 'trillionnium/crates/trnm-transport/build.rs', 'trillionnium/crates/trnm-transport/build_socket_peer_addr.rs', 'trillionnium/crates/trnm-transport/src/lib.rs', 'trillionnium/crates/trnm-transport/src/socket_peer_addr.rs']}, 'timeout': {'stem': 'socket_timeout', 'schema': 'trnm-socket-timeout-selfhost-v1', 'archive': {'bytes': 12406, 'sha256': 'ab3739b8d2128d32bc7fe08d071c03c9f8be3b50fb7b5ce710649bcef219514a'}, 'sources': ['hia/components.json', 'hia/platform/socket_timeout_v1/CONSUMER.md', 'hia/platform/socket_timeout_v1/CONTRACT.md', 'hia/platform/socket_timeout_v1/abi_check.c', 'hia/platform/socket_timeout_v1/consumer_publish.py', 'hia/platform/socket_timeout_v1/ingress-callers-original.txt', 'hia/platform/socket_timeout_v1/linux_x64.S', 'hia/platform/socket_timeout_v1/qualify.py', 'hia/platform/socket_timeout_v1/rust-std-cvt-exact.rs', 'hia/platform/socket_timeout_v1/rust-std-timeout-exact.rs', 'hia/platform/socket_timeout_v1/rust-std-timeout-forwarding-and-setsockopt-exact.rs', 'hia/platform/socket_timeout_v1/rust-std-zero-timeout-exact.rs', 'hia/platform/socket_timeout_v1/socket_timeout.rs', 'hia/platform/socket_timeout_v1/std-source-identities.json', 'hia/platform/socket_timeout_v1/step.hepta', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-pon-node/Cargo.toml', 'trillionnium/crates/trnm-pon-node/src/ingress.rs', 'trillionnium/crates/trnm-transport/Cargo.toml', 'trillionnium/crates/trnm-transport/build.rs', 'trillionnium/crates/trnm-transport/build_socket_timeout.rs', 'trillionnium/crates/trnm-transport/src/lib.rs', 'trillionnium/crates/trnm-transport/src/socket_timeout.rs']}}
def static_manifest(root,record,expected,expected_map):
    arc=a.verify_artifact(root,record)
    a.require(arc==expected['archive'],'native independent archive identity differs: '+record['path'])
    raw=a.read_regular(root,record['receipt']['path'])[0]
    rows=raw.decode('utf-8').splitlines()
    a.require(rows[:3]==[expected['schema'],
         'compiler 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54',
         'archive '+str(arc['bytes'])+' '+arc['sha256']], 'native independent static manifest header differs')
    sources={}
    for row in rows[3:]:
        match=re.fullmatch(r'source ([0-9]+) ([0-9a-f]{64}) (.+)',row)
        a.require(match is not None,'invalid independent static source record')
        size,sha,n=match.groups();a.safe_path(n);a.require(n not in sources,'duplicate independent static source')
        sources[n]={'bytes':int(size),'sha256':sha}
    a.require(list(sources)==expected['sources'],'complete exact independent native source roster differs')
    return verify_current_sources(root,sources,expected_map,{record['path'],record['receipt']['path']})|{record['path'],record['receipt']['path']}

def verify_transport(root,records,previous,expected_map):
    a.require(set(records)==set(M04_PROFILES),'exact five selected M04 artifact roles differ')
    names=set()
    for role,record in records.items():
        spec=M04_PROFILES[role];prefix='trillionnium/crates/trnm-transport/native/'+spec['stem']+'_selfhost.'
        a.require(record['path']==prefix+'hex' and record['receipt']['path']==prefix+'manifest','exact selected transport artifact path differs')
        if role in ('tcp','nonblock'):
            a.require(all(record[k]==previous[role][k] for k in ('path','encoded','archive','members')),
                      'retained prior transport machine bytes changed')
        names.update(static_manifest(root,record,spec,expected_map))
    return names

M04_CURRENT_REPORT='hia/qualification/socket-platform-wave11-combined-3c6d-dot/report.json'
M04_PEER_RACE_REPORT='hia/qualification/chain-socket-peer-addr-selected-fd-lifetime-wave11/observation.json'
M04_CURRENT_PROFILE_COUNTS={'all-five-test':29,'default-test':13,'nodelay-test':16,'nonblock-test':16,'peer-test':19,
                            'quad-test':25,'tcp-test':13,'timeout-test':17,'triple-test':19}
M04_CURRENT_DYNAMIC_COUNTS={'tcp':27,'nonblock':23,'nodelay':27,'peer':33,'timeout':27,'all-five':137}
def verify_m04_current_report(root,scope,expected_map,locators,parent,parent_tree):
    from collections import Counter
    raw=a.read_regular(root,M04_CURRENT_REPORT)[0];j=a.json_exact(raw)
    a.require(j['schema']=='trnm.socket-platform-wave11-combined-3c6d-qualification.v1'
              and j['status']=='PASS_CURRENT_M04_SCOPED' and j['parent_commit']==parent
              and j['parent_tree']==parent_tree and j['ordinary_profile_passes']==M04_CURRENT_PROFILE_COUNTS
              and j['strict_all_five'] is True and j['strict_default'] is True
              and all(j[k] is False for k in ('physical_arm64_qualified','production_activation','retirement_accepted','whole_node_qualified')),
              'M04 exact current ordinary qualification scope differs')
    a.require(j['parallel_peer_and_all_five']=={'actual_runs':20,'all_tests_passed':480,'failed_runs':0}
              and j['prior_root_parallel_failed_peer_test']['pass']==18 and j['prior_root_parallel_failed_peer_test']['fail']==1
              and j['prior_root_parallel_failed_peer_test']['scope']=='test-only integer descriptor lifetime race',
              'M04 current peer FD-lifetime failure/repaired actual controls differ')
    peer=j['independent_peer_race_evidence'];a.require(peer['path']==M04_PEER_RACE_REPORT
              and a.identity(a.read_regular(root,M04_PEER_RACE_REPORT)[0])=={k:peer[k] for k in ('bytes','sha256')},
              'M04 current peer independent actual evidence differs')
    names={M04_CURRENT_REPORT,M04_PEER_RACE_REPORT}
    a.require(set(j['archives'])=={x['stem'] for x in M04_PROFILES.values()},'M04 current report exact archive role count differs')
    for role,spec in M04_PROFILES.items():
        rec=scope['transport'][role];observed=j['archives'][spec['stem']]
        a.require(observed['archive']==rec['archive'] and observed['encoded']==rec['encoded']
                  and observed['manifest']==rec['receipt']['identity'] and list(observed['source_pins'])==spec['sources'],
                  'M04 current report native archive/manifest/source identities differ '+role)
        names.update(verify_current_sources(root,observed['source_pins'],expected_map))
    a.require(set(j['raw_roles'])==set(M04_CURRENT_DYNAMIC_COUNTS),'M04 current actual raw profile roster differs')
    for label,count in M04_CURRENT_DYNAMIC_COUNTS.items():
        role='transport-'+('combined' if label=='all-five' else label);row=scope['dynamic_inputs'][role];loc=locators[role]
        report=j['raw_roles'][label]
        a.require(set(loc)=={'producer_root','output','cargo_output'},'M04 current actual Cargo producer locator fields differ')
        cargo_p=Path(loc['cargo_output']);cargo=a.read_regular(cargo_p.parent,cargo_p.name)[0]
        a.require(a.identity(cargo)==report['raw'],'M04 actual Cargo JSON stream differs '+role)
        records=[a.json_exact(line.encode()) for line in cargo.decode('utf-8').splitlines()]
        kinds=dict(Counter(x['reason'] for x in records));package=loc['producer_root']+'/trillionnium/crates/trnm-transport'
        actual=[x for x in records if x['reason']=='build-script-executed' and x['package_id']=='path+file://'+package+'#0.1.0']
        a.require(len(records)==report['records'] and kinds==report['record_types'] and len(actual)==1
                  and sum(x['reason']=='build-finished' and x['success'] is True for x in records)==1,
                  'M04 raw actual Cargo selected build records differ '+role)
        record=actual[0];out=Path(record['out_dir']).parent/'output'
        a.require(out==Path(loc['output']) and sorted(record['cfgs'])==row['cfgs']==sorted(report['cfgs'])
                  and sorted(record['linked_libs'])==row['link_libs']==sorted(report['linked_libs']),
                  'M04 current raw Cargo build-script output identity/selected cfg differs '+role)
        output=a.read_regular(out.parent,out.name)[0]
        a.require(a.identity(output)==row['raw']==report['build_output'],'M04 current actual build output commitment differs '+role)
        observed=[]
        for line in output.decode('utf-8').splitlines():
            match=re.fullmatch(r'cargo::?rerun-if-changed=(.*)',line)
            if not match:continue
            n=a.resolve_rerun(loc['producer_root'],'trillionnium/crates/trnm-transport',match[1])
            current=a.identity(a.read_regular(root,n)[0]);producer=a.identity(a.read_regular(Path(loc['producer_root']),n)[0])
            a.require(n in expected_map and current==expected_map[n]==producer,'M04 actual current dynamic source mismatch '+n)
            observed.append({'path':n,**current});names.add(n)
        a.require(len(observed)==count==row['rerun_line_count'] and observed==report['rerun_rows'],
                  'M04 exact ordered actual dynamic source rows differ '+role)
    return names

DA_CURRENT_REPORT='hia/qualification/da-manifest-wave11-combined-3c6d-dot/report.json'
def verify_da_current_report(root,scope,expected_map,loc,parent,parent_tree,archive):
    from collections import Counter
    rec=scope['da']['report'];a.require(rec['path']==DA_CURRENT_REPORT,'exact current DA manifest report path differs')
    raw=check_rec(root,rec,DA_CURRENT_REPORT);j=a.json_exact(raw)
    a.require(all(j.get(k)==v for k,v in rec['fields'].items()) and j['schema']=='trnm.da-manifest-wave11-combined-3c6d-qualification.v1'
              and j['status']=='PASS_CURRENT_MANIFEST_SCOPE' and j['parent_commit']==parent and j['parent_tree']==parent_tree
              and j['ordinary_default_cli_tests']==1 and j['ordinary_default_bin_manifest_unit_tests']==0
              and j['ordinary_selected_cli_tests']==1 and j['ordinary_selected_unit_tests']==1
              and j['ordinary_default_strict_clippy'] is True and j['ordinary_selected_strict_clippy'] is True
              and all(j[k] is False for k in ('production_activation','retirement_accepted','whole_node_qualified')),
              'fresh current DA ordinary default/selected scoped receipt differs')
    a.require(j['static_artifacts']['libtrnm_manifest_hash32_hia.a']==[archive['bytes'],archive['sha256']],
              'fresh DA actual static archive differs')
    a.require(set(loc)=={'producer_root','output','cargo_output'},'DA exact current raw locator differs')
    cp=Path(loc['cargo_output']);cargo=a.read_regular(cp.parent,cp.name)[0];r=j['raw_build']
    a.require(a.identity(cargo)==r['raw'],'DA actual current Cargo stream differs')
    records=[a.json_exact(l.encode()) for l in cargo.decode().splitlines()]
    kind=dict(Counter(x['reason'] for x in records))
    pkg='trillionnium/crates/trnm-data-availability'
    selected=[x for x in records if x['reason']=='build-script-executed' and x['package_id']=='path+file://'+loc['producer_root']+'/'+pkg+'#0.1.0']
    a.require(len(records)==r['records'] and kind==r['record_types'] and len(selected)==1 and
              sum(x['reason']=='build-finished' and x['success'] is True for x in records)==1,
              'DA exact current Cargo selected build records differ')
    selected=selected[0];out=Path(selected['out_dir']).parent/'output';row=scope['dynamic_inputs']['da']
    a.require(out==Path(loc['output']) and selected['cfgs']==r['cfgs']==row['cfgs']==[]
              and selected['linked_libs']==r['linked_libs']==row['link_libs']==[],
              'DA exact current selected build output path/ordinary link scope differs')
    output=a.read_regular(out.parent,out.name)[0];a.require(a.identity(output)==r['build_output']==row['raw'],
              'DA current actual selected build output identity differs')
    observed=[];links=[];names={DA_CURRENT_REPORT}
    for line in output.decode().splitlines():
        match=re.fullmatch(r'cargo::?rerun-if-changed=(.*)',line)
        if match:
            n=a.resolve_rerun(loc['producer_root'],pkg,match[1]);current=a.identity(a.read_regular(root,n)[0])
            a.require(n in expected_map and current==expected_map[n]==a.identity(a.read_regular(Path(loc['producer_root']),n)[0]),
                      'DA current source identity differs '+n)
            observed.append({'path':n,**current});names.add(n)
        match=re.fullmatch(r'cargo::?rustc-link-arg-bin=(.+)=(.+)',line)
        if match:links.append(match.groups())
    a.require(len(observed)==10==row['rerun_line_count'] and observed==r['rerun_rows'],
              'DA exact ordered 10-source actual current dynamic roster differs')
    a.require(len(links)==1 and links[0][0]==r['native_link_bin']=='trnm-cell'
              and Path(links[0][1]).parent==Path(selected['out_dir']),
              'DA current native link is not exclusively trnm-cell')
    linked=Path(links[0][1]);a.require(linked.name=='libtrnm_manifest_hash32_hia.a'
              and a.identity(a.read_regular(linked.parent,linked.name)[0])==r['native_archive']==archive,
              'DA exact current bin-linked native archive differs')
    return names

M15_BUILD='trillionnium/crates/trnm-sqlite-io-boundary/build.rs'
M15_ARCHIVE='trillionnium/crates/trnm-sqlite-io-boundary/native/reserve_growth_selfhost.hex'
M15_MANIFEST='trillionnium/crates/trnm-sqlite-io-boundary/native/reserve_growth_selfhost.manifest'
M15_GENERATED_PRIOR=frozenset('trillionnium/crates/trnm-sqlite-io-boundary/native/'+n for n in (
    'node_init_io_binding.rs','node_init_io_selfhost.manifest.json','node_init_io_selfhost.hex'))
M15_EXTERNAL={
    'sqlite3/sqlite3.c':{'bytes':9582521,'sha256':'0c657666d819f261cc4007526ad57e1669de9949df7a8ea847aa284a2bf0ee52'},
    'build.rs':{'bytes':35413,'sha256':'769b31370a41aa722e1d5a530012432c985bb142eab34d095481ffd1a3436e1b'}}
M15_SPEC={
 'schema':'trnm-sqlite-reserve-growth-selfhost-v1',
 'archive':{'bytes':9400,'sha256':'5a590c281c0100b886245ecaca124d7ef35be67ebfd54013c5578f3c3c141503'},
 'sources':sorted((
'hia/components.json','hia/platform/sqlite_reserve_growth_v1/CONTRACT.md','hia/platform/sqlite_reserve_growth_v1/build_static.py',
'hia/platform/sqlite_reserve_growth_v1/original_oracle.rs','hia/platform/sqlite_reserve_growth_v1/qualify.py',
'hia/platform/sqlite_reserve_growth_v1/step.hepta','hia/toolchain.lock.json','hia/tools/toolchain.py','trillionnium/Cargo.lock',
'trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml','trillionnium/crates/trnm-sqlite-io-boundary/build.rs',
'trillionnium/crates/trnm-sqlite-io-boundary/build_reserve_growth.rs','trillionnium/crates/trnm-sqlite-io-boundary/src/ledger.rs',
'trillionnium/crates/trnm-sqlite-io-boundary/src/ledger_selected.rs','trillionnium/crates/trnm-sqlite-io-boundary/src/ledger_selected_tests.rs',
'trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs','trillionnium/crates/trnm-sqlite-io-boundary/src/vfs.rs'))}
M15_REPORT='hia/qualification/sqlite-reserve-growth-wave11-37a-dot/report.json'
M15_CURRENT_REPORT='hia/qualification/sqlite-reserve-growth-wave11-combined-3c6d-dot/report.json'

def resolve_m15_actual_dynamic(root,raw,locator,old_outputs):
    a.require(set(locator)=={'producer_root','output','sqlite_registry_root','cargo_output'},'exact persistent raw locator fields')
    producer=Path(locator['producer_root']);external=Path(locator['sqlite_registry_root'])
    a.require(producer.is_absolute() and producer.resolve()==producer and external.is_absolute() and external.resolve()==external
              and external.name=='libsqlite3-sys-0.39.1' and not external.is_relative_to(producer),
              'exact bundled SQLite registry witness root required')
    package=M15_BUILD.rsplit('/',1)[0]
    names=set();prior={};outside={};env=set();cfg=set();libs=set();total=0;ordered_rows=[]
    for line in raw.decode('utf-8').splitlines():
        x=re.fullmatch(r'cargo::?rerun-if-changed=(.*)',line)
        if x:
            total+=1;value=Path(x[1])
            if value.is_absolute() and value.is_relative_to(external):
                rel=value.relative_to(external).as_posix()
                a.require(rel in M15_EXTERNAL,'unreviewed outside bundled SQLite witness')
                data=a.read_regular(external,rel)[0]
                a.require(a.identity(data)==M15_EXTERNAL[rel],'bundled SQLite pinned actual external bytes differ')
                outside[rel]=outside.get(rel,0)+1
                ordered_rows.append({'kind':'locked-registry','path':'libsqlite3-sys-0.39.1/'+rel,**a.identity(data)})
            else:
                rel=a.resolve_rerun(str(producer),package,x[1])
                if rel in M15_GENERATED_PRIOR:
                    data=a.read_regular(producer,rel)[0]
                    a.require(data==old_outputs[rel][0],'raw prepublication M15 prior Node generated rerun bytes differ')
                    prior[rel]=a.identity(data)
                    ordered_rows.append({'kind':'repository','path':rel,**a.identity(data)})
                else:
                    a.require(rel not in a.GENERATED,'new Node publication entered independent source cycle')
                    names.add(rel)
                    data=a.read_regular(producer,rel)[0]
                    a.require(a.identity(a.read_regular(root,rel)[0])==a.identity(data),'persistent current producer/source drift '+rel)
                    ordered_rows.append({'kind':'repository','path':rel,**a.identity(data)})
        x=re.fullmatch(r'cargo::?rerun-if-env-changed=(.*)',line)
        if x:env.add(x[1])
        x=re.fullmatch(r'cargo::?rustc-cfg=(.*)',line)
        if x:cfg.add(x[1])
        x=re.fullmatch(r'cargo::?rustc-link-lib=(.*)',line)
        if x:libs.add(x[1])
    a.require(set(prior)==M15_GENERATED_PRIOR and outside=={n:2 for n in M15_EXTERNAL},
              'exact old Node generated and bundled external rerun roster differs')
    a.require(cfg=={'sqlite_reserve_growth_hia','trnm_sqlite_layout_witness'}
             and libs=={'static=trnm_sqlite_reserve_growth_selfhost','static=trnm_sqlite_layout_witness'}
             and 'TRNM_SQLITE_RESERVE_GROWTH_PROFILE' in env,'actual reserve-only explicit selected role differs')
    a.require(set(M15_SPEC['sources'])|{M15_ARCHIVE,M15_MANIFEST,
              'trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs',
              'trillionnium/crates/trnm-sqlite-io-boundary/build_loader_paths.rs',
              'trillionnium/crates/trnm-sqlite-io-boundary/unix_layout_witness.c'}==names and total==30,
              'actual reserve-only exact raw source roster differs')
    return {'paths':sorted(names),'env':sorted(env),'cfgs':sorted(cfg),'link_libs':sorted(libs),
            'rerun_line_count':total,'raw':a.identity(raw),'ordered_rows':ordered_rows,'retained_prior_node_outputs':prior,
            'external_bundled_sqlite':{n:{'identity':M15_EXTERNAL[n],'rerun_count':outside[n]} for n in sorted(outside)}}

def verify_persistent(root,record,expected_map,locator,old_outputs,parent):
    a.require(set(record)=={'artifact','report','current_report','dynamic'},'exact persistent scope role fields differ')
    art=record['artifact'];a.require(art['path']==M15_ARCHIVE and art['receipt']['path']==M15_MANIFEST,'persistent independent archive paths differ')
    names=static_manifest(root,art,M15_SPEC,expected_map)
    report=record['report'];a.require(report['path']==M15_REPORT,'exact persistent independent actual report path')
    report_raw=a.read_regular(root,M15_REPORT)[0];j=a.json_exact(report_raw)
    a.require(a.identity(report_raw)==report['identity'] and j['schema']=='trnm.sqlite-reserve-growth-wave11-local-selected-qualification.v1'
              and j['status']=='PASS_LOCAL_EXPLICIT_SELECTED_GROWTH_DECISION'
              and all(j[k] is False for k in ('ordinary_node_end_to_end_qualified','whole_node_qualified','whole_chain_native','production_activation','retirement_accepted','node_integration_complete','physical_arm_qualified')),
              'persistent actual source-bound local report scope differs')
    a.require(j['ordinary_m15_default_tests']==23 and j['ordinary_m15_selected_tests']==26
              and j['strict_default_and_selected'] is True and j['selected_exact_original_full_state_cases']==384
              and j['selected_exact_receipt_failure_cases']==6 and j['actual_real_finite_original_controllers']['selected-public-api-fresh']['actual_children']==10
              and j['actual_real_finite_original_controllers']['selected-held-directory-fresh']['actual_children']==4
              and all(v['actual_original_cases']==2480 and v['malformed_controls']==8 for v in j['actual_original_both_native_backends']['backends'].values()),
              'persistent actual selected/direct original test counts differ')
    static=j['actual_static_producer']
    a.require(static['archive']==art['archive'] and set(static['sources'])==set(M15_SPEC['sources']),
              'prior actual local persistent source roster differs')
    names.update(verify_current_sources(root,static['sources'],expected_map))
    raw_path=Path(locator['output']).absolute();raw=a.read_regular(raw_path.parent,raw_path.name)[0]
    actual=resolve_m15_actual_dynamic(root,raw,locator,old_outputs)
    a.require(actual==record['dynamic'],'actual selected reserve-only raw source receipt differs')
    names.update(actual['paths'])
    for n in names:a.require(n in expected_map and a.identity(a.read_regular(root,n)[0])==expected_map[n],
                              'persistent raw current source absent or changed '+n)
    current=record['current_report']
    a.require(current['path']==M15_CURRENT_REPORT,'exact final combined persistent actual report path')
    data=a.read_regular(root,M15_CURRENT_REPORT)[0];value=a.json_exact(data)
    a.require(a.identity(data)==current['identity'] and all(value.get(k)==v for k,v in current['fields'].items()),
              'final combined persistent actual role report differs')
    a.require(value['schema']=='trnm.sqlite-reserve-growth-wave11-combined-3c6d-qualification.v1'
              and value['status']=='PASS_RESERVE_ONLY_NOT_WHOLE_NODE' and value['parent_commit']==parent
              and value['ordinary_original_default_tests']==23 and value['ordinary_selected_reserve_tests']==26
              and value['ordinary_default_strict_clippy'] is True and value['ordinary_selected_strict_clippy'] is True
              and all(value[k] is False for k in ('physical_arm64_qualified','production_activation','retirement_accepted','whole_node_qualified')),
              'final combined reserve-only actual report scope differs')
    a.require(value['prior_m15_original_comparison']=={'path':M15_REPORT,**report['identity']},'final combined prior original comparison identity differs')
    vp=value['native_producer']
    a.require(vp['archive']==art['archive'] and vp['encoded']==art['encoded'] and vp['manifest']==art['receipt']['identity']
              and set(vp['sources'])==set(M15_SPEC['sources']),'final combined persistent producer source map differs')
    names.update(verify_current_sources(root,vp['sources'],expected_map))
    report_raw=value['raw_build'];cargo=Path(locator['cargo_output']).absolute();cargo_raw=a.read_regular(cargo.parent,cargo.name)[0]
    a.require(a.identity(cargo_raw)==report_raw['raw'] and report_raw['rerun_rows']==actual['ordered_rows']
              and report_raw['rerun_row_count']==actual['rerun_line_count']
              and sorted(report_raw['cfgs'])==actual['cfgs'] and sorted(report_raw['linked_libs'])==actual['link_libs'],
              'final combined actual raw Cargo/build-script source receipt differs')
    records=[a.json_exact(line.encode()) for line in cargo_raw.decode().splitlines()]
    kinds={}
    for row in records:kinds[row['reason']]=kinds.get(row['reason'],0)+1
    executed=[x for x in records if x['reason']=='build-script-executed' and 'trnm-sqlite-io-boundary' in x['package_id']]
    a.require(len(records)==report_raw['records'] and kinds==report_raw['record_types'] and len(executed)==1
              and Path(executed[0]['out_dir']).parent/'output'==raw_path,
              'final combined actual Cargo build-executed raw output path differs')
    return names|{M15_REPORT,M15_CURRENT_REPORT}

PRECHECK_READY={'schema': 'trnm.research-work-schedule-history-precheck-process.v1', 'status': 'EMITTED_AND_TRANSPORT_SMOKE_NOT_NODE_QUALIFIED', 'image': {'bytes': 17776, 'sha256': '6f785f537cf205b64bfb590d84a1a1d6a3816eb80e7d5f23f79b6aa76a907b78'}, 'inspection': {'complete_hia_text': {'bytes': 9708, 'sha256': '606b3be682dcfaa60cbe1d20694fbdac373318b777198581f0ba06cd8bb8f3f4'}, 'dynamic_linker': False, 'external_imports': 0, 'load_segment': 'R-X', 'undeclared_relocations': 0}, 'transport_smoke': {'entry_readiness': {'bytes': 1, 'sha256': '8c2574892063f995fdf756bce07f46c1a5193e54cd52837ed91e32008ccf41ac'}, 'exact_frames': 5, 'scope': 'transport smoke only', 'short_or_overlong_refusals': 2}, 'compiler_sha256': '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54', 'toolchain_commit': 'f33d8da316de8fdf27b504371f1a5310997ff548'}
PRECHECK_SOURCES=('formal/pon-nakamoto-v1/vectors/quantum-daa-asert-bchn-v1.json', 'hia/components.json', 'hia/platform/research_work_schedule_history_precheck/README.md', 'hia/platform/research_work_schedule_history_precheck/build.py', 'hia/platform/research_work_schedule_history_precheck/transport.S', 'hia/platform/worker_journal_file/contract.py', 'hia/platform/worker_journal_write/contract.py', 'hia/src/consensus/work_schedule_history_precheck.hepta', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-pon-node/Cargo.toml', 'trillionnium/crates/trnm-pon-node/src/native_process_owner_fence.rs', 'trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs', 'trillionnium/crates/trnm-pon-node/src/research_work_schedule_native.rs', 'trillionnium/crates/trnm-pon-node/tests/research_work_schedule.rs')
COMPOSED_READY_SCHEMA='trnm.research-work-schedule-composed-process-v1'
COMPOSED_READY_SOURCE_PATHS=('formal/pon-nakamoto-v1/vectors/quantum-daa-asert-bchn-v1.json', 'hia/components.json', 'hia/platform/research_work_schedule_composed/README.md', 'hia/platform/research_work_schedule_composed/build.py', 'hia/platform/research_work_schedule_composed/transport.S', 'hia/platform/research_work_schedule_history_precheck/build.py', 'hia/platform/worker_journal_file/contract.py', 'hia/platform/worker_journal_write/contract.py', 'hia/src/consensus/WORK_SCHEDULE_ANCHOR_APPEND.md', 'hia/src/consensus/WORK_SCHEDULE_TARGET_ROUTE.md', 'hia/src/consensus/WORK_SCHEDULE_WINDOW_APPEND.md', 'hia/src/consensus/work_schedule_anchor_append.hepta', 'hia/src/consensus/work_schedule_target_route.hepta', 'hia/src/consensus/work_schedule_window_append.hepta', 'hia/tests/rust_consensus_work_schedule_anchor_append_reference.rs', 'hia/tests/rust_consensus_work_schedule_target_route_reference.rs', 'hia/tests/rust_consensus_work_schedule_window_append_reference.rs', 'hia/tests/test_consensus_work_schedule_anchor_append.py', 'hia/tests/test_consensus_work_schedule_target_route.py', 'hia/tests/test_consensus_work_schedule_window_append.py', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-pon-node/Cargo.toml', 'trillionnium/crates/trnm-pon-node/src/native_process_owner_fence.rs', 'trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs', 'trillionnium/crates/trnm-pon-node/src/research_work_schedule_native.rs', 'trillionnium/crates/trnm-pon-node/src/research_work_schedule_native_composed.rs', 'trillionnium/crates/trnm-pon-node/tests/research_work_schedule.rs')
COMPOSED_READY_KERNELS={'anchor': {'image': {'bytes': 22112, 'sha256': 'b9a50477710da221389f8b623458ef7792a6f97e69fbd16c69440aad71a18fcc'}, 'inspection': {'complete_hia_text': {'bytes': 14561, 'sha256': '59286aa70dbd126beabc20d60dbd8bad3b314c4bc50523eff782cf56012de624'}, 'dynamic_linker': False, 'external_imports': 0, 'load_segment': 'R-X', 'undeclared_relocations': 0}, 'smoke': {'entry_readiness': {'bytes': 1, 'sha256': '8c2574892063f995fdf756bce07f46c1a5193e54cd52837ed91e32008ccf41ac'}, 'golden': {'bytes': 928, 'sha256': 'e60541638cfe925f735d1ae47612543190877b25538a6ec113221d8b628385f1'}, 'over_cap_exit': 1, 'short_refusal': {'bytes': 439, 'sha256': '95206c7de4b48e9bab1c67bdbd458115b59fa1ad5addc0542a2bfede51183d1b'}}, 'actual_input_limit': 496, 'actual_output_extent': 416}, 'route': {'image': {'bytes': 26000, 'sha256': '05969cc87d67833a34ad28577239721a71d788fc84747b2bf4d68c5c3a048d73'}, 'inspection': {'complete_hia_text': {'bytes': 17503, 'sha256': 'b05b86ad4dee87cc8bbf32322414a5642142d603a904ae2692fd0ae3a5127d60'}, 'dynamic_linker': False, 'external_imports': 0, 'load_segment': 'R-X', 'undeclared_relocations': 0}, 'smoke': {'entry_readiness': {'bytes': 1, 'sha256': '8c2574892063f995fdf756bce07f46c1a5193e54cd52837ed91e32008ccf41ac'}, 'golden': {'bytes': 464, 'sha256': '1d720f7c15b14f6b68e22e0074b7dd91da3c4195edceafc257fbb093571e3207'}, 'over_cap_exit': 1, 'short_refusal': {'bytes': 231, 'sha256': 'ac59d9434c3972765d4920d946d8e2d6ad800e048d208ac6668b3473516ecb93'}}, 'actual_input_limit': 327840, 'actual_output_extent': 208}, 'window': {'image': {'bytes': 21824, 'sha256': 'eb14520707fe502876ae67c57bf90e256e38007a874e0f1ade7ccc30cbc9177c'}, 'inspection': {'complete_hia_text': {'bytes': 13759, 'sha256': '31986ba430f20829a105b394627dfc1f63b9daac91cf33d78715573e38609131'}, 'dynamic_linker': False, 'external_imports': 0, 'load_segment': 'R-X', 'undeclared_relocations': 0}, 'smoke': {'entry_readiness': {'bytes': 1, 'sha256': '8c2574892063f995fdf756bce07f46c1a5193e54cd52837ed91e32008ccf41ac'}, 'golden': {'bytes': 264, 'sha256': 'd89bcd5a6dcf759a2ed0c0e7172e09e631afdeb3e6ea046b9bf5b48925bfbed3'}, 'over_cap_exit': 1, 'short_refusal': {'bytes': 151, 'sha256': 'c7846c6e2190c0b5d817f17f20ffa04cff0ef3a4c0c2e7acd0f8158a08cc6a44'}}, 'actual_input_limit': 120, 'actual_output_extent': 128}}
AUTH_READY_SPEC={'carrier': {'bytes': 79, 'sha256': 'f6839f2922796c6f6ad0048716822cd2051a1967dcc2b75d31f6079bff8979b1'}, 'entry_marker': {'bytes': 1, 'sha256': '8c2574892063f995fdf756bce07f46c1a5193e54cd52837ed91e32008ccf41ac'}, 'images': {'authenticated_request': {'original': {'bytes': 450102, 'sha256': 'e6fe02777eb822389bbba499c90fc8bef3fe2a6978e119ba1499b758a9457dd7'}, 'ready': {'bytes': 450181, 'sha256': '9c46d663559506b15438ca406dcc148315c2c01253f91aaeb75d39641aea765d'}}, 'test_only_hang': {'original': {'bytes': 1173, 'sha256': 'ef33d7fe52d22336d0b2fd4accc215e08e567fa1d4bf1b3990edd5ab39020f34'}, 'ready': {'bytes': 1252, 'sha256': 'cb3d0cfe46c63b4df77cd1a166c1f25f2627a265469aad4996c2367f024238ad'}}, 'test_only_io': {'original': {'bytes': 437, 'sha256': 'd865849439638b0b3e5f5e20761f1860ed6671007afca6696974d5f4bbeb9681'}, 'ready': {'bytes': 516, 'sha256': '32005b3f9c35e78f72ce08c7e83f287c90cee61f7650db51b51cc3f561798eb8'}}}, 'original_build_status': 'PASS', 'original_complete_elf_reconstructable': True, 'production_activation': False, 'schema': 'trnm.node-authenticated-ingress-entry-ready-v1', 'status': 'EMITTED_NOT_NODE_QUALIFIED'}
AUTH_READY_SOURCES=('hia/components.json', 'hia/platform/README.md', 'hia/platform/abi.json', 'hia/platform/build.py', 'hia/platform/linux_adapter_emitter.hepta', 'hia/platform/node_authenticated_ingress/README.md', 'hia/platform/node_authenticated_ingress/build.py', 'hia/platform/node_authenticated_ingress/fault_hang.hepta', 'hia/platform/node_authenticated_ingress/fault_io_adapter.S', 'hia/platform/node_authenticated_ingress/fault_io_emitter.hepta', 'hia/platform/node_authenticated_ingress/qualify.py', 'hia/platform/node_authenticated_ingress/ready_build_v1.py', 'hia/platform/node_authenticated_ingress/ready_entry_v1.S', 'hia/platform/node_authenticated_ingress/rust_reference.rs', 'hia/platform/probe_policy.hepta', 'hia/platform/transport_request/README.md', 'hia/platform/transport_request/abi.json', 'hia/platform/transport_request/build.py', 'hia/platform/transport_request/cases.py', 'hia/platform/transport_request/linux_fixture_emitter.hepta', 'hia/platform/transport_request/rust_oracle.py', 'hia/platform/transport_request/rust_reference.rs', 'hia/qualification/compiler-binding.json', 'hia/qualification/compiler-cold-full.json.xz', 'hia/qualification/compiler-cold.json', 'hia/src/crypto/ed25519_group.hepta', 'hia/src/crypto/sha256_stream.hepta', 'hia/src/crypto/sha512_arena.hepta', 'hia/src/math/binary64.hepta', 'hia/src/transport/authenticated_request.hepta', 'hia/tests/test_ed25519.py', 'hia/tests/test_platform_cleanup.py', 'hia/toolchain.lock.json', 'hia/tools/qualify_platform.py', 'hia/tools/qualify_transport.py', 'trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-pon-node/Cargo.toml', 'trillionnium/crates/trnm-pon-node/src/ingress.rs', 'trillionnium/crates/trnm-pon-node/src/ingress/account_scope_tests.rs', 'trillionnium/crates/trnm-pon-node/src/ingress/authenticated_recovery_tests.rs', 'trillionnium/crates/trnm-pon-node/src/ingress/hia_classical_auth.rs', 'trillionnium/crates/trnm-pon-node/src/ingress/hia_classical_auth_tests.rs', 'trillionnium/crates/trnm-pon-node/src/ingress/native/authenticated_request.elf', 'trillionnium/crates/trnm-pon-node/src/ingress/native/test_only_hang.elf', 'trillionnium/crates/trnm-pon-node/src/ingress/native/test_only_io.elf', 'trillionnium/crates/trnm-pon-node/src/native_process_owner_fence.rs', 'trillionnium/crates/trnm-transport/src/lib.rs')

SCHEDULE_PREFIX='trillionnium/crates/trnm-pon-node/src/research_work_schedule_native/'
SCHEDULE_PATHS={'image':SCHEDULE_PREFIX+'image.elf','binding':SCHEDULE_PREFIX+'binding.rs','manifest':SCHEDULE_PREFIX+'manifest.json'}
COMPOSED_PREFIX='trillionnium/crates/trnm-pon-node/src/research_work_schedule_native_composed/'
COMPOSED_PATHS={k:COMPOSED_PREFIX+n for k,n in (('route','route.elf'),('window','window.elf'),('anchor','anchor.elf'),('binding','binding.rs'),('manifest','manifest.json'))}
SCHEDULE_REPORT='hia/qualification/research-schedule-wave11-combined-3c6d-dot/report.json'
AUTH_PREFIX='trillionnium/crates/trnm-pon-node/src/ingress/native/'
AUTH_MANIFEST=AUTH_PREFIX+'entry_ready_v1_manifest.json'
ENTRY_MARKER={'bytes':1,'sha256':'8c2574892063f995fdf756bce07f46c1a5193e54cd52837ed91e32008ccf41ac'}

def check_rec(root,record,path):
    a.require(record['path']==path and a.identity(a.read_regular(root,path)[0])==record['identity'],'independent artifact exact identity differs: '+path)
    return a.read_regular(root,path)[0]

def elf_x64(data):
    a.require(len(data)>=64 and data[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',data,18)[0]==62,
              'independent ready image is not exact native x64 ELF')

def schedule_report(root,record,parent):
    raw=check_rec(root,record,SCHEDULE_REPORT);j=a.json_exact(raw)
    a.require(all(k in j and j[k]==x for k,x in record['fields'].items()),'current selected schedule actual report scope differs')
    a.require(j['schema']=='trnm.research-schedule-wave11-combined-3c6d-qualification.v1'
              and j['status']=='PASS_BOUNDED_INDEPENDENT_SCHEDULE_REPEATS_AND_CURRENT_EMISSION_NOT_FULL_NODE'
              and j['parent_commit']==parent and all(j[k] is False for k in ('production_activation','retirement_accepted','whole_node_qualified'))
              and j['first_fence_rejected'] is True and j['first_fence_residual_cause_proven'] is False,
              'current schedule report authority or prior causal failure scope differs')
    a.require(j['independent_final_schedule_selected_passes']==252 and j['independent_final_schedule_default_passes']==180
              and j['independent_controlled_selected_passes']==21,'actual independent schedule repeat counts differ')
    r=j['repetitions'];reps=r['repetitions']
    a.require(len(reps)==24 and {(x['profile'],x['repeat']) for x in reps}=={(p,i) for p in ('default','selected') for i in range(1,13)}
              and all(x['exit']==0 and x['writer_busy'] is False and
                      x['result'].startswith('test result: ok. '+('21' if x['profile']=='selected' else '15')+' passed; 0 failed;') for x in reps),
              'actual independent schedule repeated original outcomes differ')
    ctl=r['controlled'];a.require(ctl['exit']==0 and ctl['native_exec']==3280 and ctl['matched_clone_to_ready_write_return_intervals']==3280
              and ctl['owner_lock_nonblocking_entries']==16 and ctl['owner_entry_overlaps_interval']==ctl['flock_eagain']==0
              and ctl['scope']=='controlled scheduling perturbation, not ordinary qualification',
              'controlled actual causal closure interval scope differs')
    a.require(r['binary_images']['default']['exact_complete_image_counts']==[0,0,0,0]
              and r['binary_images']['selected']['exact_complete_image_counts']==[1,1,1,1],
              'actual independent selected/default full schedule ELF count differs')
    tests=j['independent_retained_auth_tests'];a.require(len(tests)==12 and len({x['test'] for x in tests})==12
             and all(x['exit']==0 and x['result'].startswith('test result: ok. 1 passed; 0 failed;') for x in tests),
             'independent original selected auth retained test results differ')
    logs=j['independent_prior_bounded_runtime_logs']
    a.require(logs['auth']['test_terminals']==[{'passed':7,'failed':0,'ignored':0}]
              and logs['reader']['test_terminals']==[{'passed':0,'failed':0,'ignored':0}],
              'prior seven auth-fault/zero-match reader actual scope differs')
    manifests={SCHEDULE_PATHS['manifest'],COMPOSED_PATHS['manifest'],AUTH_MANIFEST}
    a.require(set(j['current_root_manifests'])==manifests,'actual current three source-bound ready manifest roster differs')
    for n,record in j['current_root_manifests'].items():
        data=a.read_regular(root,n)[0]
        a.require(record['identity']==a.identity(data) and record['payload']==a.json_exact(data),
                  'current exact ready manifest readback differs '+n)
    controls=j['prior_owner_causal_controls']
    a.require(set(controls)=={'hia/qualification/node-owner-spawn-fence-wave11-dot/first-fence-controlled-intervention.json',
                            'hia/qualification/node-owner-spawn-fence-wave11-dot/prior-causal-diagnosis.json'}
              and all(a.identity(a.read_regular(root,n)[0])==v for n,v in controls.items()),
              'retained prior original causal controls differ')
    return {SCHEDULE_REPORT}|manifests|set(controls)

def verify_schedule(root,record,expected_map,parent):
    a.require(set(record)=={'image','binding','manifest','report'},'exact current precheck ready artifact roster differs')
    for k,n in SCHEDULE_PATHS.items():check_rec(root,record[k],n)
    j=a.json_exact(a.read_regular(root,SCHEDULE_PATHS['manifest'])[0])
    a.require(all(j[k]==v for k,v in PRECHECK_READY.items()),'exact current precheck ready image/core text/marker differs')
    a.require(tuple(j['sources'])==PRECHECK_SOURCES and all(j[k] is False for k in ('consensus_authority','ordinary_node_admission_qualified','production_activation')),
              'current precheck source roster or native authority differs')
    image=check_rec(root,record['image'],SCHEDULE_PATHS['image']);elf_x64(image)
    a.require(a.identity(image)==j['image'] and j['binding']==record['binding']['identity'],'current precheck ELF or binding mismatch')
    names=verify_current_sources(root,j['sources'],expected_map,set(SCHEDULE_PATHS.values()))
    names.update(schedule_report(root,record['report'],parent))
    return names|set(SCHEDULE_PATHS.values())

def verify_composed_schedule(root,record,expected_map,parent):
    a.require(set(record)==set(COMPOSED_PATHS)|{'report'},'exact current composed anchor/route/window artifact identities differ')
    for k,n in COMPOSED_PATHS.items():check_rec(root,record[k],n)
    j=a.json_exact(a.read_regular(root,COMPOSED_PATHS['manifest'])[0])
    a.require(j['schema']==COMPOSED_READY_SCHEMA and j['status']=='EMITTED_AND_TRANSPORT_SMOKE_NOT_NODE_QUALIFIED'
              and tuple(j['sources'])==COMPOSED_READY_SOURCE_PATHS and set(j['kernels'])==set(COMPOSED_READY_KERNELS)
              and all(j[k] is False for k in ('consensus_authority','ordinary_node_admission_qualified','production_activation')),
              'composed current ready source roster/namespace/authority differs')
    for label,expected in COMPOSED_READY_KERNELS.items():
        kernel=j['kernels'][label]
        a.require(all(kernel[k]==v for k,v in expected.items()),'composed current ready image/core text/marker differs: '+label)
        img=check_rec(root,record[label],COMPOSED_PATHS[label]);elf_x64(img)
        a.require(a.identity(img)==kernel['image'],'composed ready actual ELF identity differs')
    a.require(j['binding']==record['binding']['identity'],'composed current binding identity differs')
    names=verify_current_sources(root,j['sources'],expected_map,set(COMPOSED_PATHS.values()))
    names.update(schedule_report(root,record['report'],parent))
    return names|set(COMPOSED_PATHS.values())

def verify_auth_ready(root,record,expected_map,parent):
    a.require(set(record)=={'manifest','images','report'},'exact current entry-ready auth artifact role roster differs')
    raw=check_rec(root,record['manifest'],AUTH_MANIFEST);j=a.json_exact(raw)
    a.require(all(j.get(k)==v for k,v in AUTH_READY_SPEC.items()),'entry-ready auth original/reconstructed machine identities differ')
    a.require(tuple(j['source_inputs'])==AUTH_READY_SOURCES and set(record['images'])==set(AUTH_READY_SPEC['images']),
              'entry-ready auth exact source/image roster differs')
    names=set()
    for name,ids in AUTH_READY_SPEC['images'].items():
        row=record['images'][name]
        oldpath=AUTH_PREFIX+name+'.elf';newpath=AUTH_PREFIX+name+'_ready_v1.elf'
        old=check_rec(root,row['original'],oldpath);new=check_rec(root,row['ready'],newpath)
        elf_x64(old);elf_x64(new)
        a.require(a.identity(old)==ids['original'] and a.identity(new)==ids['ready'],
                  'entry-ready original/new full ELF differs')
        a.require(len(new)==len(old)+AUTH_READY_SPEC['carrier']['bytes']
                  and a.identity(new[len(old):])==AUTH_READY_SPEC['carrier'],
                  'entry-ready appended exact carrier differs')
        # Independently reconstruct the complete old flat ELF: only the actual
        # e_entry and single RX PT_LOAD extents changed, no old business code.
        prefix=bytearray(new[:len(old)])
        for off in (24,96,104):prefix[off:off+8]=old[off:off+8]
        a.require(bytes(prefix)==old,'entry-ready old complete flat ELF not reconstructable')
        a.require(struct.unpack_from('<Q',new,24)[0]==0x400000+len(old)
                  and struct.unpack_from('<Q',new,96)[0]==struct.unpack_from('<Q',new,104)[0]==len(new)
                  and struct.unpack_from('<Q',old,96)[0]==struct.unpack_from('<Q',old,104)[0]==len(old)
                  and struct.unpack_from('<II',new,64)==(1,5),
                  'entry-ready exactly one original RX load/entry/extent geometry differs')
        names.update((oldpath,newpath))
    names.update(verify_current_sources(root,j['source_inputs'],expected_map,{AUTH_MANIFEST}|{x for x in names if x.endswith('_ready_v1.elf')}))
    # Original flat images are still ordinary explicitly bound historical
    # source witnesses; only newly generated ready images are excluded from
    # their own independent producer source map.
    report=record['report'];names.update(schedule_report(root,report,parent))
    names.update((AUTH_MANIFEST,report['path']))
    return names

def verify_boolq_negative(root,expected_map):
    prefix='hia/qualification/model-public-boolq-20261224/'
    e=prefix+'actual-execution.json';n=prefix+'action-scores.json';raw=a.read_regular(root,n)[0]
    j=a.json_exact(a.read_regular(root,e)[0]);v=a.json_exact(raw)
    a.require(j['scores']==a.identity(raw) and j['actual_total_forward_count']==192 and j['no_retraining'] is True
              and {k:(x['correct'],x['total']) for k,x in v['scores'].items()}=={'balanced':(43,64),'confounded':(42,64),'initialized':(45,64)}
              and v['majority_baseline_correct']==42
              and v['paired']['balanced_vs_initialized']=={'exact_two_sided_mcnemar':[5,8],'losses':3,'ties':60,'wins':1}
              and all(x is False for x in v['authority'].values()),
              'official actual BoolQ negative result/authority boundary differs')
    a.require(all(n in expected_map and a.identity(a.read_regular(root,n)[0])==expected_map[n] for n in (e,n)),
              'official actual BoolQ evidence absent from exact current source union')
    return {e,n}
