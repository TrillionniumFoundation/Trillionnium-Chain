"""Actual original/native Normal apply and retained-intent private ownership."""
from __future__ import annotations
import argparse,hashlib,itertools,json,os,re,struct,tempfile,time,traceback
from pathlib import Path
from .build import Build,compose,digest,identity
from .original import Original
from .physical import TracedSession,carrier_exact
from .qualify import Compare,ML_PREFIX,SLH_PREFIX,ROSTER_PREFIX,framed,key_id,need,records,save,signatures,words
from .qualify_state import canonical
from .verify import compare_streams

def be64(value):return struct.pack('>Q',value)
def blob(raw):return struct.pack('>I',len(raw))+raw
def state_digest(domain,raw):return hashlib.sha512(be64(len(domain))+domain+be64(len(raw))+raw).digest()

def intent_bytes(index,*,maximum=False):
    bundle=bytes((i*29+index+1)&255 for i in range(8192)) if maximum else b'b'+be64(index)
    contract=bytes((i*17+index+3)&255 for i in range(8192)) if maximum else b'c'+be64(index)
    return (b'TRNM/RootRecovery/ReleaseIntent/v3\0'+bytes([1+index%3])+blob(bundle)+blob(contract)
        +hashlib.sha512(b'actual-artifact-'+be64(index)).digest()+be64(67108864 if maximum else index+1)
        +hashlib.sha256(b'actual-release-attempt-'+be64(index)).digest())

class StateBytes:
    """Independent canonical encoding used only to check actual output."""
    def __init__(self,wire,scope,now=90,expiry=1000):
        self.wire,self.scope,self.now,self.expiry=wire,scope,now,expiry
        self.sequence=0;self.nonces=[];self.entries={}
        self.policy=b'TRNM/RootRecovery/Policy/v3\0'+be64(expiry)+blob(wire)
        self.policy_id=state_digest(b'TRNM/RootRecovery/PolicyCommitment/v3\0',self.policy)
    def encode(self):
        return (b'TRNM/RootRecovery/State/v3\0'+self.scope+be64(1)+be64(self.sequence)+be64(self.now)
            +blob(self.policy)+struct.pack('>I',len(self.nonces))+b''.join(sorted(self.nonces))+bytes(4)
            +struct.pack('>I',len(self.entries))+b''.join(key+self.entries[key] for key in sorted(self.entries)))
    def checkpoint(self):return state_digest(b'TRNM/RootRecovery/Checkpoint/v3\0',self.encode())
    def statement(self,index,intent,*,nonce=None,valid_from=100,expires=500):
        nonce=hashlib.sha256(b'root-normal-nonce-'+be64(index)).digest() if nonce is None else nonce
        return (b'TRNM/RootRecovery/Statement/UnixSeconds/v3\0'+self.scope+be64(1)+be64(self.sequence+1)
            +self.checkpoint()+nonce+be64(valid_from)+be64(expires)+b'\x01'+blob(intent))
    def retain(self,statement,intent,approvers,now):
        operation=hashlib.sha512(framed(b'TRNM/RootV3/Operation/v3\0',[statement])).digest()
        self.entries[operation]=be64(1)+self.policy_id+statement[219:235]+blob(intent)+b''.join(sorted(approvers))
        self.sequence+=1;self.now=now;self.nonces.append(statement[187:219])
        return operation

def message(statement):return framed(b'TRNM/RootV3/Approval/v3\0',[statement])
def replace(raw,at,value):return raw[:at]+value+raw[at+len(value):]

def insertion_statement(model,index,intent):
    if index>=4:return model.statement(index,intent)
    prefix,low,high=((128,112,144),(64,32,64),(192,192,224),(96,96,112))[index]
    for counter in range(4096):
        nonce=bytes([prefix])+hashlib.sha256(b'normal-insertion-'+be64(index)+be64(counter)).digest()[1:]
        statement=model.statement(index,intent,nonce=nonce,expires=2000 if index==1 else 500)
        operation=hashlib.sha512(framed(b'TRNM/RootV3/Operation/v3\0',[statement])).digest()
        if low<=operation[0]<high:return statement
    raise AssertionError('Bounded public statement search did not find insertion coverage')

def complete_snapshot(pair,name,state,model):
    raw=model.encode();checkpoint=model.checkpoint()
    for offset in range(0,len(raw),65536):
        count=min(65536,len(raw)-offset)
        result=pair.call(name+'-'+str(offset),18,a=state,b=count,arg=offset,status=0,
                         expected=checkpoint+raw[offset:offset+count])
        need(result['result']==len(raw),'Complete private state length differs')

def normal_cases(elf,original,output):
    output.mkdir(mode=0o700);pair=Compare(elf,original,output/'comparison',seconds=3600)
    openssl=Path(original.env['TRNM_PQ_OPENSSL']);counter=0;successful=0;first_fixture=None
    operation_positions=set();nonce_positions=set()
    try:
        with tempfile.TemporaryDirectory(prefix='original-normal-private-',dir=output) as directory:
            private=Path(directory);keys={};public=[]
            for tag,algorithm,prefix,size in ((1,'ML-DSA-87',ML_PREFIX,2614),(2,'SLH-DSA-SHA2-256s',SLH_PREFIX,82)):
                for index in range(3):
                    label=str(tag)+'-'+str(index);path=private/(label+'.der')
                    original.run('normal-keygen-'+label,[openssl,'genpkey','-provider','default','-algorithm',algorithm,
                        '-outform','DER','-out',path],timeout=60);path.chmod(0o600)
                    der=original.run('normal-public-'+label,[openssl,'pkey','-provider','default','-in',path,
                        '-inform','DER','-pubout','-outform','DER'],timeout=60)
                    need(len(der)==size and der.startswith(prefix),'Generated public key is not canonical')
                    keys[key_id(tag,der)]=path;public.append((tag,der))
            public.sort(key=lambda row:(row[0],key_id(*row)));ids=[key_id(*row) for row in public]
            wire=ROSTER_PREFIX+records(public)
            save(output/'public-keys.json',{'wire_hex':wire.hex(),'key_ids_hex':[key.hex() for key in ids],
                                           'private_keys_retained':False})
            def sign(statement,selected):
                nonlocal counter
                rows=[]
                for signer in selected:
                    counter+=1
                    signature=original.run('normal-signature-'+str(counter).zfill(4),
                        [original.executable,'--sign',keys[signer]],input=message(statement),timeout=60)
                    need(len(signature) in (4627,29792),'Original signer returned unexpected signature width')
                    rows.append((signer,signature))
                return rows
            roster=pair.call('actual-roster',1,data=wire,status=0)['result']
            model=StateBytes(wire,bytes(range(1,65)))
            state=pair.call('actual-state-bootstrap',17,a=roster,arg=model.now,key=model.scope,
                            data=words(model.expiry),status=0)['result']
            empty_clone=pair.call('clone-before-any-apply',19,a=state,status=0)['result']
            complete_snapshot(pair,'initial-complete-state',state,model)
            need(canonical(model.scope,model.now,model.expiry,wire)==(model.checkpoint(),model.encode()),
                 'Independent canonical bootstrap models differ')
            first_intent=intent_bytes(0,maximum=True);first_statement=insertion_statement(model,0,first_intent)
            selected=[ids[i] for i in (0,1,3,4)];good=sign(first_statement,selected)
            first_fixture={'wire':wire,'scope':model.scope,'bootstrap_now':model.now,'expiry':model.expiry,
                'statement':first_statement,'intent':first_intent,'rows':good,'before':model.encode(),
                'checkpoint':model.checkpoint(),'now':100}
            def failure(name,statement,rows,status,*,now=100,maximum=16,cancel=False,
                        spent=False,owner=state,current=model,supplied=None):
                budget=pair.budget(name+'-budget',maximum)
                if cancel:pair.call(name+'-cancel',9,a=budget,status=0)
                payload=signatures(rows) if supplied is None else supplied;key=message(statement)
                pair.call(name,22,a=owner,b=budget,arg=now,key=key,data=payload,status=status)
                charged=len(key)+8152+sum(64+len(signature) for _,signature in rows) if spent else 0
                pair.call(name+'-retained-charges',8,a=budget,status=0,expected=words(4 if spent else 0,charged))
                complete_snapshot(pair,name+'-unchanged-complete-state',owner,current)
                pair.call(name+'-drop-budget',11,a=budget,status=0)
            pair.call('missing-intent-precedes-expired-time',21,a=state,arg=(1<<64)-1,key=bytes(64),status=108)
            for label,arguments,code in (
                ('unknown-state',dict(a=999999,key=bytes(64)),65),('roster-kind',dict(a=roster,key=bytes(64)),68),
                ('short-operation',dict(a=state,key=bytes(63)),64),
                ('extra-data',dict(a=state,key=bytes(64),data=b'x'),64),
                ('unused-second-handle',dict(a=state,b=roster,key=bytes(64)),64)):
                pair.call('query-'+label,21,status=code,**arguments)
            for label,statement,code in (
                ('zero-scope',replace(first_statement,43,bytes(64)),103),
                ('zero-generation',replace(first_statement,107,bytes(8)),103),
                ('zero-sequence',replace(first_statement,115,bytes(8)),103),
                ('zero-predecessor',replace(first_statement,123,bytes(64)),103),
                ('zero-nonce',replace(first_statement,187,bytes(32)),103),
                ('invalid-time-range',replace(first_statement,219,be64(500)),103),
                ('scope-context',replace(first_statement,43,b'x'*64),103),
                ('generation-context',replace(first_statement,107,be64(2)),103),
                ('sequence-context',replace(first_statement,115,be64(2)),103),
                ('predecessor-context',replace(first_statement,123,b'x'*64),103),
                ('statement-domain',b'X'+first_statement[1:],101),
                ('trailing-statement',first_statement+b'x',101),
                ('intent-domain',replace(first_statement,240,b'X'),101),
                ('intent-kind',replace(first_statement,275,b'\x00'),101),
                ('bundle-capacity',replace(first_statement,276,struct.pack('>I',8193)),107),
                ('unsupported-action',replace(first_statement,235,b'\x02'),69),
                ('unknown-action',replace(first_statement,235,b'\x00'),101)):
                failure(label,statement,good,code)
            for length in (0,1,42,43,106,107,114,115,122,123,186,187,218,219,226,227,234,235,236,237,239,240,275,276,279,280):
                failure('truncated-original-statement-'+str(length),first_statement[:length],good,101)
            failure('oversized-original-statement',first_statement+bytes(32769-len(first_statement)),good,101)
            for label,now in (('before-time-floor',89),('before-valid-from',99),('exclusive-intent-expiry',500),('exclusive-policy-expiry',1000)):
                failure(label,first_statement,good,104,now=now)
            failure('cancel-before-signature-shape',first_statement,[(good[0][0],b'')]+good[1:],211,cancel=True)
            failure('cancel-before-context',replace(first_statement,43,b'x'*64),good,211,cancel=True)
            failure('cancel-after-statement-decode',b'X'+first_statement[1:],good,101,cancel=True)
            failure('short-signature-record',first_statement,good,64,supplied=signatures(good)[:-1])
            failure('trailing-signature-record',first_statement,good,64,supplied=signatures(good)+b'x')
            failure('duplicate-signers',first_statement,[good[0],good[0],*good[2:]],101)
            failure('zero-signer',first_statement,[(bytes(64),good[0][1]),*good[1:]],101)
            failure('invalid-envelope-signature-length',first_statement,[(good[0][0],good[0][1][:-1]),*good[1:]],101)
            failure('unknown-nonzero-signer',first_statement,[(b'x'*64,good[0][1]),*good[1:]],208,spent=True)
            failure('valid-envelope-wrong-suite-length',first_statement,[(good[0][0],bytes(29792)),*good[1:]],209,spent=True)
            failure('attempt-bound-keeps-charge',first_statement,good,211,maximum=3,spent=True)
            for index in range(4):
                bad=list(good);signer,signature=bad[index]
                bad[index]=(signer,replace(signature,len(signature)//2,bytes([signature[len(signature)//2]^1])))
                failure('actual-rejected-signature-'+str(index),first_statement,bad,210,spent=True)
            pair.call('drop-original-roster-before-apply',5,a=roster,status=0)
            quorum_pairs=list(itertools.product(itertools.combinations(ids[:3],2),itertools.combinations(ids[3:],2)))
            first_operation=None;retained_clone=None;clone_model_bytes=None
            for index in range(128):
                intent=first_intent if index==0 else intent_bytes(index,maximum=True)
                statement=first_statement if index==0 else insertion_statement(model,index,intent)
                selected=[*quorum_pairs[index%len(quorum_pairs)][0],*quorum_pairs[index%len(quorum_pairs)][1]]
                rows=good if index==0 else sign(statement,selected);now=100+index
                operation=hashlib.sha512(framed(b'TRNM/RootV3/Operation/v3\0',[statement])).digest()
                ordered=sorted(model.entries)
                if ordered:operation_positions.add('first' if operation<ordered[0] else 'last' if operation>ordered[-1] else 'middle')
                ordered_nonces=sorted(model.nonces)
                if ordered_nonces:
                    nonce=statement[187:219]
                    nonce_positions.add('first' if nonce<ordered_nonces[0] else 'last' if nonce>ordered_nonces[-1] else 'middle')
                budget=pair.budget('normal-'+str(index)+'-exact-budget',4)
                pair.call('actual-normal-apply-'+str(index),22,a=state,b=budget,arg=now,key=message(statement),
                          data=signatures(list(reversed(rows))),status=0,expected=operation)
                charged=len(message(statement))+8152+sum(64+len(signature) for _,signature in rows)
                pair.call('normal-'+str(index)+'-actual-charges',8,a=budget,status=0,expected=words(4,charged))
                need(model.retain(statement,intent,[signer for signer,_ in rows],now)==operation,'Independent operation identity differs')
                successful+=1
                if index in (0,1,2,63,127):complete_snapshot(pair,'normal-'+str(index)+'-complete-state',state,model)
                else:pair.call('normal-'+str(index)+'-full-checkpoint',18,a=state,status=0,expected=model.checkpoint())
                pair.call('normal-'+str(index)+'-current-intent',21,a=state,arg=now,key=operation,status=0,expected=intent)
                if first_operation is None:
                    first_operation=operation
                    pair.call('cloned-empty-state-is-independent',21,a=empty_clone,arg=now,key=operation,status=108)
                    retained_clone=pair.call('clone-after-real-apply',19,a=state,status=0)['result']
                    clone_model_bytes=(model.checkpoint(),model.encode())
                    pair.call('retained-intent-exclusive-expiry',21,a=state,arg=500,key=operation,status=104)
                    pair.call('retained-intent-last-valid-second',21,a=state,arg=499,key=operation,status=0,expected=intent)
                    pair.call('retained-intent-policy-expiry',21,a=state,arg=1000,key=operation,status=104)
                    nonce_statement=model.statement(999,intent,nonce=statement[187:219])
                    failure('nonce-replay-before-crypto',nonce_statement,rows,105,now=now)
                    failure('advanced-floor-before-crypto',model.statement(1001,intent),rows,104,now=99)
                elif index==1:
                    pair.call('earlier-valid-time-is-now-below-floor',21,a=state,arg=100,key=first_operation,status=104)
                    pair.call('policy-last-valid-second-before-longer-intent-expiry',21,a=state,arg=999,key=operation,status=0,expected=intent)
                    pair.call('policy-exclusive-expiry-before-longer-intent-expiry',21,a=state,arg=1000,key=operation,status=104)
                pair.call('drop-used-budget-'+str(index),11,a=budget,status=0)
            need(len(model.encode())==2181251,'All 128 maximum intents must produce the exact reachable maximum state')
            pair.call('snapshot-one-below-maximum',18,a=state,b=65535,status=0,expected=model.checkpoint()+model.encode()[:65535])
            pair.call('snapshot-one-above-maximum-refuses',18,a=state,b=65537,status=64)
            pair.call('snapshot-final-byte-window',18,a=state,b=1,arg=len(model.encode())-1,status=0,expected=model.checkpoint()+model.encode()[-1:])
            maximum_clone=pair.call('clone-complete-maximum-state',19,a=state,status=0)['result']
            capacity_statement=model.statement(129,intent_bytes(129))
            failure('full-128-operation-capacity',capacity_statement,good,107,now=228)
            failure('nonce-precedes-full-capacity',model.statement(130,intent_bytes(130),nonce=model.nonces[0]),good,105,now=228)
            failure('expiry-precedes-full-capacity',capacity_statement,good,104,now=1000)
            pair.call('retained-first-intent-after-128-real-applies',21,a=state,arg=227,key=first_operation,status=0,expected=first_intent)
            checkpoint,raw=clone_model_bytes
            pair.call('clone-retains-exact-earlier-state',18,a=retained_clone,b=len(raw),status=0,expected=checkpoint+raw)
            pair.call('clone-retains-own-time-floor',21,a=retained_clone,arg=100,key=first_operation,status=0,expected=first_intent)
            pair.call('drop-mutated-original',20,a=state,status=0)
            complete_snapshot(pair,'maximum-clone-after-original-drop',maximum_clone,model)
            pair.call('dropped-state-cannot-query',21,a=state,arg=227,key=first_operation,status=65)
            pair.call('clone-survives-original-drop',21,a=retained_clone,arg=100,key=first_operation,status=0,expected=first_intent)
            pair.call('normal-complete-terminal-erasure',26,status=0)
    finally:receipt=pair.finish()
    need(successful==128,'Missing actual successful Normal transitions')
    need(operation_positions==nonce_positions=={'first','middle','last'},'Sorted insertion corpus did not exercise all insertion positions')
    need(receipt['all_equal'] and not receipt['cleanup_errors'],'Incomplete actual Normal differential')
    return {'comparison':receipt,'successful_original_native_applies':successful,'actual_original_signatures':counter,
        'operation_insertion_positions':sorted(operation_positions),'nonce_insertion_positions':sorted(nonce_positions),
        'full_state_bytes':len(model.encode()),'maximum_payload_intents':successful,
        'complete_state_snapshot_windows':(len(model.encode())+65535)//65536},first_fixture

def final_checkpoint_controls(elf,fixture,output):
    """The required real final-syscall delay is a separate native physical test."""
    output.mkdir(mode=0o700);controls=[]
    for name,injection in (('actual-normal-commit',None),
                           ('actual-final-checkpoint-deadline','clock_gettime:delay_enter=11000ms:when=12')):
        child=TracedSession(elf,output/name,injection=injection)
        try:
            roster=child.request(1,data=fixture['wire']);need(roster['status']==0,'Traced roster admission failed')
            state=child.request(17,a=roster['result'],arg=fixture['bootstrap_now'],key=fixture['scope'],data=words(fixture['expiry']))
            need(state['status']==0,'Traced state bootstrap failed')
            budget=child.request(7,arg=4,data=words(time.monotonic_ns()+10_000_000_000))
            need(budget['status']==0,'Traced budget construction failed')
            before=child.request(18,a=state['result'],b=len(fixture['before']))
            need(bytes.fromhex(before['data_hex'])==fixture['checkpoint']+fixture['before'],'Traced initial canonical bytes differ')
            answer=child.request(22,a=state['result'],b=budget['result'],arg=fixture['now'],
                                 key=message(fixture['statement']),data=signatures(fixture['rows']))
            need(answer['status']==(0 if injection is None else 211),'Final native checkpoint outcome differs')
            charged=len(message(fixture['statement']))+8152+sum(64+len(sig) for _,sig in fixture['rows'])
            counters=child.request(8,a=budget['result'])
            need(bytes.fromhex(counters['data_hex'])==words(4,charged),'Final failure refunded real crypto charges')
            if injection:
                after=child.request(18,a=state['result'],b=len(fixture['before']))
                need(after['result']==before['result'] and after['data_hex']==before['data_hex'],'Final refusal changed canonical state')
                need(after['live_blocks']==before['live_blocks'],'Unpublished candidate allocation leaked')
                need(answer['result']==0 and answer['data_hex']=='','Final refusal published authorization')
            else:
                need(answer['data_hex']==hashlib.sha512(framed(b'TRNM/RootV3/Operation/v3\0',[fixture['statement']])).hexdigest(),
                     'Traced success operation differs')
            need(child.request(26)['status']==0,'Traced state owner did not close')
        finally:receipt=child.finish(allow_failure=not child.closed)
        need(receipt['exit_code']==0 and receipt['clean_close'] and receipt['cleanup'] is None,'Traced state owner did not terminate naturally')
        trace=(child.output/'syscalls.raw').read_bytes()
        clocks=len(re.findall(rb'clock_gettime\(CLOCK_MONOTONIC,',trace))
        arithmetic=len(re.findall(rb'mprotect\(0x[0-9a-f]+, 65536, PROT_READ\)\s*=\s*0',trace))
        need(clocks==12 and arithmetic==4,'Apply did not reach all four verifications and final checkpoint')
        need((b'DELAYED' in trace)==bool(injection),'Required actual final syscall delay differs')
        controls.append({'name':name,'status':'PASS','process':receipt,
            'syscalls':{'path':name+'/syscalls.raw',**identity(trace)},'actual_monotonic_calls':clocks,
            'actual_readonly_arithmetic_frames':arithmetic,'unpublished_candidate_erased':bool(injection),
            'caller_crypto_or_clock_injection':False})
    save(output/'report.json',controls);return controls

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    output=args.output.absolute();output.mkdir(mode=0o700);started=time.monotonic_ns()
    report={'schema':'trnm.hia.root-v3-normal-apply.v1','status':'RUNNING','failure':None,
        'semantic_status':'NOT_RUN','physical_control_status':'REQUIRED_NOT_RUN',
        'normal_apply_only':True,'other_root_actions_exercised':False,
        'caller_supplied_state_or_crypto_result':False,'trusted_current_root_authority':False,
        'production_activation':False,'explicit_original_unix_time_argument':True}
    def write():save(output/'report.json',report)
    write()
    try:
        builder=Build(output/'native-build');report['native_build']=builder.build()
        report['mechanical_carrier']=carrier_exact(builder,output/'carrier-comparison');write()
        original=Original(output/'original-build',os.environ);original.build()
        initial=dict(sorted({**builder.inputs,**original.inputs}.items()))
        report.update(source_inputs=initial,source_set_sha256=digest(initial),original_build=original.report);write()
        try:
            report['normal'],fixture=normal_cases(builder.executable,original,output/'normal');write()
            report['independent_stream_readback']=compare_streams(output/'normal/comparison',report['normal']['comparison'],
                builder.report['executable'],{key:original.report['executable'][key] for key in ('bytes','sha256')})
            report['semantic_status']='PASS'
            original.report.update(status='BUILT_AND_ACTUALLY_EXECUTED',actual_original_root_state_normal_apply=True,
                actual_original_root_state_check_current=True,production_authority_claim=False);original.save()
            report['physical_control_status']='RUNNING';write()
            try:
                report['final_checkpoint_controls']=final_checkpoint_controls(builder.executable,fixture,output/'final-checkpoint')
                report['physical_control_status']='PASS'
            except BaseException as error:
                report['physical_control_status']='FAIL';report['physical_control_failure']=repr(error);raise
        finally:
            builder.check();original.check();after=dict(sorted({**compose()[1],**original.inputs}.items()))
            need(after==initial,'Complete source graph changed during Normal qualification')
            report['source_after']={'status':'PASS','inputs':after}
        report['status']='PASS'
    except BaseException as error:
        report.update(status='FAIL',failure=repr(error),traceback=traceback.format_exc());raise
    finally:
        report['elapsed_ns']=time.monotonic_ns()-started;write()
        print(json.dumps({key:report.get(key) for key in ('status','failure','elapsed_ns')},sort_keys=True))

if __name__=='__main__':main()
