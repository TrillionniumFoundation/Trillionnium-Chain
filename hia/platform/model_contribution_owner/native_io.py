"""Serialize the complete View-only contribution command over the same owner."""
from __future__ import annotations
import struct
from hia.platform.execution_state.native_io import Session, OPCODES

FIELDS=('op','sequence','status','result','data_hex','live_objects')

def candidate_command(a: int, data: bytes, height: int, limits=(16,16,64), op=31) -> bytes:
    history, active, lifetime = limits
    raw = b'MCP00001' + struct.pack('<7Q',op,a,history,height,active,len(data),lifetime) + data
    return struct.pack('<Q',len(raw)) + raw


def model_command(op:int,a:int,data:bytes,*,b:int=0,arg:int=0,key:bytes=b'',reserved:int=0)->bytes:
    raw=b'MSP00001'+struct.pack('<7Q',op,a,b,arg,len(key),len(data),reserved)+key+data
    return struct.pack('<Q',len(raw))+raw


def execute(session:Session,steps:list[dict])->list[dict]:
    handles={};kinds={};observations=[]
    for step in steps:
        name=step['op'];a=handles.get(step.get('a'),0);b=handles.get(step.get('b'),0)
        data=bytes.fromhex(step.get('data_hex',''))
        if name in ('model.load','model.verify','model.admit','candidate.stage','evidence.stage','contribution.stage'):
            op={'model.load':28,'model.verify':29,'model.admit':30,'candidate.stage':31,'evidence.stage':32,'contribution.stage':33}[name]
            previous=session.commands[-1]['actual'] if session.commands else None
            raw = candidate_command(a,data,step.get('arg',0),step.get('limits',(16,16,64)),op) if op in (31,32,33) else model_command(op,a,data,arg=step.get('arg',0))
            result=session.request_raw(raw)
            if result['op']!=op:raise ValueError('Model operation echo differs')
            if previous is not None:
                if result['live_objects']!=previous['live_objects']:raise ValueError('Model query retained an object')
                view_query=kinds.get(a)=='view'
                if (op not in (30,31,32,33) and not view_query) or step.get('query_allocations')=='unchanged':
                    if result['live_blocks']!=previous['live_blocks']:raise ValueError('Model query retained an unowned allocation')
                elif result['live_blocks']<previous['live_blocks']:
                    raise ValueError('View query discarded an owned observation')
            if result['status'] and result['data_hex']:raise ValueError('Refusal published model bytes')
        else:
            result=session.request(OPCODES[name],a,b,step.get('arg',0),bytes.fromhex(step.get('key_hex','')),data)
            if result['status']==0:
                if name in ('state.new','state.clone','state.prefix','view.scan'):kinds[result['result']]='state'
                elif name=='view.new':kinds[result['result']]='view'
                elif name in ('patch.take','patch.clone'):kinds[result['result']]='patch'
                elif name in ('value.new','value.clone','state.get','state.put','state.remove','view.get'):
                    if result['result']:kinds[result['result']]='value'
                if name in ('state.drop','view.drop','patch.take','patch.apply','patch.drop','value.drop'):kinds.pop(a,None)
        if 'as' in step:handles[step['as']]=result['result']
        observation={key:result[key] for key in FIELDS}
        for key,value in step.get('expect',{'status':0}).items():
            if key=='result_nonzero':
                if bool(result['result'])!=value:raise AssertionError((step,observation))
            elif observation.get(key)!=value:raise AssertionError(({'op':name,'key':key,'expected':str(value)[:160]},observation))
        observations.append(observation)
    return observations
