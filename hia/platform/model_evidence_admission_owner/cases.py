"""Ordinary producer inputs and complete observable State/View stage histories."""
from __future__ import annotations
import copy,json
from hia.platform.execution_state.cases import History
from hia.platform.model_candidate_owner.cases import producer_inputs,genesis_input,histories,candidate_histories,canonical_bytes
from hia.platform.model_state_owner.admission_cases import admission_histories
from .build import REPOSITORY

MAX=(1<<64)-1

def evidence_producer_inputs():
    policy=json.loads((REPOSITORY/'config/pon/model-evidence-v3.json').read_text())
    authors=[bytes.fromhex(row['author']) for row in policy['sources']]
    result=[]
    for index,row in enumerate(producer_inputs()):
        witness=bytes.fromhex(row['witness_hex'])
        if int.from_bytes(witness[234:242],'little')>MAX//128:continue
        value=copy.deepcopy(row);context=bytearray.fromhex(value['context_hex'])
        context[96:128]=authors[index%len(authors)]
        value['context_hex']=context.hex();value['name']='evidence-'+value['name'];result.append(value)
    for name,round_value in [('height-zero',0),('height-max',MAX//128)]:
        value=copy.deepcopy(result[0]);witness=bytearray.fromhex(value['witness_hex'])
        witness[234:242]=round_value.to_bytes(8,'little')
        value['witness_hex']=witness.hex();value['name']='evidence-'+name;result.append(value)
    # This is ordinary adversarial producer input, not an inference oracle.
    # Actual Rust and actual HIA independently evaluate every resulting model.
    from hia.platform.model_state_owner.cases import wire
    weights=[[0]*257 for _ in range(3)]
    for epoch in range(2048):
        mistakes=0
        for task in policy['tasks']:
            features=task['features'];truth=task['label']
            predicted=max(range(3),key=lambda k:sum(a*b for a,b in zip(weights[k],features)))
            if predicted!=truth:
                mistakes+=1
                weights[truth]=[a+b for a,b in zip(weights[truth],features)]
                weights[predicted]=[a-b for a,b in zip(weights[predicted],features)]
        if mistakes==0:break
    else:raise ValueError('Bound ordinary positive-gain probe did not converge')
    relative=[[a-b for a,b in zip(weights[k],weights[2])] for k in (0,1)]
    aliases=[bytes.fromhex(row['author']) for row in policy['sources']
             if row['source']==policy['sources'][0]['source']]
    if len(aliases)!=2:raise ValueError('Bound development source alias group differs')
    for scale in range(1,6):
        value=copy.deepcopy(result[0]);context=bytearray.fromhex(value['context_hex'])
        context[96:128]=aliases[(scale-1)%2]
        factors=[1,0,0,1,0,0]+[coefficient*scale for row in relative for coefficient in row]
        if max(abs(x) for x in factors)>32767:raise ValueError('Probe is outside original coefficient domain')
        value['name']='evidence-positive-gain-'+str(scale);value['context_hex']=context.hex()
        value['witness_hex']=wire(bytes(context[64:96]),[(0,2,factors)],mask=7,round_number=1).hex()
        result.append(value)
    return result

def evidence_histories(materials,legacy):
    result=[]
    def finish(h):
        row=h.finish();row['schema']='trnm.model-evidence-stage-history.v1';result.append(row)
    def scenario(name,row,state,status=0,*,payload=None,at=None,expected=None,repeat=True):
        request=bytes.fromhex(row['context_hex']+row['witness_hex']) if payload is None else payload
        height=row['height'] if at is None else at
        for view in (False,True):
            h=History('evidence-'+name+('-view' if view else '-state'))
            h.state('s',state);target='s'
            if view:h.step('view.new',a='s',label='view');target='view'
            expect={'status':status}
            if status:expect['data_hex']=''
            elif expected is not None:expect['data_hex']=expected
            h.step('evidence.stage',a=target,data=request,arg=height,expect=expect)
            if view:
                h.export('s',state);h.step('patch.take',a='view',label='patch')
                h.step('patch.export',a='patch');h.step('patch.current',a='patch',b='s',expect={'result':1})
                h.step('patch.apply',a='patch',b='s')
            h.step('state.export',a='s')
            witness=request[160:]
            if len(witness)>=202:h.step('state.get',a='s',key='contribution:'+witness[170:202].hex(),expect={'result':0})
            if repeat:
                h.step('evidence.stage',a='s',data=request,arg=height,expect={'status':1045,'data_hex':''})
                h.steps[-1]['query_allocations']='unchanged'
            finish(h)
    for row in materials:
        scenario(row['name'],row,row['state'],expected=row['contribution_hex'])
    row=materials[0]
    quota=row['source_key'];evidence=row['evidence_key']
    for label,value,status in [
        ('quota-null',None,1200),('quota-false',False,1200),('quota-array',[],1200),('quota-number',1,1200),
        ('quota-string','intakes',1200),('quota-empty',{},1200),('quota-bool',{'intakes':False},1200),
        ('quota-negative',{'intakes':-1},1200),('quota-float',{'intakes':1.0},1200),
        ('quota-at-limit',{'intakes':4},1203),('quota-max',{'intakes':MAX},1203),
        ('quota-last',{'intakes':3,'reserved_units':MAX},0),
        ('quota-unchecked-siblings',{'intakes':0,'schema':False,'source':4,'round':'x','reserved_units':None},0),
        ('quota-opaque-siblings',{'intakes':2,'z':[None,True,-1,1.25,'字\n\\\"'],'a':{'intakes':99}},0),
        ('quota-large',{'intakes':1,'opaque':'λ'*40000},0)]:
        state=copy.deepcopy(row['state']);state[quota]=value;scenario(label,row,state,status)
    for label,value in [('null',None),('false',False),('array',[]),('object',{}),('number',0)]:
        state=copy.deepcopy(row['state']);state[evidence]=value;scenario('duplicate-'+label,row,state,1204)
    state=copy.deepcopy(row['state']);state[evidence]={};state[quota]={'intakes':4}
    scenario('quota-before-duplicate',row,state,1203)
    ids={row['parent_id'],row['candidate_id']}
    for control in row['controls']:
        if control['artifact'] in ids:continue
        state={k:v for k,v in row['state'].items() if control['artifact'] not in k}
        scenario('missing-'+control['role'],row,state,205)
        state[evidence]={};scenario('missing-'+control['role']+'-before-duplicate',row,state,205)
    selected=next(item for item in legacy if item['name']=='zero-base')
    unknown={**selected['state'],**row['control_state']}
    scenario('unknown-source',row,unknown,1202,
             payload=bytes.fromhex(selected['context_hex']+selected['witness_hex']))
    maxrow=next(item for item in materials if item['name']=='evidence-height-max')
    scenario('u64-max-height',maxrow,maxrow['state'],at=MAX)
    positive=[item for item in materials if item['name'].startswith('evidence-positive-gain-')]
    if len(positive)!=5 or len({item['source_key'] for item in positive})!=1:
        raise ValueError('Original shared-source chain material differs')
    for view in (False,True):
        h=History('evidence-shared-source-four-intakes'+('-view' if view else '-state'))
        h.state('s',positive[0]['state']);target='s'
        if view:h.step('view.new',a='s',label='view');target='view'
        for index,item in enumerate(positive):
            expect={'status':0,'data_hex':item['contribution_hex']} if index<4 else {'status':1203,'data_hex':''}
            h.step('evidence.stage',a=target,data=bytes.fromhex(item['context_hex']+item['witness_hex']),
                   arg=item['height'],expect=expect)
        if view:
            h.export('s',positive[0]['state']);h.step('patch.take',a='view',label='patch')
            h.step('patch.export',a='patch');h.step('patch.current',a='patch',b='s',expect={'result':1})
            h.step('patch.apply',a='patch',b='s')
        h.step('state.export',a='s')
        h.step('state.get',a='s',key=positive[0]['source_key'],label='quota',expect={'result_nonzero':True})
        h.step('value.export',a='quota');h.step('value.drop',a='quota')
        h.step('state.get',a='s',key=positive[4]['evidence_key'],expect={'result':0})
        for item in positive:
            witness=bytes.fromhex(item['witness_hex'])
            h.step('state.get',a='s',key='contribution:'+witness[170:202].hex(),expect={'result':0})
        finish(h)
    return result
