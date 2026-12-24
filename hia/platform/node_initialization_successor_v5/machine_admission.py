"""Explicit new IX Worker/journal, schedule and current M04/DA admission.
No historical V3/V4 producer or evidence is modified by this module.
"""
from __future__ import annotations
import re,struct
from pathlib import Path
from hia.platform.node_initialization_successor_v3 import admission as a

NATIVE='trillionnium/crates/trnm-worker-task-state-boundary/native/'
V3=NATIVE+'current_profiles_v3/'
LABELS=('ack_append','ingress_flush_update','log_append','task_lock','worker_clock','worker_decisions')
WORKER_ARCHIVES={
 **{n:{'path':V3+n+'_selfhost.hex','receipt':V3+n+'_source.json','binding':V3+n+'_binding.rs'} for n in LABELS},
 'shell':{'path':V3+'shell_program_archive.hex','receipt':V3+'shell_program_manifest.json','binding':V3+'shell_program_binding.rs'},
 'journal':{'path':NATIVE+'journal_record_capacity_archive.hex','receipt':NATIVE+'journal_record_capacity_manifest.json','binding':NATIVE+'journal_record_capacity_binding.rs'},
}
LINKERS={'task_lock':V3+'task_lock_sections.ld','ack_append':V3+'ack_append_sections.ld'}
CLI_LOCK='hia/platform/worker_decisions/audit_journal_current_v2_sources.json'
CLI_BINDING='hia/platform/worker_decisions/audit_journal_current_v2_binding.json'
CLI_SCHEMA='trnm.worker-audit-journal-current-source-lock.v2'
CLI_BINDING_SCHEMA='trnm.worker-audit-journal-current-source-binding.v2'
OLD_CLI_LOCK='hia/platform/worker_decisions/audit_shell_current_v1_sources.json'
OLD_CLI_LOCK_ID={'bytes':283877,'sha256':'7f49e9e0591a341b3a30d27b2717cc46b9fa37c357eab688fd2e7728d3e3b862'}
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
        if label=='journal':
            a.require(j['schema']=='trnm.worker-journal-record-capacity-static.v1' and len(j['sources'])==15
                and arc=={'bytes':6468,'sha256':'fdb58b90be425e18d797bc347228b70fe37a2552236fb99fa48503c293b8d4a9'},
                "current journal native manifest exact schema/caller roster differs")
        else:
            old=prior_worker_artifacts['worker:'+label]
            a.require(all(record[k]==old[k] for k in ('encoded','archive','members')), 'existing Worker machine bytes changed in V3 carrier: '+label)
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
    # scripts. V5 admits only the two actual v3 target copies, not a broad
    # external source allowance.
    if not generated:
        a.require(target_root is None,"unexpected target locator")
        paths,env=a.dynamic_paths(raw,producer_root,package);return paths,env,()
    a.require(package==WORKER_AGENT.rsplit('/',1)[0] and type(target_root) is str
        and len(generated)==2 and {r['source'] for r in generated.values()}==set(LINKERS.values()),
        "exact Worker-agent v3 generated linker roster required")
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
                a.require(a.identity(t)==row['identity'] and t==s,"generated current v3 linker bytes differ")
                observed.add(rel)
            else:names.add(a.resolve_rerun(producer_root,package,path))
        match=re.fullmatch(r"cargo::?rerun-if-env-changed=(.*)",line)
        if match:
            a.require(re.fullmatch("[A-Za-z_][A-Za-z0-9_]*",match[1]) is not None,"invalid dynamic env")
            env.add(match[1])
    a.require(observed==set(generated),"missing reviewed current generated linker artifact")
    return tuple(sorted(names)),tuple(sorted(env)),tuple(sorted(observed))

DYNAMIC_ROLES={'worker-agent':WORKER_AGENT,'worker-boundary':WORKER_BOUNDARY,
               'transport-tcp':M04,'transport-nonblock':M04,'transport-combined':M04,'da':DA_BUILD}

def verify_dynamic(root,rows,locators,expected_map,da_mode,transport_roles):
    a.require(da_mode in ('fresh','prior-machine-source-only'),'DA open scope must be explicit')
    a.require(transport_roles=={'transport-tcp','transport-nonblock','transport-combined'},
        'both explicit transport profiles and combined current selector require actual raw output')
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
            want={'transport-tcp':{'tcp_frame'},'transport-nonblock':{'socket_nonblocking'},'transport-combined':{'tcp_frame','socket_nonblocking'}}[role]
            actual={label for label in ('tcp_frame','socket_nonblocking') if label+'_hia' in cfgs}
            actual_libs={label for label in ('tcp_frame','socket_nonblocking') if 'static=trnm_'+label+'_selfhost' in libs}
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
    a.require(type(sources) is dict and set(old_sources)<=set(sources) and len(old_sources)==924,"journal CLI predecessor source roster lost")
    changed={n for n in old_sources if old_sources[n]!=sources[n]}
    a.require(changed==set(old_sources)&set(review['modified']),"journal CLI existing changed source roster not exact reviewed")
    for n in changed:
        a.require(old_sources[n]==review['modified'][n]['before'] and sources[n]==review['modified'][n]['after'],
           "journal CLI old/current source transition differs")
    a.require(len(sources)==record['source_count'] and len(lock['build_sources'])==record['build_source_count']
       and len(lock['frozen_helpers'])==record['frozen_helper_count'] and len(lock['ordinary_native_symbols'])==record['native_symbol_count']
       and len(lock['import_free_objects'])==record['import_free_object_count'],"journal CLI exact current native/source roster differs")
    a.require(set(lock['producer_manifests'])=={r['receipt'] for r in WORKER_ARCHIVES.values()},"current CLI eight exact producer manifests differ")
    for group in ('build_sources','frozen_helpers'):
        a.require(all(n in sources and sources[n]==p for n,p in lock[group].items()),"journal CLI subgroup not bound")
    a.pin(lock['reviewed_delta'])
    a.require(set(lock['producer_manifests'])<=set(sources),"current CLI producer manifest unbound")
    names=verify_current_sources(root,sources,expected_map,{CLI_LOCK,CLI_BINDING,record['report']['path']})
    report=a.read_regular(root,record['report']['path'])[0];j=a.json_exact(report)
    a.require(a.identity(report)==record['report']['identity'] and all(k in j and j[k]==p for k,p in record['report']['fields'].items()),
       "current journal CLI independent actual report differs")
    a.require(j['schema']=='trnm.worker-journal-wave10-combined-a148-qualification.v1' and j['status']=='PASS'
              and j['actual_parent']['commit']==parent and all(j[k] is False for k in (
                'whole_worker_native','whole_chain_native','production_activation','retirement_accepted','cross_target_qualification','node_integration_complete')),
              'fresh current Worker report authority/scope differs')
    cli=j['actual_cli'];ordinary=j['ordinary_worker'];seven=j['actual_seven_static_producers']
    a.require(cli['actual_invocations']==cli['global_raw_readback']['actual_invocations']==556
              and cli['global_raw_readback']['status']=='PASS' and cli['source_lock']==a.identity(lock_raw)
              and cli['source_binding']==a.identity(binding_raw) and cli['source_count']==len(sources)==980
              and cli['build_source_count']==len(lock['build_sources'])==526 and cli['producer_manifest_count']==8
              and cli['declared_actual_native_symbols']==42 and cli['frozen_helper_count']==9,
              'fresh current Worker actual CLI count/source/readback differs')
    a.require(ordinary['default_all_targets_tests_passed']==426 and ordinary['selected_all_targets_tests_passed']==499
              and ordinary['default_clippy_strict']==ordinary['selected_clippy_strict']=='PASS'
              and ordinary['native_symbol_count']==42 and ordinary['complete_linked_import_free_text_count']==31
              and seven['all_seven_archives_byte_identical'] is True and seven['source_union_count']==554
              and not j['late_graph_review_no_worker_intersections']['machine_intersection']
              and not j['late_graph_review_no_worker_intersections']['cli_intersection'],
              'fresh current Worker actual native/runtime scope differs')
    return names|{CLI_LOCK,CLI_BINDING,record['report']['path'],OLD_CLI_LOCK}

def verify_schedule(root,record,expected_map):
    a.require(set(record)=={'image','binding','manifest','report'},"schedule producer/qualifier receipt shape")
    for key,n in SCHEDULE_PATHS.items():
        a.require(record[key]['path']==n and a.identity(a.read_regular(root,n)[0])==record[key]['identity'],"schedule current artifact differs: "+key)
    manifest=a.json_exact(a.read_regular(root,SCHEDULE_PATHS['manifest'])[0])
    a.require(manifest['schema']=='trnm.research-work-schedule-history-precheck-process.v1'
      and manifest['status']=='EMITTED_AND_TRANSPORT_SMOKE_NOT_NODE_QUALIFIED'
      and set(manifest['sources'])==SCHEDULE_SOURCES,"actual schedule selected image producer source roster differs")
    a.require(manifest['inspection']=={'complete_hia_text':{'bytes':9708,'sha256':'606b3be682dcfaa60cbe1d20694fbdac373318b777198581f0ba06cd8bb8f3f4'},
        'dynamic_linker':False,'external_imports':0,'load_segment':'R-X','undeclared_relocations':0}
        and manifest['transport_smoke']=={'exact_frames':5,'scope':'transport smoke only','short_or_overlong_refusals':2}
        and all(manifest[k] is False for k in ('consensus_authority','ordinary_node_admission_qualified','production_activation')),
        'schedule actual inspection/smoke/authority scope differs')
    image=a.read_regular(root,SCHEDULE_PATHS['image'])[0];binding=a.read_regular(root,SCHEDULE_PATHS['binding'])[0]
    a.require(a.identity(image)==manifest['image']==record['image']['identity']=={'bytes':17688,'sha256':'72fed5f9d389c957c8707de208982c22ab331d47d6d9ad22f9a018ca2327cac2'}
       and a.identity(binding)==manifest['binding']==record['binding']['identity'],"schedule manifest actual ELF/binding differs")
    a.require(len(image)>=64 and image[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',image,18)[0]==62,"schedule actual ELF target differs")
    names=verify_current_sources(root,manifest['sources'],expected_map,set(SCHEDULE_PATHS.values()))
    report=a.read_regular(root,record['report']['path'])[0];j=a.json_exact(report)
    a.require(a.identity(report)==record['report']['identity'] and all(k in j and j[k]==x for k,x in record['report']['fields'].items()),
       "schedule exact current selected qualification report differs")
    a.require(j['schema']=='trnm.hia.research-schedule-wave10-current-source.v1'
              and j['actual_source_readback_after_tests'] is True and j['actual_targeted_pass_count']==40
              and j['actual_strict_clippy_modes']==2 and j['default_no_native_image'] is True
              and all(j[k] is False for k in ('consensus_authority','production_activation','whole_node_qualified')),
              "schedule actual current 40 targeted/2 strict and opt-in scope differs")
    return names|set(SCHEDULE_PATHS.values())|{record['report']['path']}

COMPOSED_PREFIX='trillionnium/crates/trnm-pon-node/src/research_work_schedule_native_composed/'
COMPOSED_PATHS={'route':COMPOSED_PREFIX+'route.elf','window':COMPOSED_PREFIX+'window.elf','binding':COMPOSED_PREFIX+'binding.rs','manifest':COMPOSED_PREFIX+'manifest.json'}
COMPOSED_SOURCES=frozenset((
 'hia/components.json','hia/platform/research_work_schedule_composed/README.md','hia/platform/research_work_schedule_composed/build.py','hia/platform/research_work_schedule_composed/transport.S',
 'hia/platform/research_work_schedule_history_precheck/build.py','hia/platform/worker_journal_write/contract.py','hia/platform/worker_journal_file/contract.py',
 'hia/src/consensus/WORK_SCHEDULE_TARGET_ROUTE.md','hia/src/consensus/WORK_SCHEDULE_WINDOW_APPEND.md','hia/src/consensus/work_schedule_target_route.hepta','hia/src/consensus/work_schedule_window_append.hepta',
 'hia/tests/rust_consensus_work_schedule_target_route_reference.rs','hia/tests/rust_consensus_work_schedule_window_append_reference.rs','hia/tests/test_consensus_work_schedule_target_route.py','hia/tests/test_consensus_work_schedule_window_append.py',
 'hia/toolchain.lock.json','hia/tools/toolchain.py','formal/pon-nakamoto-v1/vectors/quantum-daa-asert-bchn-v1.json','trillionnium/Cargo.lock',
 'trillionnium/crates/trnm-pon-node/Cargo.toml','trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs','trillionnium/crates/trnm-pon-node/src/research_work_schedule_native.rs',
 'trillionnium/crates/trnm-pon-node/src/research_work_schedule_native_composed.rs','trillionnium/crates/trnm-pon-node/tests/research_work_schedule.rs'))
COMPOSED_KERNELS={
 'route':{'image':{'bytes':25912,'sha256':'7b061c52df75a667bce2f5d4b2c6298d6b30b4d456546c6dac4f2ffb97b9f2d1'},
    'text':{'bytes':17503,'sha256':'b05b86ad4dee87cc8bbf32322414a5642142d603a904ae2692fd0ae3a5127d60'},'limit':327840,'extent':208,
    'smoke':{'golden':{'bytes':464,'sha256':'1d720f7c15b14f6b68e22e0074b7dd91da3c4195edceafc257fbb093571e3207'},
       'short_refusal':{'bytes':231,'sha256':'ac59d9434c3972765d4920d946d8e2d6ad800e048d208ac6668b3473516ecb93'},'over_cap_exit':1}},
 'window':{'image':{'bytes':21736,'sha256':'ea416a01f08d8c72c650d589d3113ba71afe4e3beafe3c0e6687ec6e167c8d90'},
    'text':{'bytes':13759,'sha256':'31986ba430f20829a105b394627dfc1f63b9daac91cf33d78715573e38609131'},'limit':120,'extent':128,
    'smoke':{'golden':{'bytes':264,'sha256':'d89bcd5a6dcf759a2ed0c0e7172e09e631afdeb3e6ea046b9bf5b48925bfbed3'},
       'short_refusal':{'bytes':151,'sha256':'c7846c6e2190c0b5d817f17f20ffa04cff0ef3a4c0c2e7acd0f8158a08cc6a44'},'over_cap_exit':1}}
}
def verify_composed_schedule(root,record,expected_map):
    a.require(set(record)=={'route','window','binding','manifest','report'},'composed selected schedule exact output role roster differs')
    for key,n in COMPOSED_PATHS.items():
        a.require(record[key]['path']==n and a.identity(a.read_regular(root,n)[0])==record[key]['identity'],'composed selected schedule output bytes differ')
    j=a.json_exact(a.read_regular(root,COMPOSED_PATHS['manifest'])[0])
    a.require(j['schema']=='trnm.research-work-schedule-composed-process-v1' and j['status']=='EMITTED_AND_TRANSPORT_SMOKE_NOT_NODE_QUALIFIED'
       and set(j['sources'])==COMPOSED_SOURCES and all(j[k] is False for k in ('consensus_authority','ordinary_node_admission_qualified','production_activation')),
       'composed actual selected schedule source/status/authority differs')
    a.require(j['binding']==record['binding']['identity'],'composed actual source-bound binding differs')
    a.require(set(j['kernels'])==set(COMPOSED_KERNELS),'composed kernel roster differs')
    for name,want in COMPOSED_KERNELS.items():
        row=j['kernels'][name];raw=a.read_regular(root,COMPOSED_PATHS[name])[0]
        a.require(set(row)=={'actual_input_limit','actual_output_extent','image','inspection','object','smoke','transport_object'}
           and a.identity(raw)==row['image']==record[name]['identity']==want['image']
           and row['actual_input_limit']==want['limit'] and row['actual_output_extent']==want['extent']
           and row['smoke']==want['smoke'] and row['inspection']=={'complete_hia_text':want['text'],'dynamic_linker':False,'external_imports':0,'load_segment':'R-X','undeclared_relocations':0},
           'composed actual kernel image/text/limits/smoke differs: '+name)
        a.require(len(raw)>=64 and raw[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',raw,18)[0]==62,'composed actual ELF target differs')
    names=verify_current_sources(root,j['sources'],expected_map,set(COMPOSED_PATHS.values())|set(SCHEDULE_PATHS.values()))
    report=a.read_regular(root,record['report']['path'])[0];obs=a.json_exact(report)
    a.require(a.identity(report)==record['report']['identity'] and all(k in obs and obs[k]==x for k,x in record['report']['fields'].items()),
       'composed current exact selected qualification report differs')
    return names|set(COMPOSED_PATHS.values())|{record['report']['path']}
