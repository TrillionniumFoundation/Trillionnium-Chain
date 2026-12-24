"""Exact V4 incremental source and independent transport admission."""
from __future__ import annotations
from pathlib import Path
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b

PREFIX='hia/platform/node_initialization_successor_v4/'
SCOPE=PREFIX+'scope.json'
REVIEW_SCHEMA='trnm.node-initialization.successor-review.v4'
SCOPE_SCHEMA='trnm.node-initialization.machine-consumer-scope.v4'
PQ='config/pon/pq-cross-branch-corpus-v1.json'
REGISTRY='config/hia-migration-additions-v2.json'
PLAN='docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'
TRANSITION='current_source_transition_20261224_v4'
TCP='platform/tcp-frame-io-v1'
NONBLOCK='platform/socket-nonblocking-v1'
NONBLOCK_SOURCE='hia/platform/socket_nonblocking_v1/step.hepta'
M04='trillionnium/crates/trnm-transport/build.rs'
FRESH_M04_REPORT='hia/qualification/tcp-frame-public-write-combined-231b-20261224-dot/report.json'
TRANSPORT_PATHS={FRESH_M04_REPORT,
    *('hia/platform/tcp_frame_io_v1/'+n for n in ('PUBLIC_CLIENT_WRITE.md','consumer_publish.py','public-client-write-actual.rs','public_v2-client-write-original.rs','public_v3-client-write-original.rs','qualify_public_client_write.py')),
    *('trillionnium/crates/trnm-pon-node/src/'+n for n in ('ingress.rs','ingress/public_v2.rs','ingress/public_v3.rs')),
    *('trillionnium/crates/trnm-transport/'+n for n in ('build.rs','native/tcp_frame_selfhost.manifest','src/tcp_frame.rs')),
    *('hia/qualification/'+d+'/'+n for d in ('public-client-write-native-20261224-dot','public-client-write-node-route-20261224-dot') for n in ('README.md','report.json','observation.json')),
}
FRESH_NONBLOCK_REPORT='hia/qualification/socket-nonblocking-combined-231b-20261224-dot/report.json'
NONBLOCK_PATHS={FRESH_NONBLOCK_REPORT,
    *('hia/platform/socket_nonblocking_v1/'+n for n in ('CONTRACT.md','abi_check.c','ingress-callers-original.txt','linux_x64.S','qualify.py','rust-std-set-nonblocking-exact.rs','socket_nonblocking.rs','step.hepta')),
    *('hia/qualification/socket-nonblocking-native-20261224-dot/'+n for n in ('README.md','report.json','observation.json')),
}
MODEL_PATHS={
    'scripts/llm_python_runtime_contract.py','scripts/test_llm_python_runtime_virtual_namespace.py',
    *('evidence/model-loop-current-7854-20261224/'+n for n in ('B-frozen-public-task-roster.json','B-origin-repair-result.json.gz','B-origin-repair-source-before.json.gz','B-source-before.json.gz','C-native-cache-cold-result.json','README.md','observation.json','source-before.json.gz','training-A1.json','training-A2.json')),
}
SECURITY_PATHS={
    *('hia/qualification/model-runtime-security-525-cpu-x64-20261224/'+n for n in ('README.md','actual-experiment.json','osv-resolved-report.json','wheel-identities.json')),
    'scripts/ci/model-runtime-cpu-security-525-x64.lock.txt','scripts/llm_runtime_security_candidate_v1.py','scripts/llm_runtime_v5_contract_candidate.py',
    'scripts/test_llm_runtime_v5_architecture_readback.py','scripts/test_llm_base_source_closure.py',
}
COORDINATION={PQ,REGISTRY,PLAN,SCOPE,*[PREFIX+n for n in ('README.md','admission.py','baseline.py','rebind.py')],'hia/tests/test_node_initialization_successor_v4.py'}
ROLES={'transport':TRANSPORT_PATHS,'nonblocking':NONBLOCK_PATHS,'model':MODEL_PATHS,'security':SECURITY_PATHS,'coordination':COORDINATION}
FALSE_NATIVE={'production_activation':False,'retirement_accepted':False,'whole_chain_native':False,'whole_node_qualified':False}
REQUIRED_EVIDENCE={
 'transport':{
  'hia/qualification/public-client-write-native-20261224-dot/observation.json':{'status':'PASS_ACTUAL_SELECTED_M04_PUBLIC_WRITE','ordinary_node_runtime_claimed':False,**FALSE_NATIVE},
  'hia/qualification/public-client-write-node-route-20261224-dot/observation.json':{'schema':'trnm.public-client-write.actual-node-route-observation.v1','status':'PASS_ACTUAL_NODE_ROUTE_TESTS_TCP_PROFILE_ONLY','M15_native_profile_selected':False,**FALSE_NATIVE}},
 'nonblocking':{'hia/qualification/socket-nonblocking-native-20261224-dot/observation.json':{'status':'PASS_STANDALONE_SOCKET_NONBLOCKING','ordinary_consumer_activated':False,**FALSE_NATIVE}},
 'model':{'evidence/model-loop-current-7854-20261224/observation.json':{'schema':'trnm.current-model-loop-research-observation.v1','claims':{'actual_cpu_training_observed':True,'hepta_final_use':False,'independent_operators':False,'legal_owner_adopt':False,'legal_owner_no_update':False,'native_Cell_transfer_observed':True,'native_local_cache_cold_readback_observed':True,'ordinary_hepta_stage_owners':False,'product_artifact_installed':False,'production_activation':False,'same_operator_B_and_C_execution_observed':True,'whole_chain_model_loop_gate_closed':False}}},
 'security':{'hia/qualification/model-runtime-security-525-cpu-x64-20261224/actual-experiment.json':{'schema':'trnm-transformers-525-cpu-x64-security-research-evidence-v1','scope':'explicit non-authorizing research; old runtime remains unchanged'}}
}


def scope_paths(scope):
    a.require(type(scope) is dict and set(scope)=={'schema','parent','tree','paths','packages','build_scripts','prior_scope_sha256','transport','evidence'}
       and scope['schema']==SCOPE_SCHEMA and scope['parent']==b.PARENT and scope['tree']==b.TREE,'v4 scope predecessor or shape differs')
    a.require(scope['prior_scope_sha256']==b.V3_RECORDS[b.SCOPE][1],'prior scope hash differs')
    a.require(set(scope['paths'])==set(ROLES),'v4 exact role roster')
    merged={k:set() for k in ('modified','added','admitted')}
    for role,rows in scope['paths'].items():
        a.require(set(rows)==set(merged),'v4 role path categories')
        for mode,paths in rows.items():
            a.require(type(paths) is list and paths==sorted(set(paths)),'noncanonical exact path list')
            for n in paths:
                a.safe_path(n);a.require(n not in a.GENERATED and not n.startswith(a.FROZEN),'historical/generated Node path forbidden')
                a.require(not any(n in s for s in merged.values()),'duplicate reviewed path')
                if mode!='admitted':a.require(n in ROLES[role],'unknown exact v4 source path: '+n)
                merged[mode].add(n)
    a.require(SCOPE in merged['added'] and {PQ,REGISTRY,PLAN}<=merged['modified'],'v4 central source transition absent')
    a.require(scope['packages']==sorted(set(scope['packages'])) and set(scope['build_scripts'])<=a.BUILD_ENTRIES,'unknown package or build entry')
    for pin in scope['build_scripts'].values():a.pin(pin)
    t=scope['transport'];a.require(set(t)=={'artifact','dynamic'},'transport exact scope')
    art=t['artifact'];a.require(set(art)=={'path','encoded','archive','members','receipt'} and art['path']==a.ARTIFACTS['transport:tcp']
       and art['receipt']['path']==a.RECEIPTS['transport:tcp'],'wrong M04 artifact')
    for z in (art['encoded'],art['archive'],art['receipt']['identity']):a.pin(z)
    a.require(type(art['members']) is dict and art['members'],'M04 member roster')
    for name,pin in art['members'].items():a.safe_path(name);a.pin(pin)
    dyn=t['dynamic'];a.require(set(dyn)=={'paths','env','raw','generated'} and not dyn['generated'] and dyn['paths']==sorted(set(dyn['paths']))
       and dyn['paths'] and dyn['env']==sorted(set(dyn['env'])),'M04 exact dynamic scope')
    a.pin(dyn['raw'])
    for p in dyn['paths']:a.safe_path(p)
    evidence=scope['evidence'];a.require(type(evidence) is dict and set(evidence)=={'transport','nonblocking','model','security'},'v4 independent evidence roles')
    for role,rows in evidence.items():
        a.require(type(rows) is list and rows and len({r['path'] for r in rows})==len(rows),'required independent evidence roster')
        for r in rows:
            a.require(set(r)=={'path','identity','fields'} and r['path'] in ROLES[role] and r['path'].endswith('.json')
                and type(r['fields']) is dict and ('schema' in r['fields'] or 'status' in r['fields']),'independent reviewed evidence source differs')
            a.pin(r['identity'])
    for role,markers in REQUIRED_EVIDENCE.items():
        actual={r['path']:r['fields'] for r in evidence[role]}
        a.require(all(n in actual and all(actual[n].get(k)==v for k,v in fields.items()) for n,fields in markers.items()),'required actual evidence status/false claims differ: '+role)
    actual_transport={r['path']:r['fields'] for r in evidence['transport']}
    a.require(FRESH_M04_REPORT in actual_transport and all(actual_transport[FRESH_M04_REPORT].get(k)==x for k,x in {'schema':'trnm.hia.tcp-frame-public-write-combined-observation.v1','status':'PASS_M04_COMBINED_PUBLIC_WRITE_SELECTED_SCOPE','base_revision':b.PARENT,'production_activation':False,'whole_node_qualified':False}.items()), 'fresh combined current M04 real observation required')
    actual_nonblock={r['path']:r['fields'] for r in evidence['nonblocking']}
    a.require(FRESH_NONBLOCK_REPORT in actual_nonblock and actual_nonblock[FRESH_NONBLOCK_REPORT].get('schema')=='trnm.hia.socket-nonblocking-combined-observation.v1' and actual_nonblock[FRESH_NONBLOCK_REPORT].get('base_revision')==b.PARENT, 'fresh standalone nonblocking replay required')
    return merged

def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)['sha256']==scope_sha and a.identity(review_raw)['sha256']==review_sha,'scope/review identity differs')
    scope=a.json_exact(scope_raw);names=scope_paths(scope);review=a.json_exact(review_raw)
    a.require(set(review)=={'schema','base_commit','scope_sha256','modified','added','admitted'}
      and review['schema']==REVIEW_SCHEMA and review['base_commit']==b.PARENT and review['scope_sha256']==scope_sha,'v4 review predecessor differs')
    for mode,items in names.items():
        a.require(type(review[mode]) is dict and set(review[mode])==items,'unreviewed or missing '+mode)
        for n,row in review[mode].items():
            if mode=='modified':
                a.require(set(row)=={'before','after'} and row['before']!=row['after'],'modified source identity differs')
                a.pin(row['before']);a.pin(row['after'])
            else:a.pin(row)
    a.require(review['added'][SCOPE]==a.identity(scope_raw),'scope source not bound')
    return scope,review

def verify_prior_equal(root,required,old_map):
    a.require(all(n in old_map and a.identity(a.read_regular(root,n)[0])==old_map[n] for n in required),
              "Worker/DA/CLI preserved prior source bytes differ")
    return required

def verify_preserved(root,prior_scope,old_map,old_builds):
    """Only attest prior source equality; never imply new Worker/DA/CLI executions."""
    required=set()
    for key,rec in prior_scope['artifacts'].items():
        if key=='transport:tcp':continue
        arc=a.verify_artifact(root,rec)
        required.update((rec['path'],rec['receipt']['path']))
        if key.startswith('worker:'):required.update(a.source_manifest(root,rec['receipt']['path'],arc))
        elif key=='da:manifest':required.update(a.da_build_pins(root,prior_scope['dynamic_inputs']['trillionnium/crates/trnm-data-availability/build.rs']['paths']))
    for role in ('worker','da'):
        rec=prior_scope['machine_evidence'][role];raw,_=a.read_regular(root,rec['path'])
        j=a.json_exact(raw);a.require(a.identity(raw)==rec['identity'] and all(j.get(k)==v for k,v in rec['fields'].items()),'preserved prior evidence differs')
        required.add(rec['path'])
    required.update(a.verify_cli_lock(root,prior_scope['worker_cli'],prior_scope['parent']))
    for name,row in prior_scope['dynamic_inputs'].items():
        if name==M04:continue
        required.update(row['paths']);required.add(name)
        required.update(v['source'] for v in row['generated'].values())
        a.require(old_builds[name]==prior_scope['build_scripts'][name],'prior preserved build-script identity differs')
    return verify_prior_equal(root,required,old_map)

def verify_transport(root,scope,prior_scope,evidence,expected_map):
    transport=scope['transport'];record=transport['artifact'];old=prior_scope['artifacts']['transport:tcp']
    a.require(all(record[k]==old[k] for k in ('path','encoded','archive','members')),'M04 prior machine bytes or objects changed')
    arc=a.verify_artifact(root,record)
    names={record['path'],record['receipt']['path']}
    sources=a.tcp_manifest(root,record['receipt']['path'],arc);names.update(sources)
    dyn=a.verify_dynamic(root,{'dynamic_inputs':{M04:transport['dynamic']}},evidence);names.update(dyn)
    for role,rows in scope['evidence'].items():
        for row in rows:
            raw,_=a.read_regular(root,row['path']);j=a.json_exact(raw)
            a.require(a.identity(raw)==row['identity'] and all(k in j and j[k]==v for k,v in row['fields'].items()),'current real reviewed evidence differs: '+row['path'])
            names.add(row['path'])
    verify_fresh_m04(root,transport,sources)
    names.update(verify_nonblock(root))
    names.update(verify_model_research(root))
    a.require(names<=set(expected_map),'current independent artifact/source outside reviewed map')
    return names

def verify_fresh_m04(root,transport,sources):
    j=a.json_exact(a.read_regular(root,FRESH_M04_REPORT)[0]);record=transport['artifact'];dyn=transport['dynamic']
    a.require(j.get('schema')=='trnm.hia.tcp-frame-public-write-combined-observation.v1' and
       j.get('status')=='PASS_M04_COMBINED_PUBLIC_WRITE_SELECTED_SCOPE' and j.get('base_revision')==b.PARENT
       and all(j[k] is False for k in ('ordinary_node_runtime_claimed','production_activation','whole_node_qualified')),
       'fresh M04 source-bound scope differs')
    a.require(len(sources)==25 and j['actual_source_identities']==sources and j['manifest']==record['receipt']['identity'],
       'fresh M04 report actual source map or manifest differs')
    ar=j['native_archive'];a.require({k:ar[k] for k in ('bytes','sha256')}==record['archive'] and ar['identical_to_prior_actual_public_write_archive'] is True,
       'fresh M04 report actual archive differs')
    suites=j['actual_cargo_suites'];a.require(set(suites)=={'default-test','selected-test','default-clippy','selected-clippy'}
       and all(r['exit_code']==0 for r in suites.values()) and all(suites[n]['passed']==13 for n in ('default-test','selected-test'))
       and all(suites[n]['strict_warnings_denied'] is True for n in ('default-clippy','selected-clippy')),
       'fresh M04 actual test or strict Clippy evidence differs')
    a.require(any(r['native_select'] is True and r['output']==dyn['raw'] and sorted(r['relative_rerun_paths'])==dyn['paths']
       for r in j['actual_selected_cargo_build_outputs']) and len(dyn['paths'])==27,
       'fresh M04 actual dynamic build-output report differs')
    prior=j['prior_real_public_route_qualification'];obs=prior['observation']
    a.require(prior['same_native_archive_and_adapter_bytes'] is True and obs['actual_runtime_tests']==9
       and len(obs['actual_native_interrupted_send_comparisons'])==3 and all(r['interrupted_send_rows']==1 and r['eintr_signal_return_rows']==1 for r in obs['actual_native_interrupted_send_comparisons']),
       'retained prior nine public route/three EINTR observations differ')

def verify_model_research(root):
    import gzip
    prefix='evidence/model-loop-current-7854-20261224/'
    j=a.json_exact(a.read_regular(root,prefix+'observation.json')[0]);origin=j['runtime_origin_candidate']
    a.require(j['base_commit']=='7854f0dbd84a5686aee80c04cf535d1bccc64949' and origin['result']=='PASS'
       and origin['new_virtual_origin_tests']==4 and origin['retained_runtime_contract_tests']==17 and origin['retained_sealed_worker_tests']==24,
       'retained original model-origin actual evidence differs')
    names={prefix+'observation.json',origin['source_path'],origin['test_path']}
    for n,key in ((origin['source_path'],'after_sha256'),(origin['test_path'],'test_sha256')):
        a.require(a.identity(a.read_regular(root,n)[0])['sha256']==origin[key],'prior actual model helper current source differs')
    for n,rec in j['source_identity_censuses'].items():
        p=prefix+n+'.gz';actual=gzip.decompress(a.read_regular(root,p)[0]);a.require(a.identity(actual)==rec['raw_identity'],'retained model source census gzip content differs');names.add(p)
    actual=gzip.decompress(a.read_regular(root,prefix+'B-origin-repair-result.json.gz')[0])
    a.require(a.identity(actual)==j['B_after_source_repair']['raw_identity'] and j['B_after_source_repair']['actual_forwards']==64
       and j['B_after_source_repair']['baseline_correct']==16 and j['B_after_source_repair']['candidate_correct']==16,
       'retained same-operator actual model result differs')
    names.add(prefix+'B-origin-repair-result.json.gz')
    sec='hia/qualification/model-runtime-security-525-cpu-x64-20261224/actual-experiment.json'
    z=a.json_exact(a.read_regular(root,sec)[0]);lock='scripts/ci/model-runtime-cpu-security-525-x64.lock.txt'
    a.require(z['source_parent']=='7854f0dbd84a5686aee80c04cf535d1bccc64949'
       and a.identity(a.read_regular(root,lock)[0])['sha256']==z['wheel_lock_sha256'],'isolated prior security candidate wheel-lock identity differs')
    return names|{sec,lock}

def verify_nonblock(root):
    raw,_=a.read_regular(root,FRESH_NONBLOCK_REPORT);j=a.json_exact(raw)
    a.require(j.get('schema')=='trnm.hia.socket-nonblocking-combined-observation.v1' and j.get('base_revision')==b.PARENT,
        'fresh standalone nonblocking observation source differs')
    obs=j['observation'];a.require(obs['status']=='PASS_STANDALONE_SOCKET_NONBLOCKING' and obs['linux_abi_static_assertions_passed'] is True
       and all(obs[k] is False for k in ('ordinary_consumer_activated','production_activation','whole_node_qualified'))
       and obs['compiler_sha256']=='87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54',
       'fresh standalone nonblocking evidence overclaims or differs')
    backends=obs['actual_backends'];a.require(set(backends)=={'direct','selfhost'} and
       all(v['runtime_tests']==5 and v['actual_ioctl_calls']==4 and v['actual_true_calls']==2 and v['actual_false_calls']==2 for v in backends.values()),
       'standalone nonblocking actual test/trace coverage differs')
    sources={'hia/platform/socket_nonblocking_v1/'+name:val for name,val in obs['source_identities'].items()}
    a.require(set(sources)=={n for n in NONBLOCK_PATHS if n.startswith('hia/platform/socket_nonblocking_v1/')},'nonblocking exact standalone source roster differs')
    for n,val in sources.items():a.pin(val);a.require(a.identity(a.read_regular(root,n)[0])==val,'nonblocking actual source identity differs: '+n)
    return set(sources)|{FRESH_NONBLOCK_REPORT}

def validate_registry(root,old_raw,new_raw,expected):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k!='native_foundations'),'registry unrelated top-level state changed')
    pre,post=old['native_foundations'],new['native_foundations']
    a.require(len(post)==len(pre)+1 and [x['id'] for x in post[:-1]]==[x['id'] for x in pre] and post[-1]['id']==NONBLOCK,
        'registry must preserve exact historical order and append one new foundation')
    for x,y in zip(pre,post[:-1]):
        if x['id']!=TCP:a.require(x==y,'unrelated foundation row changed');continue
        a.require(set(x)==set(y) and all(x[k]==y[k] for k in x if k not in ('scope','tests')) and
            y['node_integration_complete'] is False and y['retirement_accepted'] is False,'TCP old source/closure changed')
        a.require(y['scope'].startswith(x['scope']) and len(y['scope'])>len(x['scope']) and y['tests'][:len(x['tests'])]==x['tests']
            and len(y['tests'])>len(x['tests']) and len(set(y['tests']))==len(y['tests']),'TCP old scope and witness list must append')
        for n in y['tests'][len(x['tests']):]:
            a.require(n in TRANSPORT_PATHS and n.startswith('hia/') and n in expected,'TCP witness outside reviewed exact HIA paths');a.read_regular(root,n)
    z=post[-1];a.require(set(z)==set(pre[-1]) and type(z['scope']) is str and z['scope'] and z['sources']==[NONBLOCK_SOURCE]
        and z['node_integration_complete'] is False and z['retirement_accepted'] is False and z['tests'] and len(set(z['tests']))==len(z['tests']),
        'new nonblocking registry row cannot claim complete integration or retirement')
    a.require(not any(NONBLOCK_SOURCE in row['sources'] or row['id']==NONBLOCK for row in pre),'duplicate new HIA foundation')
    for n in [NONBLOCK_SOURCE,*z['tests']]:
        a.require(n in NONBLOCK_PATHS and n in expected,'new foundation witness outside reviewed exact HIA paths');a.read_regular(root,n)

def validate_pq_transition(old_raw,new_raw,review,capture,parent):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION} and
        all(old[k]==new[k] for k in old if k!='pinned_blobs'),'prior PQ history or required roster changed')
    before,after=old['pinned_blobs'],new['pinned_blobs']
    a.require(len(before)==3758 and set(after)==set(before) and len(old['required_paths'])==3662,'PQ exact old pin roster differs')
    changed={n for n in before if before[n]!=after[n]}
    a.require(changed==set(before)&set(review['modified']) and changed,'PQ current changed pin roster differs')
    rec=new[TRANSITION]
    a.require(set(rec)=={'schema','previous_source_commit','previous_corpus','current_pinned_blob_changes','unchanged_pinned_blob_count',
           'required_path_count','scope','prior_source_records_are_current_acceptance','cryptographic_acceptance','production_activation','whole_chain_native_qualification'}
        and rec['schema']=='trnm-pq-reviewed-current-source-transition-v1' and rec['previous_source_commit']==parent
        and rec['previous_corpus']==a.full_identity(old_raw) and rec['unchanged_pinned_blob_count']==len(before)-len(changed)
        and rec['required_path_count']==3662 and set(rec['current_pinned_blob_changes'])==changed
        and all(rec[k] is False for k in ('prior_source_records_are_current_acceptance','cryptographic_acceptance','production_activation','whole_chain_native_qualification')),
        'PQ current transition record differs')
    for n in changed:
        row=rec['current_pinned_blob_changes'][n]
        a.require(set(row)=={'previous','current'} and row['previous']=={**review['modified'][n]['before'],'git_blob':before[n]}
            and row['current']==a.full_identity(capture[n][0]) and row['current']['git_blob']==after[n],'PQ exact changed identity differs: '+n)
    return len(changed)
