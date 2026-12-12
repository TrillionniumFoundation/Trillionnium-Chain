"""Exact fixed private Value templates; every variable field is filled by HIA."""
from __future__ import annotations
import struct
from .static_policy import policy, pack


def value(fields):
    raw=bytearray(b'JVT1');rows=[];dynamic=[]
    def node(item,parent=0,key_at=0,key_size=0):
        at=len(raw);rows.append((at,parent,key_at,key_size,0));ordinal=len(rows)
        if isinstance(item,dict):
            raw.extend(b'\x08'+bytes(4)+struct.pack('<I',len(item)))
            for key,child in sorted(item.items()):
                text=key.encode('ascii')
                if any(x<32 or x in (34,92) for x in text):raise ValueError('Unsafe fixed JSON key')
                raw.extend(struct.pack('<I',len(text)));position=len(raw);raw.extend(text)
                node(child,ordinal,position,len(text))
        elif isinstance(item,list):
            raw.extend(b'\x07'+bytes(4)+struct.pack('<I',len(item)))
            for child in item:node(child,ordinal)
        elif isinstance(item,tuple):
            kind,source=item
            if kind in (1,5,6):
                raw.extend(b'\x06'+struct.pack('<I',64));dynamic.append((32+len(raw),kind,source));raw.extend(b'0'*64)
            elif kind in (2,3,4):
                raw.extend(b'\x03'+struct.pack('<I',8));dynamic.append((32+len(raw),kind,source));raw.extend(bytes(8))
            else:raise ValueError('Unsupported dynamic Value field')
        elif type(item) is bool:
            raw.extend(bytes([2 if item else 1])+bytes(4))
        elif isinstance(item,str):
            text=item.encode('ascii')
            if any(x<32 or x in (34,92) for x in text):raise ValueError('Unsafe fixed JSON string')
            raw.extend(b'\x06'+struct.pack('<I',len(text))+text)
        elif type(item) is int and 0<=item<1<<64:
            raw.extend(b'\x03'+struct.pack('<I',8)+struct.pack('<Q',item))
        else:raise TypeError(item)
        struct.pack_into('<I',raw,at+1,len(raw)-at-5)
    node(fields)
    table=(32+len(raw)+7)&~7
    record=bytearray(struct.pack('<4Q',1,len(raw),len(rows),table));record.extend(raw);record.extend(bytes(table-len(record)))
    for row in rows:record.extend(struct.pack('<5Q',*row))
    return bytes(record),dynamic



def canonical_schedule(body, dynamic):
    """Compile only the fixed unsigned record layout to literal/field spans.

    The native writer reads every changing field from its freshly constructed
    private Value; no record, digest, score or caller authority is precomputed.
    """
    events=[];variable={dest:(kind,source) for dest,kind,source in dynamic}
    used=set()
    def literal(raw):
        if events and events[-1][0]==0:
            events[-1]=(0,events[-1][1]+raw)
        else:events.append((0,raw))
    def number(at):return struct.unpack_from('<I',body,at)[0]
    def node(at):
        tag=body[at];size=number(at+1);end=at+5+size
        if end>len(body):raise ValueError('Fixed JSON node exceeds Value')
        payload=at+5
        if tag==8:
            count=number(payload);cursor=at+9;literal(b'{')
            for index in range(count):
                if index:literal(b',')
                length=number(cursor);cursor+=4;key=body[cursor:cursor+length];cursor+=length
                if len(key)!=length or any(c<32 or c>127 or c in (34,92) for c in key):
                    raise ValueError('Unsafe fixed JSON member')
                literal(b'"'+key+b'":');cursor=node(cursor)
            literal(b'}')
            if cursor!=end:raise ValueError('Fixed object extent mismatch')
        elif tag==7:
            count=number(payload);cursor=at+9;literal(b'[')
            for index in range(count):
                if index:literal(b',')
                cursor=node(cursor)
            literal(b']')
            if cursor!=end:raise ValueError('Fixed array extent mismatch')
        elif tag==6:
            literal(b'"')
            if payload in variable:
                if size!=64 or variable[payload][0] not in (1,5,6):
                    raise ValueError('Unsupported dynamic string layout')
                events.append((1,payload,size));used.add(payload)
            else:
                text=body[payload:end]
                if any(c<32 or c>127 or c in (34,92) for c in text):
                    raise ValueError('Unsafe fixed JSON string')
                literal(text)
            literal(b'"')
        elif tag==3:
            if size!=8:raise ValueError('Fixed number extent mismatch')
            if payload in variable:
                if variable[payload][0] not in (2,3,4):raise ValueError('Unsupported dynamic integer')
                events.append((2,payload,8));used.add(payload)
            else:literal(str(struct.unpack_from('<Q',body,payload)[0]).encode('ascii'))
        elif tag in (1,2):
            if size:raise ValueError('Boolean payload is not empty')
            literal(b'true' if tag==2 else b'false')
        else:raise ValueError('Unsupported fixed record tag')
        return end
    if body[32:36]!=b'JVT1' or node(36)!=32+struct.unpack_from('<Q',body,8)[0]:
        raise ValueError('Fixed JSON record framing mismatch')
    if used!=set(variable):raise ValueError('Dynamic JSON field coverage mismatch')
    return events


def layout(repository):
    p=policy(repository);raw=bytearray(p['raw']);offsets=p['offsets']
    # 1=hash from actual private input; 2=u64 input; 3=byte input;
    # 4=u64 private scratch; 5=hash private scratch; 6=immutable policy.
    const=lambda n:(6,offsets['hashes']+32*n)
    digest=(5,120000);root_work=(5,120032);strongest=(4,120064);score=(4,120072)
    controls=[{'role':role,'artifact':(1,544+32*i),'correct':(2,688+8*i)}
              for i,role in enumerate(('current','best_single','mean_merge','pooled'))]
    record={'schema':'native-integer-model-evidence-record-v5','network':(1,64),'parameters':(1,96),
      'family':(1,128),'plan':const(3),'policy':const(0),'tasks':const(1),'contribution':(1,394),
      'candidate':(1,330),'parent':(1,298),'rows':p['tasks'],'candidate_correct':(2,672),
      'parent_correct':(2,680),'controls':controls,'strongest_correct':strongest,'score':score,
      'scope':'exact-public-retrospective-integer-dataset-only','prospective_accepted':False,
      'independent_accepted':False,'public_reward_eligible':False,'evolution_policy':const(2),
      'active_experts':(3,230),'fresh_dataset_activation':False}
    metadata={'digest':digest,'score':score,'source':(1,512),'root_work':root_work}
    contribution={'owner':(1,160),'artifact':(1,330),'artifact_bytes':7758,'components_root':(1,426),
      'family':(1,128),'parent':(1,266),'votes':{},'score':0,'status':'submitted','submitted_height':(2,32),
      'submission_round':(2,458),'evolution_profile':'linear-model-evolution-dev-v5',
      'factor_parent_artifact':(1,298),'function_update_id':(1,362),'active_experts':(3,230),
      'model_evidence_v5':metadata}
    quota={'schema':'native-model-source-budget-v5','source':(1,512),'round':(2,458),'intakes':1,'reserved_units':0}
    rows={};unsigned=None
    for name,fields in (('record_unsigned',record),('record',{**record,'digest':digest}),
                        ('contribution',contribution),('quota',quota)):
        body,dynamic=value(fields)
        if name=='record_unsigned':unsigned=(body,dynamic)
        position=len(raw);raw.extend(body)
        instructions=len(raw)
        for dest,kind,source in dynamic:raw.extend(struct.pack('<III',dest,kind,source))
        rows[name]={'offset':position,'bytes':len(body),'instructions':instructions,
                    'dynamic_count':len(dynamic),'wire_bytes':int.from_bytes(body[8:16],'little')}
    if rows['record']['bytes']>4096 or rows['contribution']['bytes']>4096 or rows['quota']['bytes']>2048:
        raise ValueError('Fixed private result spans exceed their proved layouts')
    if unsigned is None:raise ValueError('Unsigned record is missing')
    schedule=[];maximum=0
    for event in canonical_schedule(*unsigned):
        if event[0]==0:
            position=len(raw);fragment=event[1];raw.extend(fragment)
            schedule.append((0,position,len(fragment)));maximum+=len(fragment)
        else:
            schedule.append(event);maximum+=20 if event[0]==2 else event[2]
    schedule_at=len(raw)
    for row in schedule:raw.extend(struct.pack('<III',*row))
    if maximum>8192:raise ValueError('Fixed canonical JSON exceeds private output span')
    p.update(raw=bytes(raw),compressed=pack(bytes(raw)),templates=rows,
             canonical_schedule={'offset':schedule_at,'count':len(schedule),'maximum_bytes':maximum})
    if len(p['compressed'])>20000 or 24576+len(p['raw'])>81920:
        raise ValueError('Private immutable table extents overlap workspace')
    return p
