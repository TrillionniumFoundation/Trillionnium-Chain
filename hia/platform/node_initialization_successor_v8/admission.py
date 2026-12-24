"""V8 exact current feature-only source admission with one immutable workflow relocation."""
from pathlib import Path
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v6 import machine_admission as m
from hia.platform.node_initialization_successor_v7 import admission as v7, baseline as b7, transport_admission as tm, schedule_admission as sm, crypto_admission as cm, package_admission as pk
from . import baseline as b,worker_admission as w,m00_admission as m00
PREFIX='hia/platform/node_initialization_successor_v8/'
SCOPE=PREFIX+'scope.json'
SCOPE_SCHEMA='trnm.node-initialization.machine-consumer-scope.v8'
REVIEW_SCHEMA='trnm.node-initialization.successor-review.v8'
PQ='config/pon/pq-cross-branch-corpus-v1.json'
REGISTRY='config/hia-migration-additions-v2.json'
PLAN='docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'
TRANSITION='current_source_transition_20261224_v8'
OLD='.github/workflows/hia-current-cargo-graph-v49.yml'
ARCHIVE='hia/qualification/current-cargo-graph-v49/historical-workflow.yml'
V8_NEW_WORKFLOW='.github/workflows/hia-current-cargo-graph-v50.yml'
REGISTRY_APPEND_IDS=('platform/worker-journal-record-capacity-v1','platform/worker-journal-byte-extent-v1','platform/worker-journal-append-line-break-v1','platform/worker-journal-blank-record-v1')
REGISTRY_WITNESS_ONLY_IDS=REGISTRY_APPEND_IDS
REGISTRY_NEW_IDS=('platform/worker-journal-read-framing-v1',)
REGISTRY_NEW_SOURCES={'platform/worker-journal-read-framing-v1':('hia/src/worker_agent/journal_read_framing.hepta',)}
REGISTRY_CALLER_EXTENSION_IDS=('types/request-status',)
ALLOWED_MODIFIED=frozenset(('.github/workflows/pon-baseline-diagnostic-readback.yml', '.github/workflows/pon-branch-encoding-acceptance.yml', '.github/workflows/pon-legacy-reorg-cost-20261104.yml', '.github/workflows/pon-original-workspace-large-state-cpu.yml', '.github/workflows/pon-recent-batch-acceptance.yml', '.github/workflows/pon-throughput-evidence.yml', '.github/workflows/pon-w1-qrom-closure.yml', '.github/workflows/pon-w1-work-security.yml', 'config/hia-migration-additions-v2.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/platform/node_authenticated_ingress/ready_ci.py', 'hia/tests/worker_audit_shell_projection.py', 'scripts/ci/check_ci_contract.py', 'scripts/ci/check_pq_research_integration.py', 'scripts/ci/ci_job.sh', 'scripts/ci/native_all_features_profiles.sh', 'scripts/ci/pq_chain_claim_guard.py', 'scripts/ci/pq_lifetime_composition.py', 'scripts/ci/test_ci_contract.py', 'scripts/ci/test_native_all_features_profiles.py', 'scripts/ci/test_node_authenticated_ingress_ready_ci.py', 'scripts/ci/test_pq_chain_claim_guard.py', 'scripts/ci/test_pq_lifetime_budget.py', 'scripts/ci/test_pq_lifetime_composition.py', 'scripts/ci/test_pq_lifetime_current_v4.py', 'scripts/ci/test_pq_lifetime_current_v5.py', 'scripts/ci/test_w1_lifetime_current_observation.py', 'scripts/ci/test_w1_lifetime_current_observation_v3.py', 'scripts/ci/test_w1_lifetime_current_observation_v4.py', 'scripts/ci/test_w1_qrom_closure_current_controls.py', 'trillionnium/crates/trnm-pon-node/src/store.rs', 'trillionnium/crates/trnm-pon-node/src/store/detached_admission/tests.rs', 'trillionnium/crates/trnm-types/Cargo.toml', 'trillionnium/crates/trnm-types/build.rs', 'trillionnium/crates/trnm-types/native/market_reputation_selfhost.manifest', 'trillionnium/crates/trnm-types/src/request_status/mod.rs', 'trillionnium/crates/trnm-types/src/request_status/parsing.rs', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml', 'trillionnium/crates/trnm-worker-task-state-boundary/ack_append_current_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/clock_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/decisions_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/ingress_flush_update_current_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/journal_append_line_break_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/journal_blank_record_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/journal_byte_extent_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/journal_record_capacity_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/log_append_current_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/shell_program_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/task_lock_current_build.rs'))
ALLOWED_ADDED=frozenset(('.github/workflows/hia-current-cargo-graph-v50.yml', 'config/pon/hia-current-cargo-graph-v50.json', 'config/pon/pq128-lifetime-composition-current-v7.json', 'config/pon/pq128-source-correspondence-current-v6.json', 'config/pon/pq128-v5-historical-event-source-fixture/manifest.json', 'config/pon/pq128-v5-historical-event-source-fixture/store.rs.gz', 'config/pon/w1-lifetime-current-lock-transition-v5.json', 'hia/platform/node_initialization_successor_v8/README.md', 'hia/platform/node_initialization_successor_v8/admission.py', 'hia/platform/node_initialization_successor_v8/baseline.py', 'hia/platform/node_initialization_successor_v8/m00_admission.py', 'hia/platform/node_initialization_successor_v8/rebind.py', 'hia/platform/node_initialization_successor_v8/scope.json', 'hia/platform/node_initialization_successor_v8/worker_admission.py', 'hia/platform/request_status_selected_v1/CONTRACT.md', 'hia/platform/request_status_selected_v1/build_static.py', 'hia/platform/request_status_selected_v1/qualification-ordinary-x64.json', 'hia/platform/worker_decisions/audit_journal_framing_current_v5.py', 'hia/platform/worker_decisions/audit_journal_framing_current_v5_binding.json', 'hia/platform/worker_decisions/audit_journal_framing_current_v5_build.py', 'hia/platform/worker_decisions/audit_journal_framing_current_v5_readback.py', 'hia/platform/worker_decisions/audit_journal_framing_current_v5_rebind.py', 'hia/platform/worker_decisions/audit_journal_framing_current_v5_sources.json', 'hia/platform/worker_journal_read_framing/static_build.py', 'hia/platform/worker_profiles_successor_v6/README.md', 'hia/platform/worker_profiles_successor_v6/ack_append.py', 'hia/platform/worker_profiles_successor_v6/blank_record_producer.py', 'hia/platform/worker_profiles_successor_v6/build.py', 'hia/platform/worker_profiles_successor_v6/byte_extent_producer.py', 'hia/platform/worker_profiles_successor_v6/clock_producer.py', 'hia/platform/worker_profiles_successor_v6/closure.py', 'hia/platform/worker_profiles_successor_v6/common.py', 'hia/platform/worker_profiles_successor_v6/decisions_producer.py', 'hia/platform/worker_profiles_successor_v6/derive.py', 'hia/platform/worker_profiles_successor_v6/ingress_flush_update.py', 'hia/platform/worker_profiles_successor_v6/line_break_producer.py', 'hia/platform/worker_profiles_successor_v6/log_append.py', 'hia/platform/worker_profiles_successor_v6/rebind.py', 'hia/platform/worker_profiles_successor_v6/record_capacity_producer.py', 'hia/platform/worker_profiles_successor_v6/shell_producer.py', 'hia/platform/worker_profiles_successor_v6/source_inputs.json', 'hia/platform/worker_profiles_successor_v6/task_lock.py', 'hia/qualification/chain-m00-request-status-selected-20261224/README.md', 'hia/qualification/chain-m00-request-status-selected-20261224/artifacts.tar.xz', 'hia/qualification/chain-m00-request-status-selected-20261224/current-paired-observation.json', 'hia/qualification/current-cargo-graph-v49/historical-workflow.yml', 'hia/qualification/current-cargo-graph-v50/normalized-graphs.json.gz', 'hia/qualification/current-cargo-graph-v50/observation.json', 'hia/qualification/worker-journal-read-framing-20261224-dot/observation.json', 'hia/qualification/worker-journal-wave14-combined-b4d12-dot/report.json', 'hia/src/worker_agent/journal_read_framing.hepta', 'hia/src/worker_agent/journal_read_framing.md', 'hia/tests/test_node_initialization_successor_v8.py', 'hia/tests/test_worker_audit_journal_framing_current_v5.py', 'hia/tests/test_worker_journal_original_v7.py', 'hia/tests/test_worker_journal_read_framing.py', 'hia/tests/worker_audit_shell_projection_before_read_framing.py', 'hia/tests/worker_journal_original_v7.py', 'scripts/ci/hia_exact_ci_graph_v50.py', 'scripts/ci/pq_lifetime_current_v6.py', 'scripts/ci/pq_lifetime_v5_historical_fixture.py', 'scripts/ci/test_hia_exact_ci_graph_v50.py', 'scripts/ci/test_pq_lifetime_current_v6.py', 'scripts/ci/test_w1_lifetime_current_observation_v5.py', 'scripts/w1_lifetime_current_observation_v5.py', 'tests/fixtures/w1-lifetime-current-v4-lock-d0d9/Cargo.lock', 'trillionnium/crates/trnm-types/build_request_status.rs', 'trillionnium/crates/trnm-types/native/request_status_selfhost.hex', 'trillionnium/crates/trnm-types/native/request_status_selfhost.manifest', 'trillionnium/crates/trnm-types/src/request_status/selected.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/journal_read_framing_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ack_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/ingress_flush_update_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_append_line_break_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_blank_record_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_byte_extent_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/journal_record_capacity_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/log_append_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/shell_program_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_sections.ld', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/task_lock_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_clock_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_selfhost.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/current_profiles_v6/worker_decisions_source.json', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_archive.hex', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_binding.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/native/journal_read_framing_manifest.json', 'trillionnium/crates/trnm-worker-task-state-boundary/src/journal_read_framing.rs'))
RETAINED_ROLES=('m04','m05','da-manifest','da-spki','da-public-verify-bridge','schedule-precheck','schedule-composed','auth-entry-ready','model')
def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)['sha256']==scope_sha and a.identity(review_raw)['sha256']==review_sha,'V8 exact review or scope identity differs')
    scope=a.json_exact(scope_raw);review=a.json_exact(review_raw)
    a.require(scope['schema']==SCOPE_SCHEMA and scope['parent']==b.PARENT and scope['tree']==b.TREE and review['schema']==REVIEW_SCHEMA and review['base_commit']==b.PARENT and review['scope_sha256']==scope_sha,'V8 current scope/parent differs')
    a.require(set(review)=={'schema','base_commit','scope_sha256','modified','added','admitted','relocated'},'unknown V8 review field')
    for mode in ('modified','added','admitted'):
        a.require(type(review[mode]) is dict and list(review[mode])==scope['paths'][mode],'exact V8 scope source roster differs')
        for n,row in review[mode].items():
            a.safe_path(n);a.require(n not in a.GENERATED and n!=OLD and not n.startswith(('hia/platform/node_initialization_successor_v1/','hia/platform/node_initialization_successor_v2/','hia/platform/node_initialization_successor_v3/','hia/platform/node_initialization_successor_v4/','hia/platform/node_initialization_successor_v5/','hia/platform/node_initialization_successor_v6/','hia/platform/node_initialization_successor_v7/','hia/qualification/node-init-successor-rebind-')),'historical/generated Node source path not reviewable')
            if mode=='modified':
                a.require(set(row)=={'before','after'} and row['before']!=row['after'],'V8 exact prior/current source identity required');a.pin(row['before']);a.pin(row['after'])
            else:a.pin(row)
    a.require(set(review['modified'])==ALLOWED_MODIFIED and set(review['added'])==ALLOWED_ADDED,'V8 exact reviewed source ownership differs')
    a.require(not (set(review['modified'])&set(review['added']) or set(review['admitted'])&(set(review['modified'])|set(review['added']))),'V8 reviewed role overlap')
    a.require(set(review['relocated'])=={OLD} and review['relocated'][OLD]['destination']==ARCHIVE and set(review['relocated'][OLD])=={'destination','identity','git_mode','git_blob'} and review['relocated'][OLD]['git_mode']=='100644' and review['relocated'][OLD]['identity']==review['added'][ARCHIVE],'V8 exact single V49 workflow relocation differs')
    a.require(scope['relocation']==review['relocated'] and scope['retained_prior_roles']==list(RETAINED_ROLES),'V8 exact retained role/relocation differs')
    a.require(scope['registry_transition']=={'append_existing_ids':list(REGISTRY_APPEND_IDS),'new_foundation_ids':list(REGISTRY_NEW_IDS),'caller_extension_ids':list(REGISTRY_CALLER_EXTENSION_IDS)},'V8 registry reviewed role differs')
    return scope,review

def expected_map(old,review):
    a.require(OLD in old and old[OLD]==review['relocated'][OLD]['identity'],'V8 exact prior workflow source identity differs')
    result=dict(old);del result[OLD]
    for n,row in review['modified'].items():
        if n in result:a.require(result[n]==row['before'],'V8 reviewed previous source identity differs '+n)
        result[n]=row['after']
    for mode in ('added','admitted'):
        for n,row in review[mode].items():
            a.require(n not in result,'V8 new/unchanged source already bound '+n);result[n]=row
    a.require(not set(result)&a.GENERATED,'V8 Node output cycle')
    return result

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
    old=a.json_exact(old_raw);new=a.json_exact(new_raw);before=old['pinned_blobs'];after=new['pinned_blobs'];newpaths=set(additions)
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION} and all(old[k]==new[k] for k in old if k not in ('pinned_blobs','required_paths')),'earlier PQ historical authority changed')
    a.require(len(before)==3819 and len(old['required_paths'])==3723 and not set(before)&newpaths and OLD in before and ARCHIVE not in before and set(after)==(set(before)-{OLD})|{ARCHIVE}|newpaths and new['required_paths']==[ARCHIVE if n==OLD else n for n in old['required_paths']]+additions and newpaths<=set(review['added']),'V8 exact old/current PQ path relocation and additions differ')
    changed={n for n in before if n!=OLD and before[n]!=after[n]};a.require(changed==(set(before)&set(review['modified'])) and changed,'V8 exact changed PQ source pins differ')
    rec=new[TRANSITION];rel=rec['exact_required_path_relocation'];row=review['relocated'][OLD]
    a.require(rel=={'source':OLD,'destination':ARCHIVE,'previous':{**row['identity'],'git_blob':before[OLD]},'current':a.full_identity(capture[ARCHIVE][0]),'old_active_route_removed':True,'new_active_route':V8_NEW_WORKFLOW,'previous_required_position':old['required_paths'].index(OLD)} and after[ARCHIVE]==before[OLD] and rel['current']==rel['previous'],'V8 exact historical workflow relocation differs')
    a.require(rec['schema']=='trnm-pq-reviewed-current-source-transition-v2' and rec['previous_source_commit']==b.PARENT and rec['previous_corpus']==a.full_identity(old_raw) and rec['unchanged_pinned_blob_count']==len(before)-len(changed)-1 and rec['previous_required_path_count']==3723 and rec['required_path_count']==len(new['required_paths']) and rec['required_path_additions']==additions and set(rec['current_pinned_blob_changes'])==changed and set(rec['added_pinned_blobs'])==newpaths and all(rec[k] is False for k in ('prior_source_records_are_current_acceptance','cryptographic_acceptance','production_activation','whole_chain_native_qualification')),'V8 exact PQ transition record differs')
    for n in changed:
        row=rec['current_pinned_blob_changes'][n];a.require(row['previous']=={**review['modified'][n]['before'],'git_blob':before[n]} and row['current']==a.full_identity(capture[n][0]) and row['current']['git_blob']==after[n],'V8 exact existing PQ source transition differs')
    for n in newpaths:
        raw=capture[n][0];a.require(review['added'][n]==a.identity(raw) and rec['added_pinned_blobs'][n]==a.full_identity(raw) and after[n]==a.git_blob(raw),'V8 exact new PQ source pin differs')
    return len(changed),len(newpaths)

def verify_retained_schedule_observation(root,report_record,locators):
    """Historical V7 raw receipts + current exact image bytes only.
    The original V7 binary replay validator remains unchanged. Its old test
    executables are no longer retained; no physical executable is inferred.
    """
    a.require(set(locators)=={'direct','runtime','binary_readback','ingress','ingress_binary_readback'},'exact historical schedule raw locator role roster differs')
    report=a.json_exact(a.read_regular(root,report_record['path'])[0])
    a.require(a.identity(a.read_regular(root,report_record['path'])[0])==report_record['identity'],'historical V7 exact schedule report differs')
    def external(label):
        p=Path(locators[label]);a.require(p.is_absolute() and p.resolve()==p,'historical raw locator not canonical')
        return p,a.read_regular(p.parent,p.name)[0]
    p,data=external('direct');q=report['current_direct_producer_reemit']
    rows=a.json_exact(data);a.require(a.identity(data)==q['receipt'] and len(rows)==14 and all(x['returncode']==0 for x in rows) and [x for x in rows if x['name'] in ('precheck','composed','ready-auth')]==q['rows'],'historical actual direct producer terminal receipt differs')
    a.require({x['name'] for x in rows}=={'tcp_frame','socket_nonblocking','socket_nodelay','socket_peer_addr','socket_timeout','m05','m00','reserve','precheck','composed','ready-auth','da-manifest','da-spki','pq-public-verify'},'historical direct exact role roster differs')
    for row in rows:a.require(a.identity(a.read_regular(p.parent,row['name']+'.log')[0])['sha256']==row['log_sha256'],'historical direct native producer log differs')
    p,data=external('runtime');runtime=report['current_schedule_runtime']
    a.require(a.identity(data)==runtime['receipt'] and a.json_exact(data)==runtime['rows'],'historical actual current schedule runtime receipt differs')
    for row in runtime['rows']:
        n=row['name'];stdout=a.read_regular(p.parent,n+'.stdout')[0];stderr=a.read_regular(p.parent,n+'.stderr')[0]
        a.require(a.identity(stdout)==row['stdout'] and a.identity(stderr)==row['stderr'] and row['test_terminals']==[x[len('test result: '):] for x in stdout.decode().splitlines() if x.startswith('test result: ')],'historical actual schedule stdout/stderr differs')
    p,data=external('binary_readback');readback=runtime['exact_test_binary_image_readback']
    a.require(a.identity(data)==readback['receipt'] and a.json_exact(data)==readback['profiles'] and set(readback['profiles'])=={'default','selected'},'historical exact linked image receipt differs')
    image_names={sm.SCHEDULE_PATHS['image'],sm.COMPOSED_PATHS['route'],sm.COMPOSED_PATHS['window'],sm.COMPOSED_PATHS['anchor']}
    for mode,row in readback['profiles'].items():
        a.pin(row['binary']);a.require({x['path'] for x in row['images']}==image_names and len(row['images'])==4,'historical four exact image roles differ')
        for x in row['images']:a.require(a.identity(a.read_regular(root,x['path'])[0])==x['identity'] and x['complete_image_occurrences']==(0 if mode=='default' else 1),'historical recorded schedule image identity/current source differs')
    p,data=external('ingress');ingress=report['current_selected_ingress_exact_unit']
    a.require(report['current_ingress_exact_unit_pending'] is False and a.identity(data)==ingress['receipt'] and a.json_exact(data)==ingress['row'],'historical actual ingress exact receipt differs')
    row=ingress['row'];a.require(row['returncode']==0 and row['name']=='selected-ingress-socket-exact' and 'ingress::tests::ordinary_reconnect_peer_adapter_retains_borrow_deadline_and_nodelay_order' in row['command'] and row['command'][-2:]==['--','--exact'] and len(row['test_terminals'])==1 and row['test_terminals'][0].startswith('ok. 1 passed; 0 failed;'),'historical exact original selected ingress scope differs')
    stdout=a.read_regular(p.parent,'selected-ingress.stdout')[0];stderr=a.read_regular(p.parent,'selected-ingress.stderr')[0]
    a.require(a.identity(stdout)==row['stdout'] and a.identity(stderr)==row['stderr'] and row['test_terminals']==[x[len('test result: '):] for x in stdout.decode().splitlines() if x.startswith('test result: ')],'historical ingress exact raw test output differs')
    p,data=external('ingress_binary_readback');readback=ingress['actual_ready_binary_readback'];a.require(a.identity(data)==readback['receipt'] and a.json_exact(data)==readback['data'],'historical selected ingress recorded binary image receipt differs')
    row=readback['data'];a.pin(row['binary']);ready={sm.AUTH_PREFIX+n+'_ready_v1.elf' for n in sm.AUTH_READY_SPEC['images']}
    a.require({x['path'] for x in row['ready_images']}==ready and len(row['ready_images'])==3,'historical three ready images differ')
    for x in row['ready_images']:a.require(a.identity(a.read_regular(root,x['path'])[0])==x['identity'] and x['complete_image_occurrences']==1,'historical ready image identity/current source differs')
    return image_names|ready

def verify_retained_sources(root,proof,expected,retained):
    old_scope=proof['scope'];older_scope=a.json_exact(proof['records']['v6'][b7.SCOPE][0]);old_map=proof['sources']
    preserved=set()
    # Replay actual prior dynamic conditions against current exact source bytes,
    # not a claim that prior ordinary executions were rerun on V8.
    preserved.update(m.verify_transport(root,old_scope['transport'],older_scope['transport'],expected))
    preserved.update(tm.verify_m04_current_report(root,old_scope,older_scope,expected,old_map,retained['transport'],b7.PARENT,b7.TREE,retained['transport_parallel']))
    preserved.update(sm.verify_schedule(root,old_scope['schedule']['precheck'],expected,b7.PARENT))
    preserved.update(sm.verify_composed_schedule(root,old_scope['schedule']['composed'],expected,b7.PARENT))
    preserved.update(sm.verify_auth_ready(root,old_scope['auth'],expected,b7.PARENT))
    preserved.update(verify_retained_schedule_observation(root,old_scope['schedule']['precheck']['report'],retained['schedule']))
    preserved.update(cm.verify_current_report(root,old_scope['da'],expected,retained['da'],b7.PARENT,b7.TREE))
    # Exact M05 has an isolated raw build role in the prior combined package
    # stream; M00 source changes are separately and freshly evaluated.
    rec=old_scope['package_artifacts']['m05'];report=a.json_exact(a.read_regular(root,pk.CURRENT_REPORT)[0]);row=report['native_current']['trnm-mempool']
    preserved.update(pk.verify_package_artifact(root,'m05',rec,expected))
    preserved.update(m.verify_current_sources(root,row['source_pins'],expected))
    current={'cargo_raw':report['raw_build']['raw'],'cargo_record_count':report['raw_build']['records'],'cargo_record_types':report['raw_build']['record_types'],**{k:row[k] for k in ('cfgs','linked_libs','build_output','rerun_rows')}}
    preserved.update(pk.verify_current_package_dynamic(root,'m05',rec,expected,retained['package']['m05'],current));preserved.add(pk.CURRENT_REPORT)
    preserved.update(v7.verify_model_current(root,expected));preserved.update(m.verify_boolq_negative(root,expected))
    a.require(all(n in old_map and expected[n]==old_map[n] and a.identity(a.read_regular(root,n)[0])==old_map[n] for n in preserved),'retained V7 independent actual role source drift')
    return preserved

def verify_machine_sources(root,scope,proof,expected,review,dynamic):
    old_scope=proof['scope'];older_scope=a.json_exact(proof['records']['v6'][b7.SCOPE][0]);old_map=proof['sources']
    a.require(set(dynamic)=={'worker','worker_static','m00','persistent-reserve','retained_v7'},'V8 exact external role locator roster differs')
    retained=dynamic['retained_v7']
    a.require(set(retained)=={'transport','transport_parallel','da','package','schedule'},'exact retained V7 independent role locators differ')
    names=w.verify_worker(root,scope['worker'],expected,old_scope['worker'])
    names.update(w.verify_cli(root,scope['worker_cli'],b.PARENT,expected,review))
    names.update(w.verify_static_result(root,scope['worker'],old_map,expected,dynamic['worker_static'],b.PARENT,b.TREE,scope['worker_cli']['report']))
    names.update(w.verify_dynamic_current(root,scope['worker_dynamic'],dynamic['worker'],expected,scope['worker_cli']['report']))
    preserved=verify_retained_sources(root,proof,expected,retained)
    a.require(scope['retained_source_names']==sorted(preserved),'retained V7 actual source closure differs')
    names.update(preserved)
    names.update(m00.verify(root,scope['m00'],expected,dynamic['m00'],b.PARENT,scope['m00_report']))
    art=old_scope['persistent']['artifact'];names.update(m.static_manifest(root,art,m.M15_SPEC,expected))
    a.require(all(expected[n]==old_map[n] for n in m.M15_SPEC['sources']),'persistent exact selected source drift')
    locator=dynamic['persistent-reserve'];p=Path(locator['output']);raw=a.read_regular(p.parent,p.name)[0]
    actual=m.resolve_m15_actual_dynamic(root,raw,locator,proof['outputs'])
    a.require(scope['persistent_dynamic']==actual,'V8 fresh reserve-only raw source receipt differs')
    cp=Path(locator['cargo_output']);cargo=a.read_regular(cp.parent,cp.name)[0]
    rows=[a.json_exact(l.encode()) for l in cargo.decode().splitlines()];entry=[x for x in rows if x['reason']=='build-script-executed' and 'trnm-sqlite-io-boundary' in x['package_id']]
    a.require(len(entry)==1 and Path(entry[0]['out_dir']).parent/'output'==p and sum(x['reason']=='build-finished' and x['success'] is True for x in rows)==1 and scope['persistent_cargo_raw']==a.identity(cargo),'V8 fresh reserve-only actual Cargo result differs')
    out_dir=Path(entry[0]['out_dir']);archive=a.read_regular(out_dir,'libtrnm_sqlite_reserve_growth_selfhost.a')[0]
    a.require(a.identity(archive)==art['archive'],'V8 fresh reserve-only actual physical OUT_DIR archive differs')
    a.require(sorted(entry[0]['cfgs'])==actual['cfgs'] and sorted(entry[0]['linked_libs'])==actual['link_libs'],'V8 fresh reserve-only actual Cargo cfg/link role differs')
    files=scope['persistent_out_files'];a.require(set(files)=={'libtrnm_sqlite_layout_witness.a','libtrnm_sqlite_reserve_growth_selfhost.a','trnm-witness-symbols.stderr','db3b6bfb95261072-unix_layout_witness.o','trnm-witness-symbols.stdout'},'V8 exact reserve-only layout witness/native output file roster differs')
    for name,identity in files.items():a.require(a.identity(a.read_regular(out_dir,name)[0])==identity,'V8 actual reserve-only retained physical generated file differs '+name)
    a.require(files['libtrnm_sqlite_layout_witness.a']=={'bytes':151864,'sha256':'62589891440d40ac4c024bd0e99892e3917ad1c5e0fe2dbcc6a521b5a77b02fe'},'V8 exact actual layout witness archive differs')
    names.update(actual['paths'])
    for row in scope['evidence']:
        raw=a.read_regular(root,row['path'])[0];j=a.json_exact(raw);a.require(a.identity(raw)==row['identity'] and all(j.get(k)==v for k,v in row['fields'].items()),'V8 exact current independent report differs '+row['path']);names.add(row['path'])
    a.require(names<=set(expected),'V8 current independent native source union differs')
    return names
