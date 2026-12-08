"""Only serialize requests and observe the actual sealed private-owner process."""
from __future__ import annotations
import struct
from hia.platform.execution_state.native_io import Session, OPCODES

FIELDS=('op','sequence','status','result','data_hex','live_objects')

def model_command(op:int,a:int,data:bytes,*,b:int=0,arg:int=0,key:bytes=b'',reserved:int=0)->bytes:
    raw=b'MSP00001'+struct.pack('<7Q',op,a,b,arg,len(key),len(data),reserved)+key+data
    return struct.pack('<Q',len(raw))+raw


def execute(session:Session,steps:list[dict])->list[dict]:
    handles={};observations=[]
    for step in steps:
        name=step['op'];a=handles.get(step.get('a'),0);b=handles.get(step.get('b'),0)
        data=bytes.fromhex(step.get('data_hex',''))
        if name in ('model.load','model.verify'):
            op=28 if name=='model.load' else 29
            previous=session.commands[-1]['actual'] if session.commands else None
            result=session.request_raw(model_command(op,a,data))
            if result['op']!=op:raise ValueError('Model operation echo differs')
            if previous is not None:
                if result['live_objects']!=previous['live_objects'] or result['live_blocks']!=previous['live_blocks']:raise ValueError('Model query retained an object or allocation')
            if result['status'] and result['data_hex']:raise ValueError('Refusal published model bytes')
        else:
            result=session.request(OPCODES[name],a,b,step.get('arg',0),bytes.fromhex(step.get('key_hex','')),data)
        if 'as' in step:handles[step['as']]=result['result']
        observation={key:result[key] for key in FIELDS}
        for key,value in step.get('expect',{'status':0}).items():
            if key=='result_nonzero':
                if bool(result['result'])!=value:raise AssertionError((step,observation))
            elif observation.get(key)!=value:raise AssertionError(({'op':name,'key':key,'expected':str(value)[:160]},observation))
        observations.append(observation)
    return observations
