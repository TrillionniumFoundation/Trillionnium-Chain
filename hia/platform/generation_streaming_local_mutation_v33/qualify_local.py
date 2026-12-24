"""Observe a real V33 HIA local mutation; original Rust comparison is separate."""
from __future__ import annotations
import argparse
import ctypes
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import tempfile
import time
from hia.platform.generation_streaming_prepare_v32.fold_fixtures import (
    JOURNAL,NAMESPACE,configuration,events,h,identity,statement,u64)
from hia.platform.generation_streaming_prepare_v32.qualify_prepare import (
    MechanicalObserver,META,EVENTS,word,function)


def packet(kind, record, body, expected=None):
    fence=u64(0)+bytes(72) if expected is None else u64(1)+u64(expected[0])+expected[1]
    return b'GL33\1\0\0\0'+JOURNAL+configuration()+u64(kind)+record+fence+body


@dataclass(frozen=True)
class Argument:
    body: bytes
    original: dict


@dataclass(frozen=True)
class Case:
    name: str
    history: list[bytes]
    kind: int
    record: bytes
    argument: Argument
    error: int | None = None
    replay: bool = False
    fence_mode: str | None = None

    def request(self, expected=None):
        return packet(self.kind,self.record,self.argument.body,expected)

    def original_request(self):
        return {"name":self.name,"history_hex":[raw.hex() for raw in self.history],
                "method":{2:"bind_job",4:"fail",5:"cancel"}[self.kind],
                "record_hex":self.record.hex(),"argument":self.argument.original,
                "fence_mode":self.fence_mode}


def job(index=0, text='owned-job', changed=False, operation=None, request=None):
    raw=text.encode()
    namespace=h('changed') if changed else h('namespace')
    operation=h(f'operation-{index}') if operation is None else operation
    request=h(f'request-{index}') if request is None else request
    return Argument(namespace+operation+request+u64(len(raw))+raw[:512],
        {"provider_namespace":namespace.hex(),"operation":operation.hex(),
         "request_digest":request.hex(),"job_id":text})


def failure(kind=1, consumed=None, evidence=None):
    evidence=h('failure') if evidence is None else evidence
    raw=bytes([kind])+evidence
    raw+=b'\0' if consumed is None else b'\1'+b''.join(u64(n) for n in consumed)
    return Argument(raw,{"kind":kind,"evidence_digest":evidence.hex(),
                         "consumed":None if consumed is None else list(consumed)})


def append(connection, payload):
    count, prior=connection.execute('SELECT sequence,root FROM native_generation_meta_v2').fetchone()
    count+=1
    root=hashlib.sha256(NAMESPACE+JOURNAL+prior+u64(count)+u64(len(payload))+payload).digest()
    connection.execute('INSERT INTO native_generation_events_v2 VALUES(?,?,?)',(count,payload,root))
    connection.execute('UPDATE native_generation_meta_v2 SET sequence=?,root=?',(count,root))


def database(path, payloads):
    c=sqlite3.connect(str(path),isolation_level=None)
    c.execute(META);c.execute(EVENTS)
    c.execute('PRAGMA application_id=1347307314');c.execute('PRAGMA user_version=2')
    c.execute('INSERT INTO native_generation_meta_v2 VALUES(1,?,?,0,?)',(configuration(),JOURNAL,bytes(32)))
    c.execute('BEGIN IMMEDIATE')
    for payload in payloads:append(c,payload)
    c.execute('COMMIT')
    return c


class LocalObserver(MechanicalObserver):
    def __init__(self,connection,mutation_image,fold_image,*,mutation_entry='f0'):
        if mutation_entry not in ('f0','trnm_g33_mutate_step'):
            raise ValueError('Unadmitted local-mutation entry')
        self.connection=connection
        self.prepare_lib=ctypes.CDLL(str(Path(mutation_image).resolve(strict=True)))
        self.prepare=getattr(self.prepare_lib,mutation_entry)
        self.prepare.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3
        self.prepare.restype=ctypes.c_uint64
        self.fold_lib,self.fold=function(fold_image)
        self.prepare_sha=hashlib.sha256(Path(mutation_image).read_bytes()).hexdigest()
        self.fold_sha=hashlib.sha256(Path(fold_image).read_bytes()).hexdigest()
        self.coordinate=(ctypes.c_ubyte*1048576)()
        self.state=(ctypes.c_ubyte*1048576)()
        self.banks=[(ctypes.c_ubyte*1048576)() for _ in range(46)]
        self.slots={};self.column=b'';self.observation=None
        self.owner_calls=[];self.actions={};self.commands=[];self.native_calls=0
        self.closed=False;self.expired=False;self.fault=None;self.committed=None
        self.codec_errors=[]

    def run_local(self, request):
        ctypes.memset(self.coordinate,0,len(self.coordinate))
        ctypes.memset(self.state,0,len(self.state))
        for bank in self.banks:ctypes.memset(bank,0,len(bank))
        self.owner_calls.clear();self.commands.clear();self.actions.clear();self.committed=None
        if self.slots or self.connection.in_transaction:
            raise ValueError('Previous call did not release its transaction/statements')
        response=request;just_committed=False
        for _ in range(5000000):
            code=self.call(self.prepare,response,self.coordinate,self.state)
            if code in (0,1):
                if self.connection.in_transaction or self.slots:
                    raise ValueError('V33 finished with a live transaction/statement')
                return code,bytes(self.coordinate[4096:4168] if code==0 else self.coordinate[4200:4264])
            if code!=198:
                raise ValueError(f'V33 protocol failed: {code}; pc={word(self.coordinate)} diagnostic={word(self.coordinate,64)}')
            op,n=word(self.coordinate,8),word(self.coordinate,16)
            raw=bytes(self.coordinate[8192:8192+n]);self.actions[op]=self.actions.get(op,0)+1
            prior_commit=just_committed;just_committed=False
            if 1<=op<=13:
                response=self.io(op,raw)
                if op==7 and raw==b'COMMIT' and response==u64(0):just_committed=True
            elif op==32:
                status=self.call(self.fold,raw,self.state,self.banks[0])
                if status==198:
                    index=word(self.state,456)
                    if index>=len(self.banks):raise ValueError('V33 fold bank is absent')
                    status=self.call(self.fold,u64(3),self.state,self.banks[index])
                response=u64(status)
            elif op==33:
                if not prior_commit or self.committed is not None or len(raw)!=40:
                    raise ValueError('V33 commit observation did not follow its real COMMIT')
                self.committed=raw;response=u64(0)
            elif op==34:
                if len(raw)!=24:raise ValueError('Malformed V33 private-bank read')
                index,offset,count=(word(raw,at) for at in (0,8,16))
                if index>=len(self.banks) or count>1048576-8 or offset+count>1048576:
                    raise ValueError('V33 private-bank read exceeds its allocation')
                response=u64(0)+bytes(self.banks[index][offset:offset+count])
            else:
                raise ValueError(f'V33 local mutation requested a forbidden operation: {op}')
        raise ValueError('V33 local mutation exceeded the testing observation guard')


def cases():
    base=list(events(0,True));record=identity(statement(0))
    failed=b'\4'+record+failure().body
    cancelled=b'\5'+record+h('first-cancel')
    def row(name,history,kind,body,error=None,replay=False,unknown=False,selected=0,fence_mode=None):
        argument=Argument(body,{"reason":body.hex()}) if kind==5 else body
        chosen=bytes(32) if unknown else identity(statement(selected))
        return Case(name,list(history),kind,chosen,argument,error,replay,fence_mode)
    yield row('job_append',base[:2],2,job())
    yield row('job_without_intent',base[:1],2,job(),12)
    yield row('job_identity_before_intent',base[:1],2,job(changed=True),35)
    yield row('job_replay',base[:3],2,job(),replay=True)
    yield row('job_replay_changed_identity',base[:3],2,job(changed=True),12)
    yield row('job_operation_before_intent',base[:1],2,job(operation=h('changed-operation')),35)
    yield row('job_request_before_intent',base[:1],2,job(request=h('changed-request')),35)
    yield row('job_replay_changed_operation',base[:3],2,job(operation=h('changed-operation')),12)
    yield row('job_replay_changed_request',base[:3],2,job(request=h('changed-request')),12)
    yield row('job_replay_changed_text',base[:3],2,job(text='different'),12)
    yield row('job_replay_empty',base[:3],2,job(text=''),12)
    yield row('job_replay_long',base[:3],2,job(text='x'*1048577),12)
    for text_value,label in (('','empty'),('a\0b','nul'),('x\u0080','control'),('x'*513,'513'),
                             ('\u20ac'*171,'truncated_utf8_prefix'),('x'*1048577,'over_1mib')):
        yield row('job_'+label,base[:2],2,job(text=text_value),35)
    for text_value,label in (('x'*512,'512'),('\u20ac'*170+'ab','unicode512')):
        yield row('job_'+label,base[:2],2,job(text=text_value))
    yield row('unknown_before_bad_job',[],2,job(text='x'*1048577),51,unknown=True)
    yield row('job_after_failure_cancel',base[:2]+[failed,cancelled],2,job())
    yield row('failure_append',base[:2],4,failure())
    yield row('failure_without_intent',base[:1],4,failure(),50)
    yield row('failure_terminal_before_unknown',base[:1],4,failure(2,(0,0,0,0)),50)
    yield row('failure_unknown_measured',base[:2],4,failure(2,(0,0,0,0)),52)
    yield row('failure_verified_before_unknown',base[:4],4,failure(2,(0,0,0,0)),50)
    yield row('failure_unknown_unmeasured',base[:2],4,failure(2))
    yield row('failure_after_cancel',base[:2]+[cancelled],4,failure())
    yield row('failure_replay',base[:2]+[failed],4,failure(),replay=True)
    yield row('failure_replay_changed_kind',base[:2]+[failed],4,failure(3),9)
    yield row('failure_replay_changed_option',base[:2]+[failed],4,failure(1,(0,0,0,0)),9)
    yield row('failure_replay_changed_evidence',base[:2]+[failed],4,failure(evidence=h('other-failure')),9)
    measured=failure(1,(1,2,3,4))
    measured_history=base[:2]+[b'\4'+record+measured.body]
    yield row('failure_measured_replay',measured_history,4,measured,replay=True)
    for index in range(4):
        changed=[1,2,3,4];changed[index]+=1
        yield row(f'failure_replay_changed_resource_{index}',measured_history,4,failure(1,changed),9)
    yield row('failure_measured_replay_missing_option',measured_history,4,failure(),9)
    yield row('failure_invalid_proof_zero_evidence',base[:2],4,failure(0,evidence=bytes(32)))
    yield row('failure_overrun_not_clipped',base[:2],4,failure(3,(2**64-1,10001,10001,10001),bytes(32)))
    yield row('unknown_before_failure',[],4,failure(2,(0,0,0,0)),51,unknown=True)
    yield row('cancel_without_intent',base[:1],5,bytes(32))
    yield row('cancel_after_failure',base[:2]+[failed],5,h('new-cancel'))
    yield row('cancel_after_verified',base[:4],5,h('new-cancel'))
    yield row('cancel_after_settlement',base,5,h('new-cancel'),2)
    yield row('cancel_replay_changed_reason',base[:1]+[cancelled],5,h('different'),replay=True)
    yield row('cancel_replay_zero_reason',base[:1]+[cancelled],5,bytes(32),replay=True)
    yield row('unknown_before_cancel',[],5,bytes(32),51,unknown=True)
    yield row('job_current_fence',base[:2],2,job(),fence_mode='current')
    yield row('job_replay_current_fence',base[:3],2,job(),replay=True,fence_mode='current')
    yield row('job_stale_fence_before_identity',base[:2],2,job(changed=True),38,fence_mode='wrong-root')
    yield row('failure_current_fence',base[:2],4,failure(),fence_mode='current')
    yield row('cancel_replay_current_fence',base[:1]+[cancelled],5,bytes(32),replay=True,fence_mode='current')
    yield row('cancel_stale_fence_before_unknown',[],5,bytes(32),38,unknown=True,fence_mode='wrong-root')
    second_bank=[next(events(index)) for index in range(181)]
    second_bank.append(list(events(180,True))[1])
    yield row('job_second_record_bank',second_bank,2,job(180),selected=180)
    yield row('failure_second_record_bank',second_bank,4,failure(),selected=180)
    yield row('cancel_second_record_bank',second_bank,5,h('second-bank-reason'),selected=180)


def expected_fence(case, head):
    if case.fence_mode is None:
        return None
    if case.fence_mode not in ('current','wrong-root'):
        raise ValueError('Unknown fixture recovery-fence selection')
    encoded=configuration()
    context=hashlib.sha512(b'TRNM/M12/full-generation-recovery/context/v3\0'
        +len(encoded).to_bytes(8,'big')+encoded+JOURNAL).digest()
    sequence=head[0]+1
    root=hashlib.sha512(b'TRNM/M12/full-generation-recovery/checkpoint/v3\0'
        +context+sequence.to_bytes(8,'big')+head[1]).digest()
    if case.fence_mode=='wrong-root':
        root=bytes([root[0]^1])+root[1:]
    return sequence,root


def observe(mutation_image,fold_image,mutation_entry='f0'):
    began=time.monotonic_ns();observations=[];total_calls=0
    with tempfile.TemporaryDirectory(prefix='trnm-v33-local-') as folder:
        for index,case in enumerate(cases()):
            name,history,error,replay=case.name,case.history,case.error,case.replay
            connection=database(Path(folder)/f'{index}.sqlite',history)
            before=connection.execute('SELECT sequence,root FROM native_generation_meta_v2').fetchone()
            request=case.request(expected_fence(case,before))
            observer=LocalObserver(connection,mutation_image,fold_image,mutation_entry=mutation_entry)
            code,result=observer.run_local(request)
            after=connection.execute('SELECT sequence,root FROM native_generation_meta_v2').fetchone()
            if error is not None:
                if (code,*struct.unpack_from('<II',result,8))!=(1,1,error):
                    raise ValueError(f'{name}: expected Invalid {error}, got {code} {result.hex()}')
                if after!=before or observer.committed is not None:
                    raise ValueError(f'{name}: rejected mutation changed its physical journal')
            else:
                if code or result[:32]!=request[148:180]:
                    raise ValueError(f'{name}: successful result changed its selected record')
                if word(result,32)!=before[0]+int(not replay):
                    raise ValueError(f'{name}: original append/replay count differs')
                if result[32:]!=u64(after[0])+after[1] or observer.committed!=result[32:]:
                    raise ValueError(f'{name}: invocation head differs from its physical COMMIT')
                if replay and after!=before:
                    raise ValueError(f'{name}: replay rewrote history')
                if observer.commands!=['BEGIN IMMEDIATE','COMMIT','BEGIN DEFERRED','COMMIT']:
                    raise ValueError(f'{name}: skipped an original transaction/readback phase')
            if observer.owner_calls:raise ValueError('Local mutation made an owner callback')
            observations.append({'name':name,'result':'Invalid' if error is not None else 'Replay' if replay else 'Append','code':error})
            total_calls+=observer.native_calls
            connection.close()
    return {'schema':'trnm.generation-streaming-local-mutation-v33.observation.v1',
            'status':'NATIVE_LOCAL_MUTATION_OBSERVED','cases':observations,'native_calls':total_calls,
            'mutation_sha256':observer.prepare_sha,'fold_sha256':observer.fold_sha,
            'mutation_entry':mutation_entry,'static_entry_observed':mutation_entry=='trnm_g33_mutate_step',
            'elapsed_ns':time.monotonic_ns()-began,'original_rust_compared':False,
            'public_node_qualified':False,'production_activation':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mutation-image',type=Path,required=True)
    parser.add_argument('--fold-image',type=Path,required=True)
    parser.add_argument('--mutation-entry',choices=('f0','trnm_g33_mutate_step'),default='f0')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();result=observe(args.mutation_image,args.fold_image,args.mutation_entry)
    args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({key:value for key,value in result.items() if key!='cases'},sort_keys=True))


if __name__=='__main__':main()
