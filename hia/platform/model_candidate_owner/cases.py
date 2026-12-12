"""Construct candidate-stage histories; accepted model bytes come from original Rust."""
from __future__ import annotations
import copy
from hia.platform.execution_state.cases import ABSENT, History, patch_bytes
from hia.platform.model_state_owner.cases import canonical_bytes, producer_inputs, genesis_input, histories
from hia.platform.model_state_owner.admission_cases import admission_histories

MAX = (1 << 64)-1
DEFAULT_LIMITS = (16,16,64)


def candidate_histories(produced: list[dict]) -> list[dict]:
    by_name = {row['name']: row for row in produced}
    row = by_name['zero-base']; result = []
    context = bytes.fromhex(row['context_hex']); witness = bytes.fromhex(row['witness_hex'])
    request = context+witness; height = int.from_bytes(witness[234:242], 'little')*128
    current = row['state']['model:current']; cid_key = 'contribution:'+witness[170:202].hex()
    eligible = {'status':'submitted','submitted_height':height,'parent':current,
                'submission_round':height//128,'score':0}

    def stage(h, *, target='s', status=0, payload=request, at=height, limits=DEFAULT_LIMITS,
              expected=None, stable=False):
        expect = {'status':status}
        if status: expect['data_hex'] = ''
        elif expected is not None: expect['data_hex'] = expected
        h.step('candidate.stage', a=target, data=payload, arg=at, expect=expect)
        h.steps[-1]['limits'] = list(limits)
        if stable: h.steps[-1]['query_allocations'] = 'unchanged'

    def finish(h):
        case = h.finish(); case['schema'] = 'trnm.model-candidate-history.v1'; result.append(case)

    def scenario(name, state, status, *, limits=DEFAULT_LIMITS, phase='history',
                 payload=request, at=height, views=(False,True), preserve_result=False):
        for use_view in views:
            h = History('candidate-'+name+('-view' if use_view else '-state'))
            h.state('s',state); target = 's'
            if use_view:
                h.step('view.new',a='s',label='view'); target = 'view'
            stage(h,target=target,status=status,payload=payload,at=at,limits=limits,
                  expected=row['admission_result_hex'] if status==0 and at==height else None)
            if status:
                stage(h,target=target,status=status,payload=payload,at=at,limits=limits,stable=True)
            if use_view:
                h.export('s',state)
                h.step('patch.take',a='view',label='patch')
                if status and phase in ('decode','current','history','duplicate','before-parent'):
                    reads = {} if phase=='decode' else {'model:current':state.get('model:current',ABSENT)}
                    scans = {} if phase in ('decode','current') else {'contribution:':{
                        key:value for key,value in state.items() if key.startswith('contribution:')}}
                    if phase in ('duplicate','before-parent'): reads[cid_key] = state.get(cid_key,ABSENT)
                    h.step('patch.export',a='patch',expect={
                        'data_hex':patch_bytes({},reads,scans,0,b'').hex()})
                else:
                    h.step('patch.export',a='patch')
                h.step('patch.current',a='patch',b='s',expect={'result':1})
                h.step('patch.apply',a='patch',b='s')
            expected_state = state if status else dict(state,**{
                key:value for key,value in row['admitted_state'].items() if key not in row['state'] or value!=row['state'][key]})
            h.export('s',expected_state)
            if not status:
                h.step('state.get',a='s',key=cid_key,expect={'result':0})
                if not preserve_result:
                    stage(h,status=1045,payload=payload,at=at,limits=limits,stable=True)
            finish(h)

    # All source fixtures are newly produced by the actual original lib-test.
    for name in ('zero-base','release-mixed','graph-only','actual-genesis'):
        selected = by_name[name]; raw = bytes.fromhex(selected['context_hex']+selected['witness_hex'])
        at = int.from_bytes(bytes.fromhex(selected['witness_hex'])[234:242],'little')*128
        for use_view in (False,True):
            h = History('candidate-real-model-mutation-'+name+('-view' if use_view else '-state'))
            initial = selected['state']; admitted = selected['admitted_state']
            h.state('s',initial); target = 's'
            if use_view:
                h.step('state.clone',a='s',label='concurrent')
                h.step('view.new',a='s',label='view'); target='view'
                stage(h,status=66,payload=raw,at=at,stable=True)
            stage(h,target=target,payload=raw,at=at,expected=selected['admission_result_hex'])
            key = 'contribution:'+bytes.fromhex(selected['witness_hex'])[170:202].hex()
            if use_view:
                writes = {k:v for k,v in admitted.items() if k not in initial or v!=initial[k]}
                parent_prefix = next(k[:-4] for k in initial if k.endswith(':meta'))
                candidate_prefix = next(k[:-4] for k in writes if k.endswith(':meta'))
                reads = {'model:current':initial['model:current'],key:ABSENT}
                release='release:'+initial['model:current']
                if release in initial: reads[release]=initial[release]
                reads.update({k:initial.get(k,ABSENT) for k in writes})
                scans={'contribution:':{},parent_prefix.replace('v3:','v2:'):{},
                    parent_prefix:{k:v for k,v in initial.items() if k.startswith(parent_prefix)},candidate_prefix:{}}
                h.export('s',initial)
                h.step('patch.take',a='view',label='patch',arg=23,data=b'candidate-stage-only\0')
                h.step('patch.export',a='patch',expect={'data_hex':patch_bytes(writes,reads,scans,23,b'candidate-stage-only\0').hex()})
                h.step('patch.current',a='patch',b='concurrent',expect={'result':1})
                h.put('concurrent','contributionX:outside',None)
                h.step('patch.current',a='patch',b='concurrent',expect={'result':1})
                h.put('concurrent','contribution:late-invalid',None)
                h.step('patch.current',a='patch',b='concurrent',expect={'result':0})
                h.step('state.remove',a='concurrent',key='contribution:late-invalid')
                h.step('patch.current',a='patch',b='concurrent',expect={'result':1})
                h.put('concurrent','model:current','different')
                h.step('patch.current',a='patch',b='concurrent',expect={'result':0})
                h.step('patch.apply',a='patch',b='s')
            h.export('s',admitted); h.step('state.get',a='s',key=key,expect={'result':0})
            stage(h,status=1045,payload=raw,at=at,stable=True)
            finish(h)

    broken = dict(row['state']); broken.pop('model:current')
    for name, value in (('missing',ABSENT),('null',None),('bool',False),('u64',1),('float',1.0),('array',[]),('object',{})):
        state=dict(broken)
        if value is not ABSENT: state['model:current']=value
        scenario('current-'+name,state,1101,phase='current',at=0)
    bad = bytearray(witness); bad[0]=0
    for name, raw in (('empty',b''),('short',witness[:10]),('short-header',witness[:241]),
                      ('version',bytes(bad)),('trailing',witness+b'\0')):
        scenario('decode-before-current-'+name,broken,1100,phase='decode',payload=context+raw,at=0)

    for count in (0,1,15,16,17,33):
        state=dict(row['state'],**{'contribution:%03d'%i:dict(eligible) for i in range(count)})
        scenario('default-history-bound-'+str(count),state,1103 if count>=16 else 0)
    for count, limit in ((0,0),(0,1),(1,0),(1,1),(1,2),(3,2),(3,3),(3,4),(16,16),(17,16),(17,MAX)):
        state=dict(row['state'],**{'contribution:%03d'%i:dict(eligible) for i in range(count)})
        scenario('active-bound-%d-%d'%(count,limit),state,1104 if count>=limit else 0,limits=(MAX,limit,64))
    scenario('history-before-invalid-and-active-and-duplicate',
        dict(row['state'],**{cid_key:None}),1103,limits=(1,0,0))
    scenario('active-before-duplicate',dict(row['state'],**{cid_key:dict(eligible)}),1104,limits=(2,1,64))
    scenario('duplicate-after-all-history',dict(row['state'],**{cid_key:dict(eligible)}),1105,phase='duplicate')
    scenario('invalid-history-before-duplicate',dict(row['state'],**{cid_key:None}),1101)
    scenario('late-invalid-after-active-limit-already-met',
        dict(row['state'],**{'contribution:a':dict(eligible),'contribution:z':None}),1101,limits=(MAX,1,64))

    variants=[]
    for name,value in (('null',None),('bool',False),('number',1),('string','submitted'),('array',[])):
        variants.append(('history-value-'+name,value,1101,DEFAULT_LIMITS))
    def changed(name, changes, status, limits=DEFAULT_LIMITS):
        value=dict(eligible)
        for key,item in changes.items():
            if item is ABSENT: value.pop(key,None)
            else: value[key]=item
        variants.append((name,value,status,limits))
    for name,value in (('missing',ABSENT),('null',None),('bool',True),('numeric',1),('array',[])):
        changed('status-'+name,{'status':value},1101)
    changed('submitted-missing-default-height',{'submitted_height':ABSENT},0)
    for name,value in (('null',None),('bool',False),('float',1.0),('negative',-1),('string','128')):
        changed('submitted-'+name,{'submitted_height':value,'parent':'other'},1102)
    changed('submitted-before-parent-missing',{'submitted_height':None,'parent':ABSENT},1102)
    changed('submitted-before-inactive-status',{'submitted_height':None,'status':'adopted'},1102)
    for name,value in (('missing',ABSENT),('null',None),('bool',False),('array',[])):
        changed('parent-'+name,{'parent':value},1101)
    changed('parent-mismatch-skips-invalid-round',{'parent':'other','submission_round':None},0)
    changed('unicode-parent-skips-invalid-score',{'parent':'λ','status':'evaluated','score':None},0)
    changed('round-missing-default-zero',{'submission_round':ABSENT},0)
    for name,value in (('null',None),('bool',False),('float',1.0),('negative',-1),('string','1')):
        changed('round-'+name,{'submission_round':value},1102)
    changed('round-before-inactive-status',{'submission_round':None,'status':'adopted'},1102)
    changed('round-mismatch-skips-invalid-score',{'submission_round':0,'status':'evaluated','score':None},0)
    changed('inactive-status-skips-overflow',{'status':'adopted','submitted_height':MAX},0)
    changed('submitted-status-ignores-score-type',{'score':[]},0)
    changed('evaluated-score-missing',{'status':'evaluated','score':ABSENT},1101)
    for name,value in (('null',None),('bool',False),('float',0.0),('negative',-1),('string','1')):
        changed('evaluated-score-'+name,{'status':'evaluated','score':value},1102)
    changed('evaluated-zero-skips-lifetime-overflow',{'status':'evaluated','score':0,'submitted_height':MAX},0)
    changed('evaluated-positive-is-active',{'status':'evaluated','score':1},1104,(16,1,64))
    changed('lifetime-inclusive',{'submitted_height':height-64},1104,(16,1,64))
    changed('lifetime-expired',{'submitted_height':height-65},0,(16,1,64))
    changed('lifetime-overflow',{'submitted_height':MAX},1102)
    changed('lifetime-zero-no-overflow',{'submitted_height':MAX},1104,(16,1,0))
    changed('lifetime-max-exact',{'submitted_height':0},1104,(16,1,MAX))
    changed('lifetime-max-overflow',{'submitted_height':1},1102,(16,1,MAX))
    changed('unknown-fields-retained',{'unknown':{'λ':[None,False,-0.0],'long':'x'*65537}},0)
    for name,value,status,limits in variants:
        scenario(name,dict(row['state'],**{'contribution:case':value}),status,limits=limits)

    # Witness decode runs first; round/family admission happens after duplicate.
    for name, state, expected, phase in (
        ('round-after-empty-prefix',dict(row['state']),1044,'before-parent'),
        ('round-after-duplicate',dict(row['state'],**{cid_key:dict(eligible,submission_round=0)}),1105,'duplicate'),
        ('round-after-invalid-history',dict(row['state'],**{'contribution:x':None}),1101,'history'),
    ):
        scenario(name,state,expected,phase=phase,at=0)
    bad=bytearray(witness);bad[10]^=1
    scenario('family-after-duplicate',dict(row['state'],**{cid_key:dict(eligible)}),1105,phase='duplicate',payload=context+bad)
    scenario('family-after-prefix',dict(row['state']),1040,phase='before-parent',payload=context+bad)
    changed_context=bytearray(context);changed_context[0]^=1
    scenario('computed-hash-after-original-model-load',dict(row['state']),1042,phase='admit',payload=bytes(changed_context)+witness)

    # First View scan remains authoritative even after an ordinary overlay write.
    history_key='contribution:overlay'; initial=dict(row['state'],**{history_key:dict(eligible)})
    h=History('candidate-view-first-prefix-and-prior-write-on-refusal');h.state('s',initial)
    h.step('view.new',a='s',label='view');h.step('view.scan',a='view',key='contribution:',label='snapshot')
    invalid=dict(eligible,submitted_height=None);value=h.value(invalid)
    h.step('view.put',a='view',b=value,key=history_key)
    stage(h,target='view',status=1102);stage(h,target='view',status=1102,stable=True)
    h.export('s',initial);h.step('patch.take',a='view',label='patch')
    h.step('patch.export',a='patch',expect={'data_hex':patch_bytes({history_key:invalid},
        {history_key:initial[history_key],'model:current':current},
        {'contribution:':{history_key:initial[history_key]}},0,b'').hex()})
    h.step('patch.apply',a='patch',b='s');h.export('s',dict(initial,**{history_key:invalid}));finish(h)

    h=History('candidate-view-current-overlay-refusal');h.state('s',row['state']);h.step('view.new',a='s',label='view')
    value=h.value(None);h.step('view.put',a='view',b=value,key='model:current')
    stage(h,target='view',status=1101,stable=True);h.step('patch.take',a='view',label='patch')
    h.step('patch.export',a='patch',expect={'data_hex':patch_bytes({'model:current':None},
        {'model:current':current},{},0,b'').hex()});h.export('s',row['state']);finish(h)

    h=History('candidate-local-handle-and-frame-controls');h.state('s',row['state'])
    value=h.value(None,label='value');stage(h,target=value,status=68,stable=True)
    stage(h,status=64,payload=context[:-1],stable=True)
    h.step('state.drop',a='s');stage(h,status=65,stable=True);finish(h)
    return result


def all_histories(produced: list[dict]) -> list[dict]:
    return histories(produced)+admission_histories(produced)+candidate_histories(produced)
