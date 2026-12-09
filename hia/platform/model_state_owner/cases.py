"""Deterministic producer inputs and histories over actual original-produced rows.

No candidate arithmetic or model hash is implemented by this corpus author.
Accepted model bytes, all four hashes and stored metadata/chunks come from the
complete original Rust producer. Mutations are inputs, never an execution proxy.
"""
from __future__ import annotations
import json, struct
from hia.platform.execution_state.cases import ABSENT, History, patch_bytes


def canonical_bytes(rows)->bytes:
    return b''.join(json.dumps(row,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n' for row in rows)


def operation(target:int,rank:int=1,*,a:int=1,b:int=1,row:int=0,column:int=0):
    factors=[0]*(260*rank);factors[row*rank]=b;factors[3*rank+column]=a
    return (target,rank,factors)


def wire(family:bytes,operations:list,*,mask:int=7,round_number:int=1)->bytes:
    return b'ILF3\x03\0'+bytes([mask,len(operations)])+b'\0\x04'+family+bytes(192)+struct.pack('<Q',round_number)+b''.join(bytes([target,rank])+struct.pack('<'+'h'*len(factors),*factors) for target,rank,factors in operations)


def model(family:bytes,coefficients:list[int],mask:int=7)->bytes:
    return b'ILM3\x03\0'+family+struct.pack('<4H',1024,3,257,3)+bytes([mask,0])+struct.pack('<3855h',*coefficients)


def producer_inputs()->list[dict]:
    family=b'\x43'*32;context=b'\x11'*32+b'\x22'*32+family+b'\x44'*32+b'\xfe'*32
    zero=[0]*3855;maximum=zero.copy();maximum[0]=32767
    rank2=operation(0,2);rank2[2][0]=32767;rank2[2][1]=32766;rank2[2][6]=1;rank2[2][263]=-1
    dense=operation(2);dense[2][:3]=[1,-1,1];dense[2][3:]=[3 if i%2 else -3 for i in range(257)]
    rows=[]
    def add(name,coefficients,operations,mask=7,round_number=1):
        rows.append({'name':name,'context_hex':context.hex(),'reference_hex':(bytes([len(rows)+60])*32).hex(),
            'parent_hex':model(family,coefficients).hex(),'witness_hex':wire(family,operations,mask=mask,round_number=round_number).hex()})
    add('zero-base',zero,[operation(0)])
    add('release-mixed',[(i*7)%41-20 for i in range(3855)],[operation(4,a=-3,row=2,column=256)])
    add('rank-two-cancellation',zero,[rank2])
    add('graph-only',zero,[],mask=1)
    add('range-parent',maximum,[operation(4)])
    add('max-round',zero,[operation(1,row=1,column=17)],round_number=(1<<64)-1)
    add('dense-boundary',zero,[dense])
    add('three-targets',zero,[operation(0),operation(1,a=-2,row=2,column=256),operation(4,a=3,row=1,column=12)])
    seed=0x7341A9C2
    def next_value():
        nonlocal seed
        seed=(1664525*seed+1013904223)&0xffffffff
        return seed
    for i in range(12):
        coefficients=[next_value()%81-40 for _ in range(3855)]
        target=next_value()%5;row=next_value()%3;column=next_value()%257;a=int(next_value()%9)+1;b=-1 if next_value()&1 else 1
        add('deterministic-'+str(i),coefficients,[operation(target,a=a,b=b,row=row,column=column)],mask=1+next_value()%7,round_number=next_value())
    return rows


def genesis_input(produced:list[dict])->list[dict]:
    row=produced[0];artifact=bytes.fromhex(row['load_hex'])[32:64]
    context=bytes.fromhex(row['context_hex'])[:128]+artifact
    return [{'name':'actual-genesis','context_hex':context.hex(),'reference_hex':artifact.hex(),
        'parent_hex':row['parent_hex'],'witness_hex':row['witness_hex']}]


def histories(produced:list[dict])->list[dict]:
    names=[row['name'] for row in produced]
    if names!=[row['name'] for row in producer_inputs()]+['actual-genesis']:raise ValueError('Original producer rows missing, extra or reordered')
    by_name={row['name']:row for row in produced};result=[]
    def start(name,row):
        h=History(name);h.state('s',row['state']);return h
    def query(h,row,op='model.load',*,state='s',status=0,data=None,expected=None,stable=False):
        payload=bytes.fromhex(row['context_hex'])+(bytes.fromhex(row['witness_hex']) if op=='model.verify' else b'') if data is None else data
        if expected is None:expected='' if status else row['load_hex' if op=='model.load' else 'verify_hex']
        h.step(op,a=state,data=payload,expect={'status':status,'data_hex':expected})
        if stable:h.steps[-1]['query_allocations']='unchanged'
    def finish(h):
        row=h.finish();row['schema']='trnm.model-state-history.v1';result.append(row)
    for row in produced:
        h=start('actual-original-produced-'+row['name'],row)
        query(h,row);query(h,row,'model.verify')
        h.step('state.clone',a='s',label='clone');h.step('state.drop',a='s')
        query(h,row,state='clone');query(h,row,'model.verify',state='clone')
        finish(h)
    row=by_name['actual-genesis'];h=start('actual-genesis-current-ref-corrupt-restore',row)
    query(h,row)
    h.step('state.remove',a='s',key='model:current');query(h,row,status=200)
    for value,status in ((None,200),(17,200),([],200),({},200),('',201),('a'*63,201),('A'*64,201),('g'*64,201)):
        h.put('s','model:current',value);query(h,row,status=status)
        h.put('s','model:current',row['state']['model:current']);query(h,row)
    h.value('grow-'+('x'*524289),label='large');h.step('value.drop',a='large')
    for i in range(24):
        h.step('state.clone',a='s',label='temporary');query(h,row,'model.verify',state='temporary');h.step('state.drop',a='temporary')
    finish(h)
    row=by_name['zero-base'];h=start('release-fields-and-current-parent-switch',row)
    current=row['state']['model:current'];release='release:'+current;valid=row['state'][release]
    h.step('state.remove',a='s',key=release);query(h,row,status=202)
    for value,status in ((None,203),({},203),({'family':'0'*64},203),({'family':valid['family']},202),({'family':valid['family'],'artifact':None},202),({'family':valid['family'],'artifact':'A'*64},201)):
        h.put('s',release,value);query(h,row,status=status)
        h.put('s',release,valid);query(h,row,'model.verify')
    other=by_name['release-mixed']
    for key,value in other['state'].items():h.put('s',key,value)
    query(h,other);query(h,other,'model.verify')
    query(h,row,'model.verify',status=1041)
    h.put('s','model:current',current);query(h,row,'model.verify')
    changed=bytearray.fromhex(row['context_hex']);changed[64]^=1
    query(h,row,status=203,data=bytes(changed))
    h.put('s','model:current',other['state']['model:current']);query(h,other)
    finish(h)
    row=by_name['zero-base'];keys=list(row['state']);meta=next(k for k in keys if k.endswith(':meta'));prefix=meta[:-4];valid=row['state'][meta]
    h=start('namespace-count-metadata-and-chunk-refusals',row)
    h.put('s',prefix.replace('v3:','v2:')+'anything',None);h.put('s',meta,None);query(h,row,status=204)
    h.step('state.remove',a='s',key=prefix.replace('v3:','v2:')+'anything');query(h,row,status=206)
    h.step('state.remove',a='s',key=meta);query(h,row,status=205)
    h.put('s',meta,valid);h.put('s',prefix+'extra',None);query(h,row,status=206)
    h.step('state.remove',a='s',key=prefix+'extra');query(h,row)
    variants=[None,[],0,{},dict(valid,extra=0),dict(valid,bytes=7758.0),dict(valid,bytes=7757),dict(valid,chunks=8.0),dict(valid,chunks=9),dict(valid,schema='integer-model-chunks-v2'),dict(valid,family='0'*64)]
    for value in variants:
        h.put('s',meta,value);query(h,row,status=206);h.put('s',meta,valid)
    chunks=sorted(k for k in keys if k.startswith(prefix) and k!=meta)
    for key in chunks:
        h.step('state.remove',a='s',key=key);query(h,row,status=206)
        h.put('s',prefix+'unrelated',0);query(h,row,status=207)
        h.step('state.remove',a='s',key=prefix+'unrelated')
        for value in (None,0,[],row['state'][key][:-1],'F'+row['state'][key][1:]):
            h.put('s',key,value);query(h,row,status=207)
        h.put('s',key,row['state'][key]);query(h,row)
    finish(h)
    h=start('typed-model-content-before-hash',row);key=chunks[0];original=bytes.fromhex(row['state'][key])
    for index,value,status in ((0,0,209),(4,2,209),(6,0,210),(38,1,210),(46,0,211),(47,1,210),(48,0,213)):
        changed=bytearray(original);changed[index]=value
        if changed==original:changed[index]^=1
        h.put('s',key,changed.hex());query(h,row,status=status)
        h.put('s',key,row['state'][key]);query(h,row)
    changed=bytearray(original);changed[48:50]=b'\0\x80';h.put('s',key,changed.hex());query(h,row,status=212)
    h.put('s',key,row['state'][key]);query(h,row,'model.verify');finish(h)
    h=start('view-patch-changes-actual-state-parent',row)
    h.step('view.new',a='s',label='view');query(h,row,state='view')
    h.step('view.get',a='view',key=meta,label='oldmeta');h.step('view.scan',a='view',key=prefix,label='scan')
    invalid=h.value(None);h.step('view.put',a='view',b=invalid,key=meta)
    query(h,row,state='view',status=206,stable=True)
    h.step('patch.take',a='view',label='patch');h.step('patch.current',a='patch',b='s',expect={'result':1})
    h.step('patch.apply',a='patch',b='s');query(h,row,status=206);query(h,row,'model.verify',status=206)
    h.step('value.clone',a='oldmeta',label='restored');h.step('state.put',a='s',b='restored',key=meta)
    query(h,row,'model.verify');h.step('state.drop',a='scan');h.step('value.drop',a='oldmeta')
    h.step('state.clone',a='s',label='other');h.step('state.clear',a='s');query(h,row,status=200);query(h,row,state='other')
    h.step('state.drop',a='s');query(h,row,state='s',status=65);finish(h)
    h=start('wire-numeric-and-actual-context-bindings',row)
    context=bytes.fromhex(row['context_hex']);w=bytes.fromhex(row['witness_hex'])
    for index,value,status in ((0,0,1012),(4,2,1012),(8,1,1012),(6,0,1014),(7,4,1014),(242,5,1014),(243,0,1014),(10,0,1040),(42,0,1041),(74,0,1041),(106,0,1042),(138,0,1042),(170,0,1042),(234,2,1042)):
        changed=bytearray(w);changed[index]=value
        if changed==w:changed[index]^=1
        query(h,row,'model.verify',status=status,data=context+changed)
    for raw,status in ((w[:242],1011),(w[:-1],1011),(w+b'\0',1011),(w[:241],64),(w+bytes(1969-len(context)-len(w)),64)):
        query(h,row,'model.verify',status=status,data=context+raw)
    changed=bytearray(w);changed[244:246]=b'\0\x80';query(h,row,'model.verify',status=1013,data=context+changed)
    changed=bytearray(w);changed[202]^=1;query(h,row,'model.verify',data=context+changed)
    for operations,status in (([operation(0,a=32767,b=2)],1031),([operation(0,a=0)],1033),([],1034)):
        changed=bytearray(w[:242]);changed[7]=len(operations)
        changed.extend(wire(context[64:96],operations)[242:])
        query(h,row,'model.verify',status=status,data=context+changed)
    for index in (0,32,96):
        changed=bytearray(context);changed[index]^=1
        query(h,row,'model.verify',status=1042,data=changed+w)
    query(h,row,'model.verify');finish(h)
    row=by_name['range-parent'];h=start('real-parent-coefficient-overflow',row)
    w=bytearray.fromhex(row['witness_hex']);w[242]=0
    query(h,row,'model.verify',status=1032,data=bytes.fromhex(row['context_hex'])+w)
    query(h,row,'model.verify');finish(h)
    # Each expected Patch below contains the exact original-produced Values.
    # Encoding these observations is not a model computation or View emulator.
    def observations(row):
        rows=row['state'];current=rows['model:current'];release='release:'+current
        reads={'model:current':current}
        if release in rows:reads[release]=rows[release]
        prefix=next(k for k in rows if k.endswith(':meta'))[:-4]
        scans={prefix.replace('v3:','v2:'):{},prefix:{k:v for k,v in rows.items() if k.startswith(prefix)}}
        return reads,scans,prefix
    for name in ('zero-base','release-mixed','rank-two-cancellation','actual-genesis'):
        row=by_name[name];reads,scans,prefix=observations(row)
        h=start('view-model-complete-readset-'+name,row)
        h.step('state.clone',a='s',label='current');h.step('view.new',a='s',label='view')
        query(h,row,state='view');query(h,row,'model.verify',state='view',stable=True)
        query(h,row,state='view',stable=True);query(h,row,'model.verify',state='view',stable=True)
        h.step('patch.take',a='view',label='patch',arg=17,data=b'view\0model')
        query(h,row,state='view',status=65,stable=True)
        if name=='zero-base':query(h,row,state='patch',status=68,stable=True)
        h.step('patch.export',a='patch',expect={'data_hex':patch_bytes({},reads,scans,17,b'view\0model').hex()})
        h.step('patch.current',a='patch',b='s',expect={'result':1})
        h.step('patch.current',a='patch',b='current',expect={'result':1})
        h.put('current',prefix+'later',{'nested':[None,'\0λ']})
        h.step('patch.current',a='patch',b='current',expect={'result':0})
        h.step('state.remove',a='current',key=prefix+'later')
        h.step('patch.current',a='patch',b='current',expect={'result':1})
        h.put('current',prefix.replace('v3:','v2:')+'later',None)
        h.step('patch.current',a='patch',b='current',expect={'result':0})
        h.step('patch.clone',a='patch',label='copy');h.step('patch.drop',a='patch')
        h.step('patch.current',a='copy',b='s',expect={'result':1})
        finish(h)
    row=by_name['zero-base'];reads,scans,prefix=observations(row)
    current=row['state']['model:current'];release='release:'+current
    failure_cases=[
        ('missing-current',{'model:current':ABSENT},200,{'model:current':ABSENT}),
        ('null-current',{'model:current':None},200,{'model:current':None}),
        ('noncanonical-current',{'model:current':'A'*64},201,{'model:current':'A'*64}),
        ('missing-release',{release:ABSENT},202,{'model:current':current,release:ABSENT}),
        ('wrong-release-family',{release:{'family':'0'*64}},203,{'model:current':current,release:{'family':'0'*64}}),
    ]
    for name,changes,status,expected_reads in failure_cases:
        initial=dict(row['state'])
        for key,value in changes.items():
            if value is ABSENT:initial.pop(key)
            else:initial[key]=value
        h=History('view-model-failed-readset-'+name);h.state('s',initial)
        h.step('state.clone',a='s',label='current');h.step('view.new',a='s',label='view')
        query(h,row,state='view',status=status);query(h,row,'model.verify',state='view',status=status,stable=True)
        h.step('patch.take',a='view',label='patch')
        h.step('patch.export',a='patch',expect={'data_hex':patch_bytes({},expected_reads,{},0,b'').hex()})
        h.step('patch.current',a='patch',b='current',expect={'result':1})
        repaired=next(iter(changes));h.put('current',repaired,row['state'][repaired])
        h.step('patch.current',a='patch',b='current',expect={'result':0})
        finish(h)
    h=start('view-model-overlay-switch-and-restore',row);other=by_name['release-mixed']
    h.step('view.new',a='s',label='view');query(h,row,state='view')
    writes={}
    for key,value in other['state'].items():
        handle=h.value(value);h.step('view.put',a='view',b=handle,key=key);writes[key]=value
    query(h,other,state='view');query(h,other,'model.verify',state='view',stable=True)
    handle=h.value(current);h.step('view.put',a='view',b=handle,key='model:current');writes['model:current']=current
    query(h,row,'model.verify',state='view',stable=True)
    expected_reads=dict(reads)
    for key in writes:expected_reads.setdefault(key,row['state'].get(key,ABSENT))
    _,other_scans,_=observations(other)
    expected_scans=dict(scans)
    for scan_prefix in other_scans:expected_scans[scan_prefix]={k:v for k,v in row['state'].items() if k.startswith(scan_prefix)}
    h.step('patch.take',a='view',label='patch')
    h.step('patch.export',a='patch',expect={'data_hex':patch_bytes(writes,expected_reads,expected_scans,0,b'').hex()})
    h.step('patch.current',a='patch',b='s',expect={'result':1});h.export('s',row['state']);finish(h)
    initial=dict(row['state'])
    for i in range(96):initial[prefix+'extra-'+str(i).zfill(3)+'\0λ']={'index':i,'value':[None,False,float(i)]}
    final_key=prefix+'z'*4097;initial[final_key]='long key snapshot'
    h=History('view-model-complete-refused-prefix-snapshot');h.state('s',initial)
    h.step('state.clone',a='s',label='current');h.step('view.new',a='s',label='view')
    query(h,row,state='view',status=206);query(h,row,'model.verify',state='view',status=206,stable=True)
    query(h,row,state='view',status=206,stable=True)
    h.step('patch.take',a='view',label='patch')
    complete_scans={key:{k:v for k,v in initial.items() if k.startswith(key)} for key in scans}
    h.step('patch.export',a='patch',expect={'data_hex':patch_bytes({},reads,complete_scans,0,b'').hex()})
    h.step('patch.current',a='patch',b='current',expect={'result':1})
    h.put('current',final_key,'changed final row');h.step('patch.current',a='patch',b='current',expect={'result':0})
    h.put('current',final_key,initial[final_key]);h.step('patch.current',a='patch',b='current',expect={'result':1})
    finish(h)
    h=start('view-model-independent-borrowed-histories',row)
    h.step('view.new',a='s',label='first');h.step('view.new',a='s',label='second')
    query(h,row,state='first');query(h,row,'model.verify',state='second')
    query(h,row,'model.verify',state='first',stable=True);query(h,row,state='second',stable=True)
    for view in ('first','second'):
        h.step('patch.take',a=view,label=view+'-patch')
        h.step('patch.export',a=view+'-patch',expect={'data_hex':patch_bytes({},reads,scans,0,b'').hex()})
    h.step('patch.drop',a='first-patch');h.step('patch.current',a='second-patch',b='s',expect={'result':1})
    h.step('patch.apply',a='second-patch',b='s');h.export('s',row['state'])
    h.step('view.new',a='s',label='disposable');query(h,row,'model.verify',state='disposable')
    h.step('view.drop',a='disposable');query(h,row,stable=True);finish(h)
    h=start('view-model-late-refusal-retains-original-observations',row)
    h.step('view.new',a='s',label='view');bad=bytearray.fromhex(row['witness_hex']);bad[0]=0
    invalid=bytes.fromhex(row['context_hex'])+bad
    query(h,row,'model.verify',state='view',status=1012,data=invalid)
    query(h,row,'model.verify',state='view',status=1012,data=invalid,stable=True)
    meta=prefix+'meta';handle=h.value(None);h.step('view.put',a='view',b=handle,key=meta)
    query(h,row,'model.verify',state='view',status=206,stable=True)
    handle=h.value(row['state'][meta]);h.step('view.put',a='view',b=handle,key=meta)
    query(h,row,'model.verify',state='view',stable=True)
    h.step('patch.take',a='view',label='patch')
    h.step('patch.export',a='patch',expect={'data_hex':patch_bytes({meta:row['state'][meta]},dict(reads,**{meta:row['state'][meta]}),scans,0,b'').hex()})
    h.step('patch.current',a='patch',b='s',expect={'result':1});finish(h)
    return result
