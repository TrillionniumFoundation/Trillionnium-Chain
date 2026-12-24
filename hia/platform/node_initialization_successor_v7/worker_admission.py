"""Explicit prospective Worker V5/CLI V4 admission.
Current final actual archive/source identities must be separately frozen.
No historical V6 producer is modified.
"""
from __future__ import annotations
import re
from pathlib import Path
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v6 import machine_admission as m6

NATIVE=m6.NATIVE
WORKER_AGENT=m6.WORKER_AGENT
WORKER_BOUNDARY=m6.WORKER_BOUNDARY
V5=NATIVE+'current_profiles_v5/'
LABELS=m6.LABELS
WORKER_ARCHIVES={
 **{n:{'path':V5+n+'_selfhost.hex','receipt':V5+n+'_source.json','binding':V5+n+'_binding.rs'} for n in LABELS},
 'shell':{'path':V5+'shell_program_archive.hex','receipt':V5+'shell_program_manifest.json','binding':V5+'shell_program_binding.rs'},
 'journal':{'path':V5+'journal_record_capacity_archive.hex','receipt':V5+'journal_record_capacity_manifest.json','binding':V5+'journal_record_capacity_binding.rs'},
 'byte_extent':{'path':V5+'journal_byte_extent_archive.hex','receipt':V5+'journal_byte_extent_manifest.json','binding':V5+'journal_byte_extent_binding.rs'},
 'line_break':{'path':NATIVE+'journal_append_line_break_archive.hex','receipt':NATIVE+'journal_append_line_break_manifest.json','binding':NATIVE+'journal_append_line_break_binding.rs'},
 'blank_record':{'path':NATIVE+'journal_blank_record_archive.hex','receipt':NATIVE+'journal_blank_record_manifest.json','binding':NATIVE+'journal_blank_record_binding.rs'},
}
LINKERS={'task_lock':V5+'task_lock_sections.ld','ack_append':V5+'ack_append_sections.ld'}
CLI_LOCK='hia/platform/worker_decisions/audit_journal_records_current_v4_sources.json'
CLI_BINDING='hia/platform/worker_decisions/audit_journal_records_current_v4_binding.json'
CLI_SCHEMA='trnm.worker-audit-journal-records-current-source-lock.v4'
CLI_BINDING_SCHEMA='trnm.worker-audit-journal-records-current-source-binding.v4'
OLD_CLI_LOCK=m6.CLI_LOCK
OLD_CLI_LOCK_ID={'bytes':321584,'sha256':'72f736dbf9c9bb627a8046a278be09bf851403694e4d04cf6947a442d6c2fe59'}
# Exact independently emitted leaf machine IDs and explicit 16-path rosters; final combined source SHA is still checked at runtime.
NEW_DIRECT_SPECS={'line_break': {'manifest_fields': {'archive': {'bytes': 2112, 'sha256': '59fc897a8c44186987be197d5435c5c5b01b1018d61ecf97c3e414cabe9100cf'}, 'backend': 'selfhost', 'code': {'bytes': 1224, 'sha256': '701a8a2b4a143db289d106b8a11af1cf6782a4ce495e92443bd2d8d0d1ee0d8e'}, 'compiler_sha256': '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54', 'fallback_used': False, 'object': {'bytes': 1840, 'sha256': '178ab2e5670fe5a8f034480d62eac89d1030e77c63f4d9ccbf7740f6216ded37'}, 'schema': 'trnm.worker-journal-append-line-break-static.v1', 'self_hosted': True, 'symbol': 'trnm_worker_journal_append_line_break_hia_v1', 'target': 'x86_64-unknown-linux-gnu', 'toolchain_commit': 'f33d8da316de8fdf27b504371f1a5310997ff548'}, 'sources': ['hia/platform/worker_journal_append_line_break/static_build.py', 'hia/src/worker_agent/journal_append_line_break.hepta', 'hia/src/worker_agent/journal_append_line_break.md', 'hia/src/worker_agent/journal_append_policy.hepta', 'hia/tests/test_worker_journal_append_line_break.py', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs', 'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml', 'trillionnium/crates/trnm-worker-task-state-boundary/build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/journal_append_line_break_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/journal_append_line_break.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs'], 'members': {'journal_append_line_break.o': {'bytes': 1840, 'sha256': '178ab2e5670fe5a8f034480d62eac89d1030e77c63f4d9ccbf7740f6216ded37'}}}, 'blank_record': {'manifest_fields': {'archive': {'bytes': 4500, 'sha256': '89171de4440a4e15e28871a059af163ed3bcde6c9620a38684b199cfcba4a5c2'}, 'backend': 'selfhost', 'code': {'bytes': 3620, 'sha256': 'a80d47e8d9284a3355f93e4fe0abfa74b71a617746a9993a7165797d8c45c68f'}, 'compiler_sha256': '87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54', 'fallback_used': False, 'object': {'bytes': 4240, 'sha256': '5677a4e9cdba7f4bba5a4c6e56a0408da948d1d2d2fc912253aaa3ab584328ad'}, 'schema': 'trnm.worker-journal-blank-record-static.v1', 'self_hosted': True, 'symbol': 'trnm_worker_journal_blank_record_hia_v1', 'target': 'x86_64-unknown-linux-gnu', 'toolchain_commit': 'f33d8da316de8fdf27b504371f1a5310997ff548'}, 'sources': ['hia/platform/worker_journal_blank_record/static_build.py', 'hia/src/worker_agent/journal_blank_record.hepta', 'hia/src/worker_agent/journal_blank_record.md', 'hia/src/worker_agent/journal_record_capacity.hepta', 'hia/tests/test_worker_journal_blank_record.py', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs', 'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml', 'trillionnium/crates/trnm-worker-task-state-boundary/build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/journal_blank_record_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/journal_blank_record.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs'], 'members': {'journal_blank_record.o': {'bytes': 4240, 'sha256': '5677a4e9cdba7f4bba5a4c6e56a0408da948d1d2d2fc912253aaa3ab584328ad'}}}}

def verify_worker(root,scope,expected_map,prior_worker_artifacts):
    a.require(set(scope)==set(WORKER_ARCHIVES) and set(prior_worker_artifacts)==set(m6.WORKER_ARCHIVES),
              'exact nine retained and two new Worker artifact roles differ')
    a.require(isinstance(NEW_DIRECT_SPECS,dict) and set(NEW_DIRECT_SPECS)=={'line_break','blank_record'},
              'exact two current independent direct artifacts not yet frozen')
    names=set()
    for label,record in scope.items():
        expected=WORKER_ARCHIVES[label]
        a.require(record['path']==expected['path'] and record['receipt']['path']==expected['receipt']
                  and record['binding']['path']==expected['binding'],'current Worker V5 exact artifact role path differs '+label)
        arc=a.verify_artifact(root,record);j=a.json_exact(a.read_regular(root,expected['receipt'])[0])
        binding=a.read_regular(root,expected['binding'])[0]
        a.require(a.identity(binding)==record['binding']['identity']==expected_map[expected['binding']],
                  'current exact Worker V5 binding source differs '+label)
        if label in prior_worker_artifacts:
            previous=prior_worker_artifacts[label]
            a.require(all(record[k]==previous[k] for k in ('encoded','archive','members')),
                      'retained actual prior Worker machine bytes changed in V5 carrier '+label)
        else:
            spec=NEW_DIRECT_SPECS[label]
            a.require({k:v for k,v in j.items() if k!='sources'}==spec['manifest_fields'] and arc==spec['manifest_fields']['archive'] and record['members']==spec['members'] and list(j['sources'])==spec['sources'],
                      'new exact independently emitted Worker direct artifact differs '+label)
        sources=a.source_manifest(root,expected['receipt'],arc)
        names.update(m6.verify_current_sources(root,sources,expected_map,set(expected.values())))
        names.update(expected.values())
    a.require(names<=set(expected_map),'all current exact Worker artifact/source roles must be bound')
    return names

# Exact current report namespace must be fixed once real V6 remote and final V7 source producer are known.
REPORT_SCHEMA="trnm.worker-journal-records-wave12-combined-c6cc-qualification.v1"
REPORT_PATH="hia/qualification/worker-journal-wave12-combined-c6cc-dot/report.json"

def verify_cli(root,record,parent,expected_map,review):
    a.require(record['lock']['path']==CLI_LOCK and record['binding']['path']==CLI_BINDING,"current journal CLI exact lock/binding paths differ")
    lock_raw=a.read_regular(root,CLI_LOCK)[0];binding_raw=a.read_regular(root,CLI_BINDING)[0]
    a.require(a.identity(lock_raw)==record['lock']['identity'] and a.identity(binding_raw)==record['binding']['identity'],"current journal CLI lock/binding bytes differ")
    lock=a.json_exact(lock_raw);binding=a.json_exact(binding_raw)
    a.require(binding=={'schema':CLI_BINDING_SCHEMA,'lock':a.identity(lock_raw)},"journal CLI binding does not bind actual lock")
    a.require(set(lock)=={'schema','parent_commit','sources','build_sources','producer_manifests','frozen_helpers','ordinary_native_symbols','import_free_objects','independent_profile','predecessor_lock','reviewed_delta'}
      and lock['schema']==CLI_SCHEMA and lock['parent_commit']==parent,"journal CLI lock exact namespace/parent differs")
    a.require(lock['predecessor_lock']==OLD_CLI_LOCK_ID and a.identity(a.read_regular(root,OLD_CLI_LOCK)[0])==OLD_CLI_LOCK_ID,
        "journal CLI historical exact V3 lock identity differs")
    old=a.json_exact(a.read_regular(root,OLD_CLI_LOCK)[0]);old_sources=old['sources'];sources=lock['sources']
    a.require(type(sources) is dict and set(old_sources)<=set(sources) and len(old_sources)==1040,"journal CLI predecessor source roster lost")
    changed={n for n in old_sources if old_sources[n]!=sources[n]}
    a.require(changed==set(old_sources)&set(review['modified']),"journal CLI existing changed source roster not exact reviewed")
    for n in changed:
        a.require(old_sources[n]==review['modified'][n]['before'] and sources[n]==review['modified'][n]['after'],
           "journal CLI old/current source transition differs")
    a.require(len(sources)==record['source_count'] and len(lock['build_sources'])==record['build_source_count']
       and len(lock['frozen_helpers'])==record['frozen_helper_count'] and len(lock['ordinary_native_symbols'])==record['native_symbol_count']
       and len(lock['import_free_objects'])==record['import_free_object_count'],"journal CLI exact current native/source roster differs")
    a.require(set(lock['producer_manifests'])=={r['receipt'] for r in WORKER_ARCHIVES.values()},"current CLI eleven exact producer manifests differ")
    independent=lock['independent_profile']
    a.require(independent=={'all_profile_linked': False, 'features': 'worker-journal-append-line-break-candidate', 'import_free_objects': [{'archive': 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_append_line_break_archive.hex', 'objects': [{'code': {'bytes': 1224, 'sha256': '701a8a2b4a143db289d106b8a11af1cf6782a4ce495e92443bd2d8d0d1ee0d8e'}, 'member': 'journal_append_line_break.o', 'symbol': 'trnm_worker_journal_append_line_break_hia_v1'}]}], 'mode': 'generic-append-line-break', 'ordinary_native_symbols': ['trnm_worker_journal_append_line_break_hia_v1'], 'profiles': ['TRNM_WORKER_JOURNAL_APPEND_LINE_BREAK_PROFILE'], 'scope': 'generic append ordinary profile; specialized selected ack/log owners bypass generic append'},
              'exact current separate generic append native role differs')
    active=set(lock['ordinary_native_symbols']);separate=set(independent['ordinary_native_symbols'])
    active_text=sum(len(x['objects']) for x in lock['import_free_objects'])
    separate_text=sum(len(x['objects']) for x in independent['import_free_objects'])
    a.require(len(active)==44 and len(separate)==1 and not active&separate
              and record['native_symbol_count']==44 and record['independent_symbol_count']==1
              and active_text==record['active_text_count']==33 and separate_text==record['independent_text_count']==1,
              'actual scoped active44/33 + separate generic1/1 source roster differs')

    for group in ('build_sources','frozen_helpers'):
        a.require(all(n in sources and sources[n]==p for n,p in lock[group].items()),"journal CLI subgroup not bound")
    a.pin(lock['reviewed_delta'])
    a.require(set(lock['producer_manifests'])<=set(sources),"current CLI producer manifest unbound")
    names=m6.verify_current_sources(root,sources,expected_map,{CLI_LOCK,CLI_BINDING,record['report']['path']})
    report=a.read_regular(root,record['report']['path'])[0];j=a.json_exact(report)
    a.require(a.identity(report)==record['report']['identity'] and all(k in j and j[k]==p for k,p in record['report']['fields'].items()),
       "current journal CLI independent actual report differs")
    a.require(REPORT_SCHEMA is not None and record['report']['path']==REPORT_PATH and j['schema']==REPORT_SCHEMA and j['status']=='PASS'
              and j['actual_parent']['commit']==parent and all(j[k] is False for k in (
                'whole_worker_native','whole_chain_native','production_activation','retirement_accepted','cross_target_qualification','node_integration_complete')),
              'fresh current Worker V5 report authority/scope differs')
    cli=j['actual_cli'];ordinary=j['ordinary_worker']
    a.require(cli['actual_invocations']==cli['global_raw_readback']['actual_invocations']==556
              and cli['global_raw_readback']['status']=='PASS' and cli['source_lock']==a.identity(lock_raw)
              and cli['source_binding']==a.identity(binding_raw) and cli['source_count']==len(sources)
              and cli['build_source_count']==len(lock['build_sources']) and cli['producer_manifest_count']==11
              and cli['declared_actual_native_symbols']==45 and cli['frozen_helper_count']==9
              and cli['all_profile_native_symbols']==44 and cli['independent_generic_native_symbols']==1
              and cli['build_mode_count']==3 and cli['active_complete_import_free_text_count']==33
              and cli['independent_complete_import_free_text_count']==1,
              'fresh current Worker V5 actual CLI count/source/readback differs')
    a.require(ordinary['default_all_targets_tests_passed']==429 and ordinary['selected_all_targets_tests_passed']==505
              and ordinary['independent_generic_all_targets_tests_passed']==430
              and ordinary['default_clippy_strict']==ordinary['selected_clippy_strict']==ordinary['independent_generic_clippy_strict']=='PASS'
              and ordinary['native_symbol_count']==44 and ordinary['complete_linked_import_free_text_count']==33
              and ordinary['independent_generic_native_symbol_count']==1 and ordinary['independent_generic_complete_linked_import_free_text_count']==1
              and ordinary['declared_native_symbol_union_count']==45 and ordinary['declared_complete_import_free_text_union_count']==34,
              'fresh current Worker V5 native/runtime scope differs')
    modes=ordinary['actual_fresh_binary_verification']
    a.require(set(modes)=={'default','selfhost','generic-append-line-break'},'actual current binary profile roster differs')
    for mode,required,text_count in (('default',set(),0),('selfhost',active,33),('generic-append-line-break',separate,1)):
        x=modes[mode]
        a.require(set(x['required_native_symbols'])==required and len(x['complete_import_free_native_text'])==text_count
                  and x['whole_worker_native'] is False,'actual scoped native binary symbols/text differ '+mode)
    a.require(modes['generic-append-line-break']['complete_import_free_native_text']=={
              'trnm_worker_journal_append_line_break_hia_v1':{'bytes':1224,'sha256':'701a8a2b4a143db289d106b8a11af1cf6782a4ce495e92443bd2d8d0d1ee0d8e'}},
              'actual independent generic append full linked text differs')
    return names|{CLI_LOCK,CLI_BINDING,record['report']['path'],OLD_CLI_LOCK}

def current_worker_dynamic(root,raw,producer_root,package,generated,target_root=None):
    # V3's historical resolver is immutable and names its historical v2 linker
    # scripts. V5 admits only the two actual v5 target copies, not a broad
    # external source allowance.
    if not generated:
        a.require(target_root is None,"unexpected target locator")
        paths,env=a.dynamic_paths(raw,producer_root,package);return paths,env,()
    a.require(package==WORKER_AGENT.rsplit('/',1)[0] and type(target_root) is str
        and len(generated)==2 and {r['source'] for r in generated.values()}==set(LINKERS.values()),
        "exact Worker-agent v5 generated linker roster required")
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
                a.require(a.identity(t)==row['identity'] and t==s,"generated current v5 linker bytes differ")
                observed.add(rel)
            else:names.add(a.resolve_rerun(producer_root,package,path))
        match=re.fullmatch(r"cargo::?rerun-if-env-changed=(.*)",line)
        if match:
            a.require(re.fullmatch("[A-Za-z_][A-Za-z0-9_]*",match[1]) is not None,"invalid dynamic env")
            env.add(match[1])
    a.require(observed==set(generated),"missing reviewed current generated linker artifact")
    return tuple(sorted(names)),tuple(sorted(env)),tuple(sorted(observed))


DYNAMIC_ROLES={'worker-agent':WORKER_AGENT,'worker-boundary':WORKER_BOUNDARY,
               'generic-worker-agent':WORKER_AGENT,'generic-worker-boundary':WORKER_BOUNDARY}
BOUNDARY_CFGS={'worker_task_lock_hia','worker_log_append_hia','worker_ack_append_hia','worker_ingress_flush_update_hia','worker_decisions_hia','worker_shell_program_hia','worker_journal_record_capacity_hia','worker_journal_byte_extent_hia','worker_journal_append_line_break_hia','worker_journal_blank_record_hia','worker_clock_hia'}
AGENT_CFGS=BOUNDARY_CFGS-{'worker_clock_hia'}|{'worker_log_consumer_tests'}
BOUNDARY_LIBS={'static=trnm_worker_task_lock_hia_8a2e8a394f8a26fe','static=trnm_worker_log_append_hia_4068a69b7fc77077','static=trnm_worker_ack_append_hia_9697a14c13884190','static=trnm_worker_ingress_flush_update_hia_b77dffad88636f3b','static=trnm_worker_decisions_hia_39cc8bec377c3c9b','static=trnm_worker_shell_program_hia','static=trnm_worker_journal_record_capacity_hia','static=trnm_worker_journal_byte_extent_hia','static=trnm_worker_journal_append_line_break_hia','static=trnm_worker_journal_blank_record_hia','static=trnm_worker_clock_hia_db6018ba7491f6fe'}

def verify_dynamic_current(root,rows,locators,expected_map,report):
    a.require(set(rows)==set(locators)==set(DYNAMIC_ROLES),'exact actual four split Worker dynamic build roles differ')
    observed_report=a.json_exact(a.read_regular(root,report['path'])[0])
    a.require(a.identity(a.read_regular(root,report['path'])[0])==report['identity'],'actual Worker report identity differs')
    names=set()
    for role,row in rows.items():
        name=DYNAMIC_ROLES[role]
        a.require(set(row)=={'build_script','paths','env','cfgs','link_libs','rerun_line_count','raw','generated','cargo_raw','out_files'} and row['build_script']==name,'exact Worker dynamic row shape')
        loc=locators[role];generated=row['generated'];has_external=role=='worker-agent'
        a.require(set(loc)=={'producer_root','output','cargo_output'}|({'target_root'} if has_external else set())
                  and len(generated)==(2 if has_external else 0),'exact Worker dynamic external linker pair/locator differs')
        p=Path(loc['output']);raw=a.read_regular(p.parent,p.name)[0]
        a.require(a.identity(raw)==row['raw'],'actual Worker dynamic raw output identity differs')
        c=Path(loc['cargo_output']);cargo=a.read_regular(c.parent,c.name)[0]
        a.require(a.identity(cargo)==row['cargo_raw'],'actual Worker Cargo JSON stream identity differs')
        data=[a.json_exact(line.encode()) for line in cargo.decode().splitlines()]
        pkg=name.rsplit('/',1)[0];entry=[x for x in data if x['reason']=='build-script-executed' and x['package_id']=='path+file://'+loc['producer_root']+'/'+pkg+'#0.1.0']
        a.require(len(entry)==1 and Path(entry[0]['out_dir']).parent/'output'==p and sum(x['reason']=='build-finished' and x['success'] is True for x in data)==1,'actual selected split Worker Cargo build result absent')
        paths,env,seen=current_worker_dynamic(root,raw,loc['producer_root'],pkg,generated,loc.get('target_root'))
        lines=raw.decode().splitlines()
        cfgs=sorted({x[1] for line in lines if (x:=re.fullmatch(r'cargo::?rustc-cfg=(.*)',line))})
        libs=sorted({x[1] for line in lines if (x:=re.fullmatch(r'cargo::?rustc-link-lib=(.*)',line))})
        want_cfg={'worker-agent':AGENT_CFGS,'worker-boundary':BOUNDARY_CFGS,'generic-worker-agent':{'worker_journal_append_line_break_hia','worker_log_consumer_tests'},'generic-worker-boundary':{'worker_journal_append_line_break_hia'}}[role]
        want_lib={'worker-agent':set(),'worker-boundary':BOUNDARY_LIBS,'generic-worker-agent':set(),'generic-worker-boundary':{'static=trnm_worker_journal_append_line_break_hia'}}[role]
        a.require(set(cfgs)==set(entry[0]['cfgs'])==want_cfg and set(libs)==set(entry[0]['linked_libs'])==want_lib
                  and list(paths)==row['paths'] and list(env)==row['env'] and cfgs==row['cfgs'] and libs==row['link_libs']
                  and row['rerun_line_count']==sum(bool(re.fullmatch(r'cargo::?rerun-if-changed=(.*)',line)) for line in lines) and set(seen)==set(generated),'actual Worker split role cfg/libs/path/source evidence differs '+role)
        # The raw Cargo link directives alone do not prove the linked bytes.
        # Inspect actual current selected OUT_DIR archive bytes and compare
        # against each exact independently emitted native source archive.
        outdir=Path(entry[0]['out_dir']);outfiles=row['out_files']
        a.require(type(outfiles) is dict,'actual selected Worker native file map absent')
        expected_archives={n.split('=',1)[1] for n in want_lib}
        archive_roles={'worker_task_lock':'task_lock','worker_log_append':'log_append','worker_ack_append':'ack_append','worker_ingress_flush_update':'ingress_flush_update','worker_decisions':'worker_decisions','worker_shell_program':'shell','worker_journal_record_capacity':'journal','worker_journal_byte_extent':'byte_extent','worker_journal_append_line_break':'line_break','worker_journal_blank_record':'blank_record','worker_clock':'worker_clock'}
        expected_names={'lib'+n+'.a' for n in expected_archives}
        if role=='worker-boundary':expected_names|={'task_lock_f9ef7382ccca8a3e.ld','ack_append_e1eb8cd2e06c14ee.ld'}
        a.require(set(outfiles)==expected_names,'exact actual selected Worker OUT_DIR native file roster differs '+role)
        for filename,identity in outfiles.items():
            data=a.read_regular(outdir,filename)[0];a.require(a.identity(data)==identity,'actual selected Worker physical native file bytes differ '+filename)
            if filename.endswith('.a'):
                token=filename.removeprefix('libtrnm_').split('_hia',1)[0]
                label=archive_roles.get(token)
                a.require(label in WORKER_ARCHIVES,'unknown native archive owner '+filename)
                arc=bytes.fromhex(a.read_regular(root,WORKER_ARCHIVES[label]['path'])[0].decode('ascii'))
                a.require(data==arc,'actual Worker target native archive is not exact independently emitted machine bytes '+label)
            else:
                label=next(n for n in LINKERS if filename.startswith(n+'_'))
                a.require(data==a.read_regular(root,LINKERS[label])[0],'actual Worker target linker bytes differ '+label)
        if role=='worker-boundary':
            a.require({p for rec in WORKER_ARCHIVES.values() for p in (rec['path'],rec['receipt'])}<=set(paths),'all eleven explicitly selected Worker archive source paths required')
        elif role=='generic-worker-boundary':
            a.require({WORKER_ARCHIVES['line_break'][k] for k in ('path','receipt')}<=set(paths),'independent generic-line-break artifact source missing')
        list_name='actual_independent_build_script_outputs' if role.startswith('generic-') else 'actual_selected_build_script_outputs'
        reported=observed_report['ordinary_worker'][list_name];package_name=pkg.rsplit('/',1)[1]
        a.require(len(reported)==2 and [x['role'] for x in reported]==['trnm-worker-task-state-boundary','trnm-worker-agent'],'actual scoped Worker report build role roster differs')
        matches=[x for x in reported if x['role']==package_name]
        a.require(len(matches)==1 and set(matches[0])=={'role','cfgs','linked_libs','out_files','raw_output'}
            and matches[0]['raw_output']==row['raw'] and matches[0]['out_files']==row['out_files']
            and sorted(matches[0]['cfgs'])==cfgs and sorted(matches[0]['linked_libs'])==libs,
            'actual current Worker report raw/output archive identity differs '+role)
        for n in paths:
            a.require(n in expected_map and a.identity(a.read_regular(root,n)[0])==expected_map[n]==a.identity(a.read_regular(Path(loc['producer_root']),n)[0]),'actual split Worker source drift '+n)
        names.update(paths);names.update(x['source'] for x in generated.values())
    return names

def verify_static_result(root,scope,old_map,expected_map,locator,parent,tree,report_record):
    from pathlib import Path
    a.require(set(locator)=={'result'},'exact current Worker nine-static locator shape')
    path=Path(locator['result']);raw=a.read_regular(path.parent,path.name)[0];j=a.json_exact(raw)
    report=a.json_exact(a.read_regular(root,report_record['path'])[0]);obs=report['actual_nine_static_producers']
    a.require(a.identity(raw)==obs['raw_result'] and j['schema']=='trnm.worker-six-profiles-successor-installation.v5'
         and j['status']=='INSTALLED_STATIC_NOT_ORDINARY_EXECUTED' and j['actual_parent']=={'commit':parent,'tree':tree}
         and j['all_nine_archives_byte_identical'] is True and j['generated_four_static_consumers_executed'] is True
         and j['prior_active_publications_unchanged'] is True and j['ordinary_worker_executed'] is False
         and all(j[k] is False for k in ('production_activation','retirement_accepted','whole_chain_native','whole_worker_native')),
         'actual current nine Worker static producer machined bytes/authority scope differs')
    a.require(obs['all_nine_archives_byte_identical'] is True and obs['actual_four_static_consumers_passed'] is True
         and obs['decoded_archive_identities']==j['archive'] and obs['new_29_publication']==j['publication']
         and obs['prior_98_git_blob_readback']==j['prior_active_publication'] and obs['source_counts']==j['source_counts'] and obs['source_union_count']==675,
         'current exact nine Worker producer result/public report identity differs')
    clock=obs['current_named_clock_audit']
    a.require(clock['status']=='PASS' and clock['package_count']==30 and clock['retained_old_roster_count']==29
              and clock['reviewed_added_package']=='trnm-pq-public-verify-bridge' and clock['new_strict_roster_negative_controls_passed']==7,
              'actual versioned Worker clock current30 graph admission differs')
    aliases={'journal_byte_extent':'byte_extent','journal_record_capacity':'journal','shell_program':'shell'}
    names=set();union=set()
    a.require(set(j['archive'])==set(j['source_counts']) and len(j['archive'])==9 and len(j['commands'])==6 and all(x['returncode']==0 for x in j['commands']),'actual nine static producer archive/command roster differs')
    expected_names=set(LINKERS.values())
    for label,x in j['archive'].items():
        role=aliases.get(label,label);rec=scope[role];a.require(rec['archive']==x,'actual nine independently emitted archive bytes differ '+role)
        path=rec['receipt']['path'];source=a.json_exact(a.read_regular(root,path)[0])['sources']
        a.require(len(source)==j['source_counts'][label],'actual current independently emitted profile source count differs '+role)
        union.update(source);expected_names.update(WORKER_ARCHIVES[role].values())
    a.require(len(union)==675 and len(expected_names)==29 and set(j['publication'])=={x[len(V5):] for x in expected_names},'actual current Worker nine source union/carrier29 differs')
    for n,identity in j['publication'].items():
        p=V5+n;a.require(a.identity(a.read_regular(root,p)[0])==identity==expected_map[p],'actual current generated Worker carrier bytes differ '+p);names.add(p)
    a.require(len(j['prior_active_publication'])==98,'exact historical 98 current active native objects missing')
    for n,identity in j['prior_active_publication'].items():
        raw=a.read_regular(root,n)[0]
        a.require(a.identity(raw)=={k:identity[k] for k in ('bytes','sha256')}==old_map[n]==expected_map[n] and a.git_blob(raw)==identity['blob'],
                  'prior exact 98 Worker native source/old Git identity differs '+n);names.add(n)
    return names|union
