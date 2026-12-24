"""V7 explicit reviewed current source/registry/PQ admission."""
from __future__ import annotations
from pathlib import Path
import stat
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b,worker_admission as w,source_census as census,transport_admission as tm,persistent_admission as pm,crypto_admission as cm,package_admission as pk,schedule_admission as sm
import re
from hia.platform.node_initialization_successor_v6 import machine_admission as m
PREFIX='hia/platform/node_initialization_successor_v7/'
SCOPE=PREFIX+'scope.json'
SCOPE_SCHEMA='trnm.node-initialization.machine-consumer-scope.v7'
REVIEW_SCHEMA='trnm.node-initialization.successor-review.v7'
PQ='config/pon/pq-cross-branch-corpus-v1.json'
REGISTRY='config/hia-migration-additions-v2.json'
PLAN='docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'
TRANSITION='current_source_transition_20261224_v7'
# Minimum exact new lifetime/graph source names will be frozen on actual
# current final combined source. No provisional scope can be admitted.
LIFETIME_ADDITIONS=('.github/workflows/hia-current-cargo-graph-v49.yml', 'config/pon/hia-current-cargo-graph-v49.json', 'config/pon/pq-root-source-correspondence-current-v6.json', 'config/pon/pq128-lifetime-composition-current-v6.json', 'config/pon/pq128-source-correspondence-current-v5.json', 'config/pon/pq128-v4-historical-event-source-fixture/da-cell-pq.rs.gz', 'config/pon/pq128-v4-historical-event-source-fixture/manifest.json', 'config/pon/w1-lifetime-current-lock-transition-v4.json', 'hia/platform/pq_public_verify_caller_v1/build_static.py', 'hia/platform/pq_spki_id_caller_v1/build_static.py', 'hia/qualification/current-cargo-graph-v49/normalized-graphs.json.gz', 'scripts/ci/hia_exact_ci_graph_v49.py', 'scripts/ci/pq_lifetime_current_v5.py', 'scripts/ci/pq_lifetime_v4_historical_fixture.py', 'scripts/ci/pq_root_dependency_register_current_v6.py', 'scripts/ci/test_hia_exact_ci_graph_v49.py', 'scripts/ci/test_pq_lifetime_current_v5.py', 'scripts/ci/test_pq_root_dependency_register_current_v6.py', 'scripts/ci/test_w1_lifetime_current_observation_v4.py', 'scripts/w1_lifetime_current_observation_v4.py', 'scripts/w1_lifetime_historical_store_fixture.py', 'tests/fixtures/pq-root-register-current-v5-a85ac/Cargo.toml', 'tests/fixtures/pq-root-register-current-v5-a85ac/crypto-primitives-Cargo.toml', 'tests/fixtures/pq-root-register-current-v5-a85ac/crypto-primitives-lib.rs', 'tests/fixtures/pq-root-register-current-v5-a85ac/workspace-Cargo.toml', 'tests/fixtures/w1-lifetime-current-v3-lock-8edffc81/Cargo.lock', 'trillionnium/crates/trnm-crypto-primitives/src/pq_public_verify_observation.rs', 'trillionnium/crates/trnm-crypto-primitives/tests/pq_public_verify_static.rs', 'trillionnium/crates/trnm-data-availability/native/pq_public_spki_id_selfhost.hex', 'trillionnium/crates/trnm-data-availability/src/bin/cell_pq_spki_id_native/mod.rs', 'trillionnium/crates/trnm-data-availability/tests/cell_pq_public_key_id_cli.rs', 'trillionnium/crates/trnm-pq-public-verify-bridge/Cargo.toml', 'trillionnium/crates/trnm-pq-public-verify-bridge/build.rs', 'trillionnium/crates/trnm-pq-public-verify-bridge/native/pq_public_signature_selfhost.hex', 'trillionnium/crates/trnm-pq-public-verify-bridge/src/lib.rs')
ROLES=('worker','transport','schedule','standalone','model','lifetime','persistent','auth','coordination','da','m00','m05')
REGISTRY_APPEND_IDS=('consensus/work-schedule-anchor-append-v1', 'consensus/work-schedule-history-precheck-v1', 'consensus/work-schedule-target-route-v1', 'consensus/work-schedule-window-append-v1', 'crypto/fixed-hash32-text-v1', 'platform/socket-nodelay-v1', 'platform/socket-nonblocking-v1', 'platform/socket-peer-addr-v1', 'platform/socket-timeout-v1', 'platform/sqlite-reserve-growth-v1', 'platform/tcp-frame-io-v1', 'platform/worker-journal-byte-extent-v1', 'platform/worker-journal-record-capacity-v1')
# Reviewed final registry distinguishes witness-only updates (exact old scope
# unchanged) from the one genuine append to a narrative scope. The historical
# validator required nonempty scope append for every row; do not rewrite the
# actual previous descriptions merely to satisfy that older role.
REGISTRY_WITNESS_ONLY_IDS=tuple(n for n in REGISTRY_APPEND_IDS if n!='platform/sqlite-reserve-growth-v1')

REGISTRY_NEW_IDS=('platform/worker-journal-append-line-break-v1', 'platform/worker-journal-blank-record-v1', 'protocol/state-root-partition-projection-v1')
REGISTRY_NEW_SOURCES={'platform/worker-journal-append-line-break-v1': ('hia/src/worker_agent/journal_append_line_break.hepta',), 'platform/worker-journal-blank-record-v1': ('hia/src/worker_agent/journal_blank_record.hepta',), 'protocol/state-root-partition-projection-v1': ('hia/src/protocol/state_root_partition_projection.hepta',)}
REGISTRY_CALLER_EXTENSION_IDS=('mempool/lane_quota', 'platform/pq-public-authentication', 'types/market-reputation')
MODEL_CURRENT_REPORT='hia/qualification/model-wave10-root-focused-20261224-dot/report.json'
MODEL_CURRENT_MARKERS={'schema':'trnm.hia.model-wave10-root-focused-observation.v1','base_revision':'a148b0c21cc5433bcb06a5e684516be0747b0261','actual_python':'3.12.3','passed':45,'skipped':1,'actual_new_training_claim':False,'production_activation':False,'whole_model_loop_qualified':False}
MODEL_CURRENT_TESTS={'test_llm_base_source_closure.py':(8,0),'test_llm_cell_sealed_worker_v1.py':(24,0),'test_llm_python_runtime_torch213_profile.py':(3,1),'test_llm_python_runtime_virtual_namespace.py':(4,0),'test_llm_runtime_guard_posix_path.py':(2,0),'test_llm_runtime_v5_architecture_readback.py':(4,0)}
STANDALONE_EVIDENCE={
 'hia/qualification/work-schedule-target-route-20261224-dot/report.json':{'schema':'trnm.consensus-work-schedule-target-route-standalone-qualification.v1','status':'PASS_BOTH_NATIVE_BACKENDS_ACTUAL_ORIGINAL_CHECKED_CONTEXT','node_integration_complete':False,'retirement_accepted':False,'production_activation':False,'consensus_authority':False},
 'hia/qualification/work-schedule-window-append-20261224-dot/report.json':{'schema':'trnm.consensus-work-schedule-window-append-standalone-qualification.v1','status':'PASS_BOTH_NATIVE_BACKENDS_ACTUAL_ORIGINAL_CHECKED_CONTEXT_PLUS_REAL_PACKETS','node_integration_complete':False,'retirement_accepted':False,'production_activation':False,'consensus_authority':False},
 'hia/qualification/chain-socket-nodelay-cross-target-20261224/observation.json':{'schema':'trnm.hia.experimental.socket-nodelay-cross-target-observation.v1','status':'finite_standalone_observed_pass','actual_kernel_nodelay_eintr_observed':False,'ordinary_consumer_activated':False,'physical_arm_observed':False,'production_changed':False,'whole_node_qualified':False,'original_ingress_mutation_rejected':True},
 'hia/qualification/chain-socket-peer-addr-native-20261224/observation.json':{'schema':'trnm.hia.socket-peer-addr-native-observation.v1','status':'finite_standalone_native_observed_pass','actual_kernel_eintr_observed':False,'cross_target_executed':False,'ordinary_consumer_activated':False,'physical_arm_observed':False,'production_activation':False,'whole_node_qualified':False,'original_source_mutation_refused':True},
 'hia/qualification/chain-socket-peer-addr-cross-target-20261224/observation.json':{'schema':'trnm.hia.socket-peer-addr-cross-target.observation.v1','status':'bounded_original_kernel_native_x86_64_and_qemu_aarch64_executed','physical_arm_observed':False,'ordinary_consumer_activated':False,'production_changed':False,'whole_node_qualified':False,'actual_kernel_getpeername_eintr_observed':False}
 ,
 'hia/qualification/chain-socket-fixed-timeout-cross-target-20261224/observation.json':{'schema':'trnm.hia.experimental.socket-fixed-timeout-cross-target-observation.v1','status':'finite_standalone_native_x86_64_and_qemu_aarch64_observed_pass','whole_node_qualified':False,'ordinary_consumer_activated':False,'whole_chain_native':False,'physical_arm_observed':False,'production_changed':False},
 'hia/qualification/work-schedule-anchor-append-wave11-dot/report.json':{'schema':'trnm.consensus-work-schedule-anchor-append-standalone-qualification.v1','status':'PASS_BOTH_NATIVE_BACKENDS_ACTUAL_ORIGINAL_COMPLETE_CHECKED_RECEIPTS','production_activation':False,'retirement_accepted':False,'node_integration_complete':False,'consensus_authority':False},
 'hia/qualification/worker-journal-byte-extent-37a69-20261224-dot/observation.json':{'schema':'trnm.worker-journal-byte-extent-selected-consumer.v1','status':'PASS_ISOLATED_SELECTED_CANDIDATE','production_activation':False,'retirement_accepted':False,'whole_chain_native':False},
 'hia/qualification/model-public-boolq-20261224/actual-execution.json':{'schema':'trnm-public-boolq-actual-execution-v1','actual_total_forward_count':192,'no_retraining':True,'decoder_exact_replay_byte_identical':True,'publisher_dataset':'google/boolq','publisher_revision':'35b264d03638db9f4ce671b711558bf7ff0f80d5','source_parent':'7854f0dbd84a5686aee80c04cf535d1bccc64949'},
 'hia/qualification/model-public-boolq-20261224/action-scores.json':{'schema':'trnm-public-boolq-action-score-readback-v1','majority_baseline_correct':42,'authority':{'hepta_final_use':False,'independent_accepted':False,'installation_authorized':False,'prospective_accepted':False,'public_reward_eligible':False,'selection_authorized':False}}
}
# Current registration includes exact historical standalone leaf witnesses;
# independent current combined Worker runtime is admitted separately.
STANDALONE_EVIDENCE.update({
 'hia/qualification/worker-journal-append-line-break-20261224-dot/observation.json':{'schema':'trnm.worker-journal-append-line-break-selected-consumer.v1','status':'PASS_ISOLATED_SELECTED_CANDIDATE_NEXT_WAVE','final_parent_pending':True,'production_activation':False,'retirement_accepted':False,'whole_worker_native':False,'whole_chain_native':False,'cross_target_qualification':False},
 'hia/qualification/worker-journal-blank-record-joint-20261224-dot/observation.json':{'schema':'trnm.worker-journal-blank-record-selected-joint-candidate.v1','status':'PASS_ISOLATED_JOINT_SELECTED_CANDIDATE_NEXT_WAVE','final_parent_pending':True,'production_activation':False,'retirement_accepted':False,'whole_worker_native':False,'whole_chain_native':False,'node_integration_complete':False,'cross_target_qualification':False},
 'hia/qualification/chain-v3-native-root-partition-projection-standalone-20261224/observation.json':{'schema':'trnm.protocol.state-root-partition-projection-native-standalone-observation.v1','production_activation':False},
 'hia/qualification/chain-v3-native-root-partition-projection-standalone-20261224/normalized-observation.json':{'schema':'trnm.protocol.state-root-partition-projection-native-standalone-normalized-observation.v1','production_activation':False},
})
OLD_QUOTES=('hia/platform/node_initialization_successor_v1/','hia/platform/node_initialization_successor_v2/','hia/platform/node_initialization_successor_v3/','hia/platform/node_initialization_successor_v4/','hia/qualification/node-init-successor-rebind-')
# Scope lists exact paths externally; these role namespaces never auto-admit.
def role_path(role,name):
    a.safe_path(name)
    a.require(name not in a.GENERATED and not name.startswith(OLD_QUOTES+('hia/platform/node_initialization_successor_v5/','hia/platform/node_initialization_successor_v6/','hia/qualification/node-init-successor-rebind-v5-','hia/qualification/node-init-successor-rebind-v6-')) and not name.startswith(a.FROZEN),"historical/generated Node path forbidden")
    # Old immutable Worker root/v1/v2/shell native carrier outputs cannot be
    # replaced by the new source transition; only the new v3 and journal paths.
    if name.startswith(m.NATIVE):
        return role=='worker' and (name.startswith(w.V5) or name in {x for label in ('line_break','blank_record') for x in w.WORKER_ARCHIVES[label].values()})
    if role=='worker':
        return name.startswith(('trillionnium/crates/trnm-worker-agent/','trillionnium/crates/trnm-worker-task-state-boundary/',
          'hia/platform/worker_','hia/src/worker_agent/','hia/tests/worker_','hia/tests/test_worker_','hia/qualification/worker-'))
    if role=='transport':
        return name=='trillionnium/Cargo.lock' or name in ('trillionnium/crates/trnm-pon-node/Cargo.toml',
          'trillionnium/crates/trnm-pon-node/src/ingress.rs') or name.startswith((
          'trillionnium/crates/trnm-transport/','trillionnium/crates/trnm-pon-node/src/ingress/',
          'hia/platform/tcp_frame_io_v1/','hia/platform/socket_nonblocking_v1/','hia/platform/socket_nodelay_v1/','hia/platform/socket_peer_addr_v1/','hia/platform/socket_timeout_v1/',
          'hia/qualification/tcp-frame-','hia/qualification/tcp-socket-wave10-combined-a148-dot/','hia/qualification/socket-nonblocking-','hia/qualification/socket-platform-wave11-combined-3c6d-dot/','hia/qualification/chain-socket-'))
    if role=='schedule':
        return name.startswith(('hia/platform/research_work_schedule_history_precheck/','hia/platform/research_work_schedule_composed/',
          'hia/src/consensus/work_schedule_history_precheck.hepta','hia/qualification/work-schedule-history-','hia/qualification/research-schedule-wave11-combined-3c6d-dot/','hia/qualification/node-owner-spawn-fence-wave11-dot/',
          'trillionnium/crates/trnm-pon-node/src/research_work_schedule','trillionnium/crates/trnm-pon-node/tests/research_work_schedule'))
    if role=='standalone':
        return name in ('hia/platform/state_root_partition_projection_v1/CONTRACT.md','hia/platform/state_root_partition_projection_v1/rust_reference_bench.rs','hia/src/protocol/state_root_partition_projection.hepta','hia/src/consensus/work_schedule_target_route.hepta','hia/src/consensus/WORK_SCHEDULE_TARGET_ROUTE.md',
          'hia/tests/rust_consensus_work_schedule_target_route_reference.rs','hia/tests/test_consensus_work_schedule_target_route.py',
          'hia/src/consensus/work_schedule_window_append.hepta','hia/src/consensus/WORK_SCHEDULE_WINDOW_APPEND.md',
          'hia/tests/rust_consensus_work_schedule_window_append_reference.rs','hia/tests/test_consensus_work_schedule_window_append.py','hia/src/consensus/work_schedule_anchor_append.hepta','hia/src/consensus/WORK_SCHEDULE_ANCHOR_APPEND.md','hia/tests/rust_consensus_work_schedule_anchor_append_reference.rs','hia/tests/test_consensus_work_schedule_anchor_append.py') or name.startswith((
          'hia/platform/socket_nodelay_v1/','hia/platform/socket_peer','hia/qualification/socket-nodelay-',
          'hia/qualification/socket-peer-','hia/qualification/chain-socket-nodelay-','hia/qualification/chain-socket-peer-addr-','hia/qualification/work-schedule-target-route-','hia/qualification/work-schedule-window-append-','hia/qualification/work-schedule-anchor-append-','hia/platform/socket_timeout_v1/'))
    if role=='model':
        return name in (MODEL_CURRENT_REPORT,'scripts/score_llm_public_heldout_action.py','scripts/score_llm_public_heldout_curriculum.py','scripts/decode_llm_public_boolq_parquet.py','scripts/fetch_llm_public_boolq_rows.py','scripts/build_llm_public_boolq_subset.py','scripts/test_llm_runtime_public_boolq_action_score.py','scripts/score_llm_public_boolq_action.py') or name.startswith(('scripts/llm_','scripts/test_llm_','scripts/ci/model-runtime-','evidence/model-loop-','hia/qualification/model-runtime-','hia/qualification/model-public-boolq-'))
    if role=='lifetime':
        return name in (LIFETIME_ADDITIONS or ()) or name in ('scripts/ci/test_pq_lifetime_current_v2.py','scripts/ci/pq_chain_claim_guard.py','scripts/ci/test_pq_chain_claim_guard.py','scripts/ci/check_pq_research_integration.py','scripts/ci/pq_lifetime_composition.py','scripts/ci/test_pq_lifetime_composition.py','scripts/ci/test_pq_lifetime_budget.py','scripts/ci/test_pq_root_dependency_register.py','scripts/ci/test_w1_lifetime_current_observation_v2.py','scripts/ci/test_w1_qrom_closure_current_controls.py','scripts/ci/test_pq_lifetime_current_v3.py','scripts/ci/test_pq_root_dependency_register_current_v4.py') or name.startswith(('hia/qualification/pq-lifetime-','hia/qualification/pq128-lifetime-','config/pon/pq128-v4-historical-event-source-fixture/'))
    if role=='persistent':
        return name in ('trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml','trillionnium/crates/trnm-sqlite-io-boundary/build.rs','trillionnium/crates/trnm-sqlite-io-boundary/build_reserve_growth.rs','trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs','trillionnium/crates/trnm-sqlite-io-boundary/src/vfs.rs','trillionnium/crates/trnm-sqlite-io-boundary/src/ledger_selected.rs','trillionnium/crates/trnm-sqlite-io-boundary/src/ledger_selected_tests.rs',m.M15_ARCHIVE,m.M15_MANIFEST) or name.startswith(('hia/platform/sqlite_reserve_growth_v1/','hia/qualification/sqlite-reserve-growth-wave11-'))
    if role=='auth':
        return name in ('trillionnium/crates/trnm-pon-node/src/store.rs','trillionnium/crates/trnm-pon-node/src/lib.rs','trillionnium/crates/trnm-pon-node/src/native_process_owner_fence.rs','trillionnium/crates/trnm-pon-node/src/authenticated_migration.rs','trillionnium/crates/trnm-pon-node/src/growth/observer.rs','trillionnium/crates/trnm-pon-node/src/growth_rehearsal.rs','trillionnium/crates/trnm-pon-node/src/ingress/hia_classical_auth.rs','hia/platform/node_authenticated_ingress/ready_build_v1.py','hia/platform/node_authenticated_ingress/ready_ci.py','hia/platform/node_authenticated_ingress/ready_current_support.py','hia/platform/node_authenticated_ingress/ready_entry_v1.S','hia/platform/node_authenticated_ingress/README.md','trillionnium/crates/trnm-pon-node/src/store/authenticated_migration.rs','trillionnium/crates/trnm-pon-node/src/store/authenticated_migration/growth_rehearsal.rs','trillionnium/crates/trnm-pon-node/src/store/growth/observer.rs') or name.startswith(('trillionnium/crates/trnm-pon-node/src/ingress/native/','hia/platform/authenticated_','hia/qualification/node-owner-spawn-fence-wave11-dot/'))
    if role=='da':
        return name.startswith(('trillionnium/crates/trnm-data-availability/','trillionnium/crates/trnm-pq-public-verify-bridge/','hia/platform/fixed_hash32_text_caller_v1/','hia/platform/pq_public_verify_caller_v1/','hia/platform/pq_spki_id_caller_v1/','hia/platform/pq_combined_caller_v7/','hia/qualification/fixed-hash32-text-','hia/qualification/pq-public-')) or name in ('trillionnium/crates/trnm-crypto-primitives/Cargo.toml','trillionnium/crates/trnm-crypto-primitives/src/lib.rs','trillionnium/crates/trnm-crypto-primitives/src/pq_public_verify_observation.rs','trillionnium/crates/trnm-crypto-primitives/tests/pq_public_verify_static.rs','hia/tests/rust_pq_public_spki_id_reference.rs','hia/tests/test_pq_public_signature_leaf_differential.py','hia/tests/test_pq_public_spki_id_differential.py','trillionnium/Cargo.toml','config/portability-inventory-v1.json')
    if role=='m00':
        return name.startswith(('trillionnium/crates/trnm-types/','hia/platform/market_reputation_selected_v1/','hia/qualification/market-reputation-'))
    if role=='m05':
        return name.startswith(('trillionnium/crates/trnm-mempool/','hia/platform/mempool_qos_consumer_v1/','hia/qualification/mempool-qos-'))
    if role=='coordination':
        return name in ('hia/tests/test_migration_inventory.py','hia/tools/check_migration.py','docs/architecture/CURRENT_IMPLEMENTATION.md',PQ,REGISTRY,PLAN,'hia/components.json','hia/tools/qualify.py','PROJECT_BOUNDARY.json','PROJECT_ID','trillionnium/Cargo.toml') or name.startswith((PREFIX,'hia/tests/test_node_initialization_successor_v7','scripts/ci/','.github/workflows/','hia/qualification/'))
    return False

def scope_paths(scope):
    a.require(type(scope) is dict and set(scope)=={'schema','parent','tree','paths','packages','build_scripts','registry_transition','pq_required_additions','added_executable_paths',
        'worker','worker_cli','transport','schedule','persistent','auth','da','package_artifacts','dynamic_inputs','evidence'} and scope['schema']==SCOPE_SCHEMA
        and scope['parent']==b.PARENT and scope['tree']==b.TREE,'V7 scope predecessor/shape differs')
    a.require(set(scope['paths'])==set(ROLES),'exact role roster differs')
    merged={k:set() for k in ('modified','added','admitted')}
    for role,groups in scope['paths'].items():
        a.require(set(groups)==set(merged),'scope role categories')
        for mode,names in groups.items():
            a.require(type(names) is list and names==sorted(set(names)),'noncanonical exact path list')
            for n in names:
                a.safe_path(n);a.require(n not in a.GENERATED and not n.startswith(OLD_QUOTES+('hia/platform/node_initialization_successor_v5/','hia/platform/node_initialization_successor_v6/','hia/qualification/node-init-successor-rebind-v5-','hia/qualification/node-init-successor-rebind-v6-')) and not n.startswith(a.FROZEN),'historical/generated path admission')
                a.require(not any(n in x for x in merged.values()),'duplicate role path')
                if mode!='admitted':
                    a.require(role_path(role,n),'unknown role/source path: '+n)
                merged[mode].add(n)
    a.require(SCOPE in merged['added'] and {PQ,REGISTRY,PLAN}<=merged['modified'],'exact central source transition absent')
    executables=scope['added_executable_paths'];a.require(type(executables) is list and executables==sorted(set(executables)) and set(executables)<=merged['added'], 'exact added executable-mode roster differs')
    a.require(all(n.endswith(('.sh','.py','.elf')) for n in executables),'unknown executable source role')
    a.require(scope['packages']==sorted(set(scope['packages'])) and set(scope['build_scripts'])<=census.BUILD_ENTRIES,'package/build graph shape or unknown entry')
    for pin in scope['build_scripts'].values():a.pin(pin)
    q=scope['pq_required_additions'];a.require(type(q) is list and q==sorted(set(q)) and LIFETIME_ADDITIONS is not None and set(LIFETIME_ADDITIONS)<=set(q)
       and set(q)<=merged['added'],'explicit new PQ required names absent or unreviewed')
    reg=scope['registry_transition'];a.require(set(reg)=={'append_existing_ids','new_foundation_ids','caller_extension_ids'} and REGISTRY_APPEND_IDS is not None and REGISTRY_NEW_IDS is not None and REGISTRY_NEW_SOURCES is not None and REGISTRY_CALLER_EXTENSION_IDS is not None and tuple(reg['caller_extension_ids'])==REGISTRY_CALLER_EXTENSION_IDS
       and reg['append_existing_ids']==sorted(set(reg['append_existing_ids'])) and type(reg['new_foundation_ids']) is list
       and len(set(reg['new_foundation_ids']))==len(reg['new_foundation_ids'])
       and tuple(reg['append_existing_ids'])==REGISTRY_APPEND_IDS and tuple(reg['new_foundation_ids'])==REGISTRY_NEW_IDS,'explicit registry row transition differs')
    a.require(set(scope['worker'])==set(w.WORKER_ARCHIVES),'exact current Worker archive roles differ')
    a.require(set(scope['transport'])==set(m.M04_PROFILES),'exact current transport artifact roles differ')
    a.require(set(scope['schedule'])=={'precheck','composed'},'both independently emitted current schedule roles required')
    a.require(set(scope['da'])=={'manifest','spki','bridge','report'} and set(scope['package_artifacts'])=={'m00','m05'},'exact current selected DA/bridge and M00/M05 roles required')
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

def validate_registry(root,old_raw,new_raw,expected_names,reg):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k not in ('native_foundations','caller_extensions')),'registry unrelated authority changed')
    before_extensions=old['caller_extensions'];after_extensions=new['caller_extensions']
    reviewed=reg['caller_extension_ids']
    a.require(type(before_extensions) is dict and type(after_extensions) is dict
              and set(before_extensions)<=set(after_extensions)
              and {n for n in after_extensions if n not in before_extensions or after_extensions[n]!=before_extensions[n]}==set(reviewed),
              'exact caller-extension role transition differs')
    for n in reviewed:
        prior=before_extensions.get(n,[]);current=after_extensions[n]
        a.require(type(current) is list and current[:len(prior)]==prior and len(current)>len(prior)
                  and len(set(current))==len(current),'caller extension must be exact append-only')
        for path in current[len(prior):]:
            a.require(path.startswith('hia/') and path in expected_names,'new caller witness outside reviewed exact HIA source union');a.read_regular(root,path)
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
        a.require((y['scope']==x['scope'] if x['id'] in REGISTRY_WITNESS_ONLY_IDS else y['scope'].startswith(x['scope']) and len(y['scope'])>len(x['scope']))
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
    a.require(len(before)==3784 and len(old['required_paths'])==3688 and not set(before)&newpaths
       and set(after)==set(before)|newpaths and new['required_paths']==old['required_paths']+additions
       and newpaths<=set(review['added']),'exact current PQ old roster and explicit added required paths differ')
    changed={n for n in before if before[n]!=after[n]};a.require(changed==set(before)&set(review['modified']) and changed,'exact existing changed PQ pin map differs')
    rec=new[TRANSITION];a.require(rec['schema']=='trnm-pq-reviewed-current-source-transition-v1' and rec['previous_source_commit']==b.PARENT
       and rec['previous_corpus']==a.full_identity(old_raw) and rec['unchanged_pinned_blob_count']==len(before)-len(changed)
       and rec['previous_required_path_count']==3688 and rec['required_path_count']==len(new['required_paths'])
       and rec['required_path_additions']==additions and set(rec['current_pinned_blob_changes'])==changed
       and set(rec['added_pinned_blobs'])==newpaths and all(rec[k] is False for k in ('prior_source_records_are_current_acceptance','cryptographic_acceptance','production_activation','whole_chain_native_qualification')),
       'exact V7 PQ transition record differs')
    for n in changed:
        row=rec['current_pinned_blob_changes'][n];a.require(row['previous']=={**review['modified'][n]['before'],'git_blob':before[n]}
           and row['current']==a.full_identity(capture[n][0]) and row['current']['git_blob']==after[n],'exact old/current PQ pin differs')
    for n in newpaths:
        raw=capture[n][0];a.require(review['added'][n]==a.identity(raw) and rec['added_pinned_blobs'][n]==a.full_identity(raw)
           and after[n]==a.git_blob(raw),'exact new PQ source pin differs')
    return len(changed),len(newpaths)

def verify_machine_sources(root,scope,prior_scope,old_map,expected_map,review,dynamic,old_outputs):
    a.require(set(dynamic)=={'worker','transport','transport_parallel','persistent-reserve','da','package','schedule','worker_static'},'exact current external machine-role locator roster differs')
    names=w.verify_worker(root,scope['worker'],expected_map,prior_scope['worker'])
    names.update(w.verify_cli(root,scope['worker_cli'],b.PARENT,expected_map,review))
    names.update(w.verify_static_result(root,scope['worker'],old_map,expected_map,dynamic['worker_static'],b.PARENT,b.TREE,scope['worker_cli']['report']))
    names.update(m.verify_transport(root,scope['transport'],prior_scope['transport'],expected_map))
    names.update(tm.verify_m04_current_report(root,scope,prior_scope,expected_map,old_map,dynamic['transport'],b.PARENT,b.TREE,dynamic['transport_parallel']))
    names.update(sm.verify_schedule(root,scope['schedule']['precheck'],expected_map,b.PARENT))
    names.update(sm.verify_composed_schedule(root,scope['schedule']['composed'],expected_map,b.PARENT))
    names.update(sm.verify_auth_ready(root,scope['auth'],expected_map,b.PARENT))
    names.update(sm.verify_actual_raw(root,scope['schedule']['precheck']['report'],dynamic['schedule']))
    names.update(pm.verify_persistent(root,scope['persistent'],expected_map,old_map,prior_scope['persistent'],dynamic['persistent-reserve'],old_outputs,b.PARENT,b.TREE))
    names.update(cm.verify_current_report(root,scope['da'],expected_map,dynamic['da'],b.PARENT,b.TREE))
    package_report=next(x for x in scope['evidence'] if x['path']==pk.CURRENT_REPORT)
    names.update(pk.verify_current_package_report(root,scope['package_artifacts'],expected_map,dynamic['package'],b.PARENT,b.TREE,package_report))
    names.update(verify_model_current(root,expected_map));names.update(m.verify_boolq_negative(root,expected_map))
    a.require(set(scope['dynamic_inputs'])==set(w.DYNAMIC_ROLES)|set(dynamic['transport']),'exact dynamic source role union differs')
    names.update(w.verify_dynamic_current(root,{n:scope['dynamic_inputs'][n] for n in w.DYNAMIC_ROLES},dynamic['worker'],expected_map,scope['worker_cli']['report']))
    evidence=scope['evidence'];a.require(len({x['path'] for x in evidence})==len(evidence),'duplicate independent evidence path')
    for row in evidence:
        raw=a.read_regular(root,row['path'])[0];j=a.json_exact(raw)
        a.require(a.identity(raw)==row['identity'] and all(k in j and j[k]==value for k,value in row['fields'].items()),'current exact independent observation differs '+row['path'])
        names.add(row['path'])
    a.require(names<=set(expected_map),'current independent actual source union differs')
    return names
