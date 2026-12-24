"""V5 explicit reviewed current source/registry/PQ admission."""
from __future__ import annotations
from pathlib import Path
import stat
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b,machine_admission as m
PREFIX='hia/platform/node_initialization_successor_v5/'
SCOPE=PREFIX+'scope.json'
SCOPE_SCHEMA='trnm.node-initialization.machine-consumer-scope.v5'
REVIEW_SCHEMA='trnm.node-initialization.successor-review.v5'
PQ='config/pon/pq-cross-branch-corpus-v1.json'
REGISTRY='config/hia-migration-additions-v2.json'
PLAN='docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'
TRANSITION='current_source_transition_20261224_v5'
LIFETIME_ADDITIONS=tuple(sorted((
 'config/pon/pq128-source-correspondence-current-v3.json',
 'config/pon/pq128-v2-historical-event-source-fixture/manifest.json',
 'config/pon/pq128-v2-historical-event-source-fixture/public_v3.rs.gz',
 'config/pon/pq128-v2-historical-event-source-fixture/store.rs.gz',
 'scripts/ci/pq_lifetime_current_v3.py',
 'scripts/ci/test_pq_lifetime_current_v3.py',
 'config/pon/pq128-lifetime-composition-current-v4.json',
 'config/pon/pq-root-source-correspondence-current-v4.json',
 'scripts/ci/pq_root_dependency_register_current_v4.py',
 'scripts/ci/test_pq_root_dependency_register_current_v4.py',
 'tests/fixtures/pq-root-register-v3-822b9734/Cargo.toml',
 'config/pon/w1-lifetime-current-lock-transition-v3.json',
 'scripts/ci/test_w1_lifetime_current_observation_v3.py',
 'scripts/w1_lifetime_current_observation_v3.py',
 'tests/fixtures/w1-lifetime-current-v2-lock-4e6de45/Cargo.lock',
)))
ROLES=('worker','transport','schedule','standalone','model','lifetime','coordination','da')
REGISTRY_APPEND_IDS=tuple(sorted(('worker-agent/shell-program-classification','consensus/work-schedule-history-precheck-v1','platform/tcp-frame-io-v1','platform/socket-nonblocking-v1')))
REGISTRY_NEW_IDS=('platform/socket-nodelay-v1','platform/socket-peer-addr-v1','consensus/work-schedule-target-route-v1','consensus/work-schedule-window-append-v1','platform/worker-journal-record-capacity-v1')
REGISTRY_NEW_SOURCES={
 'platform/socket-nodelay-v1':('hia/platform/socket_nodelay_v1/step.hepta',),
 'platform/socket-peer-addr-v1':('hia/platform/socket_peer_addr_v1/step.hepta',),
 'consensus/work-schedule-target-route-v1':('hia/src/consensus/work_schedule_target_route.hepta',),
 'consensus/work-schedule-window-append-v1':('hia/src/consensus/work_schedule_window_append.hepta',),
 'platform/worker-journal-record-capacity-v1':('hia/src/worker_agent/journal_record_capacity.hepta',),
}
REGISTRY_ADMITTED_A148={'hia/platform/socket_nonblocking_v1/linux_aarch64.S': (620, '5f5d1a1660dc90207bfd368afba12aa6fddecd398e5e0d6edcbbb71dd924ae8f', 'e1b032f802cd7f8ae1c1e9956bd64962d19def05'), 'hia/platform/socket_nonblocking_v1/abi_check_aarch64.c': (282, 'bc1ee2322c529273d8f3c689d689ba017287efe3f155a438347a8a0398f52eef', '09a13ead5b768a35c79e89458d0bf60ed22c101f'), 'hia/qualification/chain-socket-nonblocking-cross-target-20261224/observation.json': (15007, 'd307fee0faf6d5cbd969bbf3db7d06c1e2aa9ac9284f9e979d7c4f8487ad3298', 'f093f985b0579c6ac5b9b06e6d587ad76383b067'), 'hia/qualification/chain-socket-nonblocking-cross-target-20261224/root-replay-observation.json': (2343, '935442f6d33e1dcec1da22a6e6a107f6dcab3d398e1551754357270ef6f64e65', '8eab5553fc03d84f593a7590191dbc7137936c82')}
MODEL_CURRENT_REPORT='hia/qualification/model-wave10-root-focused-20261224-dot/report.json'
MODEL_CURRENT_MARKERS={'schema':'trnm.hia.model-wave10-root-focused-observation.v1','base_revision':b.PARENT,'actual_python':'3.12.3','passed':45,'skipped':1,'actual_new_training_claim':False,'production_activation':False,'whole_model_loop_qualified':False}
MODEL_CURRENT_TESTS={'test_llm_base_source_closure.py':(8,0),'test_llm_cell_sealed_worker_v1.py':(24,0),'test_llm_python_runtime_torch213_profile.py':(3,1),'test_llm_python_runtime_virtual_namespace.py':(4,0),'test_llm_runtime_guard_posix_path.py':(2,0),'test_llm_runtime_v5_architecture_readback.py':(4,0)}
STANDALONE_EVIDENCE={
 'hia/qualification/work-schedule-target-route-20261224-dot/report.json':{'schema':'trnm.consensus-work-schedule-target-route-standalone-qualification.v1','status':'PASS_BOTH_NATIVE_BACKENDS_ACTUAL_ORIGINAL_CHECKED_CONTEXT','node_integration_complete':False,'retirement_accepted':False,'production_activation':False,'consensus_authority':False},
 'hia/qualification/work-schedule-window-append-20261224-dot/report.json':{'schema':'trnm.consensus-work-schedule-window-append-standalone-qualification.v1','status':'PASS_BOTH_NATIVE_BACKENDS_ACTUAL_ORIGINAL_CHECKED_CONTEXT_PLUS_REAL_PACKETS','node_integration_complete':False,'retirement_accepted':False,'production_activation':False,'consensus_authority':False},
 'hia/qualification/chain-socket-nodelay-cross-target-20261224/observation.json':{'schema':'trnm.hia.experimental.socket-nodelay-cross-target-observation.v1','status':'finite_standalone_observed_pass','actual_kernel_nodelay_eintr_observed':False,'ordinary_consumer_activated':False,'physical_arm_observed':False,'production_changed':False,'whole_node_qualified':False,'original_ingress_mutation_rejected':True},
 'hia/qualification/chain-socket-peer-addr-native-20261224/observation.json':{'schema':'trnm.hia.socket-peer-addr-native-observation.v1','status':'finite_standalone_native_observed_pass','actual_kernel_eintr_observed':False,'cross_target_executed':False,'ordinary_consumer_activated':False,'physical_arm_observed':False,'production_activation':False,'whole_node_qualified':False,'original_source_mutation_refused':True},
 'hia/qualification/chain-socket-peer-addr-cross-target-20261224/observation.json':{'schema':'trnm.hia.socket-peer-addr-cross-target.observation.v1','status':'bounded_original_kernel_native_x86_64_and_qemu_aarch64_executed','physical_arm_observed':False,'ordinary_consumer_activated':False,'production_changed':False,'whole_node_qualified':False,'actual_kernel_getpeername_eintr_observed':False}
}
OLD_QUOTES=('hia/platform/node_initialization_successor_v1/','hia/platform/node_initialization_successor_v2/','hia/platform/node_initialization_successor_v3/','hia/platform/node_initialization_successor_v4/','hia/qualification/node-init-successor-rebind-')
# Scope lists exact paths externally; these role namespaces never auto-admit.
def role_path(role,name):
    a.safe_path(name)
    a.require(name not in a.GENERATED and not name.startswith(OLD_QUOTES) and not name.startswith(a.FROZEN),"historical/generated Node path forbidden")
    # Old immutable Worker root/v1/v2/shell native carrier outputs cannot be
    # replaced by the new source transition; only the new v3 and journal paths.
    if name.startswith(m.NATIVE):
        return role=='worker' and (name.startswith(m.V3) or name in {
            m.NATIVE+'journal_record_capacity_manifest.json',m.NATIVE+'journal_record_capacity_binding.rs',m.NATIVE+'journal_record_capacity_archive.hex'})
    if role=='worker':
        return name.startswith(('trillionnium/crates/trnm-worker-agent/','trillionnium/crates/trnm-worker-task-state-boundary/',
          'hia/platform/worker_','hia/src/worker_agent/','hia/tests/worker_','hia/tests/test_worker_','hia/qualification/worker-'))
    if role=='transport':
        return name=='trillionnium/Cargo.lock' or name in ('trillionnium/crates/trnm-pon-node/Cargo.toml',
          'trillionnium/crates/trnm-pon-node/src/ingress.rs') or name.startswith((
          'trillionnium/crates/trnm-transport/','trillionnium/crates/trnm-pon-node/src/ingress/',
          'hia/platform/tcp_frame_io_v1/','hia/platform/socket_nonblocking_v1/',
          'hia/qualification/tcp-frame-','hia/qualification/tcp-socket-wave10-combined-a148-dot/','hia/qualification/socket-nonblocking-'))
    if role=='schedule':
        return name.startswith(('hia/platform/research_work_schedule_history_precheck/','hia/platform/research_work_schedule_composed/',
          'hia/src/consensus/work_schedule_history_precheck.hepta','hia/qualification/work-schedule-history-','hia/qualification/research-schedule-wave10-combined-a148-dot/',
          'trillionnium/crates/trnm-pon-node/src/research_work_schedule','trillionnium/crates/trnm-pon-node/tests/research_work_schedule'))
    if role=='standalone':
        return name in ('hia/src/consensus/work_schedule_target_route.hepta','hia/src/consensus/WORK_SCHEDULE_TARGET_ROUTE.md',
          'hia/tests/rust_consensus_work_schedule_target_route_reference.rs','hia/tests/test_consensus_work_schedule_target_route.py',
          'hia/src/consensus/work_schedule_window_append.hepta','hia/src/consensus/WORK_SCHEDULE_WINDOW_APPEND.md',
          'hia/tests/rust_consensus_work_schedule_window_append_reference.rs','hia/tests/test_consensus_work_schedule_window_append.py') or name.startswith((
          'hia/platform/socket_nodelay_v1/','hia/platform/socket_peer','hia/qualification/socket-nodelay-',
          'hia/qualification/socket-peer-','hia/qualification/chain-socket-nodelay-','hia/qualification/chain-socket-peer-addr-','hia/qualification/work-schedule-target-route-','hia/qualification/work-schedule-window-append-'))
    if role=='model':
        return name in (MODEL_CURRENT_REPORT,'scripts/score_llm_public_heldout_action.py','scripts/score_llm_public_heldout_curriculum.py') or name.startswith(('scripts/llm_','scripts/test_llm_','scripts/ci/model-runtime-','evidence/model-loop-','hia/qualification/model-runtime-'))
    if role=='lifetime':
        return name in LIFETIME_ADDITIONS or name in ('scripts/ci/test_pq_lifetime_current_v2.py','scripts/ci/pq_chain_claim_guard.py','scripts/ci/test_pq_chain_claim_guard.py','scripts/ci/check_pq_research_integration.py','scripts/ci/pq_lifetime_composition.py','scripts/ci/test_pq_lifetime_composition.py','scripts/ci/test_pq_lifetime_budget.py','scripts/ci/test_pq_root_dependency_register.py','scripts/ci/test_w1_lifetime_current_observation_v2.py','scripts/ci/test_w1_qrom_closure_current_controls.py') or name.startswith(('hia/qualification/pq-lifetime-','hia/qualification/pq128-lifetime-'))
    if role=='da':
        return name.startswith(('trillionnium/crates/trnm-data-availability/','hia/platform/fixed_hash32_text_caller_v1/',
          'hia/qualification/fixed-hash32-text-'))
    if role=='coordination':
        return name in (PQ,REGISTRY,PLAN,'hia/components.json') or name.startswith((PREFIX,'hia/tests/test_node_initialization_successor_v5','scripts/ci/','.github/workflows/','hia/qualification/'))
    return False

def scope_paths(scope):
    a.require(type(scope) is dict and set(scope)=={'schema','parent','tree','paths','packages','build_scripts','registry_transition','pq_required_additions','added_executable_paths',
        'worker','worker_cli','transport','schedule','da','dynamic_inputs','evidence'} and scope['schema']==SCOPE_SCHEMA
        and scope['parent']==b.PARENT and scope['tree']==b.TREE,'V5 scope predecessor/shape differs')
    a.require(set(scope['paths'])==set(ROLES),'exact role roster differs')
    merged={k:set() for k in ('modified','added','admitted')}
    for role,groups in scope['paths'].items():
        a.require(set(groups)==set(merged),'scope role categories')
        for mode,names in groups.items():
            a.require(type(names) is list and names==sorted(set(names)),'noncanonical exact path list')
            for n in names:
                a.safe_path(n);a.require(n not in a.GENERATED and not n.startswith(OLD_QUOTES) and not n.startswith(a.FROZEN),'historical/generated path admission')
                a.require(not any(n in x for x in merged.values()),'duplicate role path')
                if mode!='admitted':
                    a.require(role_path(role,n),'unknown role/source path: '+n)
                merged[mode].add(n)
    a.require(SCOPE in merged['added'] and {PQ,REGISTRY,PLAN}<=merged['modified'],'exact central source transition absent')
    executables=scope['added_executable_paths'];a.require(type(executables) is list and executables==sorted(set(executables)) and set(executables)<=merged['added'], 'exact added executable-mode roster differs')
    a.require(all(n.endswith(('.sh','.py','.elf')) for n in executables),'unknown executable source role')
    a.require(scope['packages']==sorted(set(scope['packages'])) and set(scope['build_scripts'])<=a.BUILD_ENTRIES,'package/build graph shape or unknown entry')
    for pin in scope['build_scripts'].values():a.pin(pin)
    q=scope['pq_required_additions'];a.require(type(q) is list and q==sorted(set(q)) and set(LIFETIME_ADDITIONS)<=set(q)
       and set(q)<=merged['added'],'explicit new PQ required names absent or unreviewed')
    reg=scope['registry_transition'];a.require(set(reg)=={'append_existing_ids','new_foundation_ids'}
       and reg['append_existing_ids']==sorted(set(reg['append_existing_ids'])) and type(reg['new_foundation_ids']) is list
       and len(set(reg['new_foundation_ids']))==len(reg['new_foundation_ids'])
       and tuple(reg['append_existing_ids'])==REGISTRY_APPEND_IDS and tuple(reg['new_foundation_ids'])==REGISTRY_NEW_IDS,'explicit registry row transition differs')
    a.require(set(scope['worker'])==set(m.WORKER_ARCHIVES),'exact current Worker archive roles differ')
    a.require(set(scope['transport'])=={'tcp','nonblock'},'exact current transport artifact roles differ')
    a.require(set(scope['schedule'])=={'precheck','composed'},'both independently emitted current schedule roles required')
    a.require(scope['da']['mode']=='fresh' and set(scope['da'])=={'mode','artifact','report'},'explicit fresh current combined DA actual evidence required')
    a.require(type(scope['evidence']) is list and scope['evidence'],'actual independent scope evidence roster absent')
    for row in scope['evidence']:
        a.require(set(row)=={'path','identity','fields'} and type(row['fields']) is dict and row['fields']
            and ('schema' in row['fields'] or 'status' in row['fields']),'exact evidence marker shape')
        a.safe_path(row['path']);a.pin(row['identity'])
    actual={r['path']:r['fields'] for r in scope['evidence']}
    a.require(all(n in actual and all(actual[n].get(k)==x for k,x in fields.items()) for n,fields in STANDALONE_EVIDENCE.items()),'literal current standalone evidence/status/false authority markers differ')
    a.require(len(actual)==len(scope['evidence']) and MODEL_CURRENT_REPORT in actual and all(actual[MODEL_CURRENT_REPORT].get(k)==x for k,x in MODEL_CURRENT_MARKERS.items()),'duplicate evidence or missing exact current model focused report')
    return merged

def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)['sha256']==scope_sha and a.identity(review_raw)['sha256']==review_sha,'external review/scope identity differs')
    scope=a.json_exact(scope_raw);expected=scope_paths(scope);review=a.json_exact(review_raw)
    a.require(set(review)=={'schema','base_commit','scope_sha256','modified','added','admitted'} and
       review['schema']==REVIEW_SCHEMA and review['base_commit']==b.PARENT and review['scope_sha256']==scope_sha,'external review predecessor/scope differs')
    for role,names in expected.items():
        a.require(type(review[role]) is dict and set(review[role])==names,'unreviewed or missing exact '+role)
        for n,row in review[role].items():
            if role=='modified':
                a.require(set(row)=={'before','after'} and row['before']!=row['after'],'modified source identity shape')
                a.pin(row['before']);a.pin(row['after'])
            else:a.pin(row)
    a.require(review['added'][SCOPE]==a.identity(scope_raw),'scope not bound in source review')
    return scope,review


def verify_machine_sources(root,scope,prior_v4_scope,prior_v3_scope,old_map,expected_map,review,dynamic):
    names=m.verify_worker(root,scope['worker'],expected_map,prior_v3_scope['artifacts'])
    names.update(m.verify_cli(root,scope['worker_cli'],b.PARENT,expected_map,review))
    tcp=scope['transport']['tcp'];oldtcp=prior_v4_scope['transport']['artifact']
    a.require(all(tcp[k]==oldtcp[k] for k in ('path','encoded','archive','members')),'TCP previous machine archive/object bytes changed')
    arc=a.verify_artifact(root,tcp)
    sources=a.tcp_manifest(root,tcp['receipt']['path'],arc)
    names.update(m.verify_current_sources(root,sources,expected_map,{tcp['path'],tcp['receipt']['path']}))
    names.update((tcp['path'],tcp['receipt']['path']))
    names.update(m.verify_nonblocking_archive(root,scope['transport']['nonblock'],expected_map))
    names.update(m.verify_schedule(root,scope['schedule']['precheck'],expected_map))
    names.update(m.verify_composed_schedule(root,scope['schedule']['composed'],expected_map))
    names.update(verify_model_current(root,expected_map))
    da=scope['da'];mode=da['mode'];record=da['artifact'];old=prior_v3_scope['artifacts']['da:manifest']
    a.require(all(record[k]==old[k] for k in ('path','encoded','archive','members')),'DA prior native machine bytes differ')
    arc=a.verify_artifact(root,record)
    if mode=='fresh':
        row=scope['dynamic_inputs']['da'];paths=row['paths']
    else:
        a.require(record==old,'prior-only DA artifact/manifest cannot change without fresh actual evidence')
        paths=prior_v3_scope['dynamic_inputs'][m.DA_BUILD]['paths']
    dsrc=a.da_build_pins(root,paths);names.update(m.verify_current_sources(root,dsrc,expected_map))
    names.update((record['path'],record['receipt']['path']))
    if mode=='prior-machine-source-only':
        a.require(all(n in old_map and expected_map[n]==old_map[n] for n in set(dsrc)|{record['path'],record['receipt']['path']}),
          'DA prior machine-only sources not exact old actual identities')
    else:
        row=da['report'];raw=a.read_regular(root,row['path'])[0];j=a.json_exact(raw)
        a.require(a.identity(raw)==row['identity'] and all(k in j and j[k]==x for k,x in row['fields'].items()),'DA fresh actual independent current report differs')
        a.require(j['schema']=='trnm.hia.da-wave10-current-cargo-graph.v1' and j['base_revision']==b.PARENT
                  and j['selected_rust_original_oracle_cases']==8845 and all(j[k] is False for k in ('whole_node_qualified','production_activation','cryptographic_acceptance')),
                  'DA fresh current qualification scope differs')
        modes=j['actual_modes']
        a.require(set(modes)=={'default','selected'} and all(modes[k]['actual_count']==v and modes[k]['runtime_exit']==modes[k]['strict_clippy_exit']==0
                  for k,v in (('default',1),('selected',2))) and not modes['default']['binary']['actual_native_symbol_lines']
                  and all(not x['rlib']['actual_native_symbol_lines'] for x in modes.values())
                  and len(modes['selected']['binary']['actual_native_symbol_lines'])==1
                  and modes['selected']['binary']['actual_native_symbol_lines'][0].endswith(' T trnm_manifest_hash32_hia_v1'),
                  'DA actual default/selected Rust tests/strict and native symbol scope differs')
        a.require(len(j['actual_local_source_identities'])==303 and len(j['actual_workspace_manifest_and_lock_identities'])==31,
                  'DA fresh actual local/workspace source roster differs')
        names.update(m.verify_current_sources(root,j['actual_local_source_identities'],expected_map))
        names.update(m.verify_current_sources(root,j['actual_workspace_manifest_and_lock_identities'],expected_map))
        matches=[x for x in j['actual_selected_dynamic_outputs'] if x['actual_build_script_output']==scope['dynamic_inputs']['da']['raw']]
        a.require(len(matches)==1 and matches[0]['link_arg_scope']=='trnm-cell only'
                  and matches[0]['actual_archive']==arc and set(matches[0]['dynamic_paths'])==set(paths),
                  'DA raw current selected dynamic report identity differs')
        names.add(row['path'])
    names.update(m.verify_dynamic(root,scope['dynamic_inputs'],dynamic,expected_map,mode,{'transport-tcp','transport-nonblock','transport-combined'}))
    m04_name='hia/qualification/tcp-socket-wave10-combined-a148-dot/report.json'
    m04=a.json_exact(a.read_regular(root,m04_name)[0])
    a.require(m04['schema']=='trnm.hia.m04-tcp-socket-wave10-actual.v1' and m04['base_revision']==b.PARENT
              and m04['default_unselected_retains_rust'] is True and m04['production_activation'] is False
              and m04['ordinary_whole_node_qualified'] is False, 'M04 fresh current actual report scope differs')
    suites=m04['actual_rust_cargo_suites']
    a.require(set(suites)=={k+'-'+s for k in ('default','tcp','nonblock','combined') for s in ('test','clippy')}
              and all(suites[k+'-test']['exit']==0 and suites[k+'-test']['passed']==n and suites[k+'-clippy']['exit']==0
                      and suites[k+'-clippy']['strict'] is True for k,n in (('default',13),('tcp',13),('nonblock',16),('combined',16))),
              'M04 fresh current test/strict suite roster differs')
    for role in ('tcp','nonblock','combined'):
        row=scope['dynamic_inputs']['transport-'+role]
        matches=[x for x in m04['actual_selected_dynamic_outputs'][role] if x['actual_output']==row['raw']]
        a.require(len(matches)==1 and sorted(set(matches[0]['relative_rerun_paths']))==row['paths']
                  and set(matches[0]['cfg'])<=set(row['cfgs'])
                  and {'static='+x for x in matches[0]['static_libs']}<=set(row['link_libs']),
                  'M04 actual selected report dynamic receipt differs '+role)
    names.add(m04_name)
    worker_report=a.json_exact(a.read_regular(root,scope['worker_cli']['report']['path'])[0])
    for role,pkg in (('worker-boundary','trnm-worker-task-state-boundary'),('worker-agent','trnm-worker-agent')):
        row=scope['dynamic_inputs'][role]
        matches=[x for x in worker_report['ordinary_worker']['actual_selected_build_script_outputs'] if x['role']==pkg and x['raw_output']==row['raw']]
        a.require(len(matches)==1 and sorted(matches[0]['cfgs'])==row['cfgs'] and sorted(matches[0]['linked_libs'])==row['link_libs'],
                  'Worker actual current selected report/raw dynamic differs '+role)
    lifetime_name='hia/qualification/lifetime-ci-wave10-final-a148-dot/observation.json'
    lifetime=a.json_exact(a.read_regular(root,lifetime_name)[0])
    a.require(lifetime['schema']=='trnm.hia.wave10.final-a148.lifetime-ci-local-observation.v1'
              and lifetime['status']=='finite_local_source_bound_original_and_successor_tests_pass'
              and lifetime['source_binding']['base_commit']==b.PARENT
              and lifetime['source_binding']['reviewed_source_count']==209
              and lifetime['qualification']['actual_lifetime_failure_bound'] is None
              and all(value is False for k,value in lifetime['qualification'].items() if k!='actual_lifetime_failure_bound'),
              'fresh current lifetime/CI report authority differs')
    names.add(lifetime_name)
    evidence=scope['evidence'];a.require(len({x['path'] for x in evidence})==len(evidence),'duplicate independent evidence path')
    for row in evidence:
        raw=a.read_regular(root,row['path'])[0];j=a.json_exact(raw)
        a.require(a.identity(raw)==row['identity'] and all(k in j and j[k]==value for k,value in row['fields'].items()),
            'current exact scope evidence differs: '+row['path'])
        names.add(row['path'])
    a.require(names<=set(expected_map),'current independent producer/evidence sources outside reviewed union')
    return names

def verify_model_current(root,expected_map):
    report=a.json_exact(a.read_regular(root,MODEL_CURRENT_REPORT)[0])
    a.require(all(k in report and report[k]==x for k,x in MODEL_CURRENT_MARKERS.items()),'fresh actual model focused scope differs')
    helper='scripts/llm_python_runtime_contract.py'
    a.require(a.identity(a.read_regular(root,helper)[0])==report['current_helper']==expected_map[helper],
       'current model helper exact focused source differs')
    a.require(set(report['tests'])==set(MODEL_CURRENT_TESTS),'current focused model test roster differs')
    names={helper,MODEL_CURRENT_REPORT}
    for filename,(passed,skipped) in MODEL_CURRENT_TESTS.items():
        row=report['tests'][filename];name='scripts/'+filename
        a.require(row['passed']==passed and row['skipped']==skipped and a.identity(a.read_regular(root,name)[0])==row['exact_test_source']==expected_map[name],
            'current focused exact model test source/result differs: '+name)
        names.add(name)
    return names

def registry_admitted_names(root,old_raw,new_raw,parent_tree,expected_names):
    # Permit only the four exact pre-existing a148 additive witnesses, not
    # arbitrary outside-census paths promoted by adding a registry test row.
    before=a.json_exact(old_raw)['native_foundations'];after=a.json_exact(new_raw)['native_foundations']
    old=next(x for x in before if x['id']=='platform/socket-nonblocking-v1')
    new=next(x for x in after if x['id']=='platform/socket-nonblocking-v1')
    appended=set(new['tests'][len(old['tests']):])
    a.require(set(REGISTRY_ADMITTED_A148)<=appended and not set(REGISTRY_ADMITTED_A148)&set(old['tests']),
              'exact prior a148 registry witness transition differs')
    for path,(size,digest,blob) in REGISTRY_ADMITTED_A148.items():
        raw,token=a.read_regular(root,path)
        a.require(parent_tree.get(path)==('100644','blob',blob) and a.git_blob(raw)==blob
                 and a.identity(raw)=={'bytes':size,'sha256':digest}==expected_names[path]
                 and stat.S_IMODE(token[2])==0o644,
                 'prior a148 registry witness actual Git/bytes/mode differs: '+path)
    return set(REGISTRY_ADMITTED_A148)


def validate_registry(root,old_raw,new_raw,expected_names,reg):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k!='native_foundations'),'registry unrelated authority changed')
    before,after=old['native_foundations'],new['native_foundations']
    n=len(before);ids=[x['id'] for x in before];newids=reg['new_foundation_ids'];append=reg['append_existing_ids']
    a.require([x['id'] for x in after[:n]]==ids and [x['id'] for x in after[n:]]==newids
        and len(set(ids+newids))==len(after) and set(append)<=set(ids),'exact registry old rows/order/new append differs')
    modified=set()
    for x,y in zip(before,after[:n]):
        if x['id'] not in append:a.require(x==y,'unrelated historical registry row changed');continue
        modified.add(x['id'])
        a.require(set(x)==set(y) and all(x[k]==y[k] for k in x if k not in ('scope','tests'))
            and y['node_integration_complete'] is False and y['retirement_accepted'] is False,'old foundation sources/closure changed')
        a.require(y['scope'].startswith(x['scope']) and len(y['scope'])>len(x['scope'])
            and y['tests'][:len(x['tests'])]==x['tests'] and len(y['tests'])>len(x['tests'])
            and len(set(y['tests']))==len(y['tests']),'old reviewed scope/witness list is not append-only')
        for path in y['tests'][len(x['tests']):]:
            a.require(path.startswith('hia/') and path in expected_names,'new witness outside reviewed HIA paths');a.read_regular(root,path)
    a.require(modified==set(append),'expected reviewed registry append absent')
    sources=set(n for row in before for n in row['sources'])
    for row in after[n:]:
        if row['id'] in REGISTRY_NEW_SOURCES:a.require(tuple(row['sources'])==REGISTRY_NEW_SOURCES[row['id']], 'new exact foundation source roster differs')
        a.require(set(row)==set(before[-1]) and type(row['scope']) is str and row['scope'] and row['sources'] and row['tests']
          and len(set(row['sources']))==len(row['sources']) and len(set(row['tests']))==len(row['tests'])
          and row['node_integration_complete'] is False and row['retirement_accepted'] is False,'new foundation closure/shape differs')
        for path in row['sources']:
            a.require(path.startswith('hia/') and path.endswith('.hepta') and path not in sources and path in expected_names,'new foundation source duplicate or outside reviewed union');a.read_regular(root,path);sources.add(path)
        for path in row['tests']:
            a.require(path.startswith('hia/') and path in expected_names,'new foundation witness outside reviewed union');a.read_regular(root,path)

def validate_pq(old_raw,new_raw,review,capture,additions):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION} and all(old[k]==new[k] for k in old if k not in ('pinned_blobs','required_paths')),
        'earlier PQ historical authority changed')
    before,after=old['pinned_blobs'],new['pinned_blobs'];newpaths=set(additions)
    a.require(len(before)==3758 and len(old['required_paths'])==3662 and not set(before)&newpaths
       and set(after)==set(before)|newpaths and new['required_paths']==old['required_paths']+additions
       and newpaths<=set(review['added']),'exact current PQ old roster and explicit added required paths differ')
    changed={n for n in before if before[n]!=after[n]};a.require(changed==set(before)&set(review['modified']) and changed,'exact existing changed PQ pin map differs')
    rec=new[TRANSITION];a.require(rec['schema']=='trnm-pq-reviewed-current-source-transition-v1' and rec['previous_source_commit']==b.PARENT
       and rec['previous_corpus']==a.full_identity(old_raw) and rec['unchanged_pinned_blob_count']==len(before)-len(changed)
       and rec['previous_required_path_count']==3662 and rec['required_path_count']==len(new['required_paths'])
       and rec['required_path_additions']==additions and set(rec['current_pinned_blob_changes'])==changed
       and set(rec['added_pinned_blobs'])==newpaths and all(rec[k] is False for k in ('prior_source_records_are_current_acceptance','cryptographic_acceptance','production_activation','whole_chain_native_qualification')),
       'exact V5 PQ transition record differs')
    for n in changed:
        row=rec['current_pinned_blob_changes'][n];a.require(row['previous']=={**review['modified'][n]['before'],'git_blob':before[n]}
           and row['current']==a.full_identity(capture[n][0]) and row['current']['git_blob']==after[n],'exact old/current PQ pin differs')
    for n in newpaths:
        raw=capture[n][0];a.require(review['added'][n]==a.identity(raw) and rec['added_pinned_blobs'][n]==a.full_identity(raw)
           and after[n]==a.git_blob(raw),'exact new PQ source pin differs')
    return len(changed),len(newpaths)
