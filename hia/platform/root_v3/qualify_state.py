"""Public synthetic RootState bootstrap/custody differential; no trust enrollment."""
from __future__ import annotations
import argparse,hashlib,json,os,struct,time,traceback
from pathlib import Path
from .build import Build,compose,digest
from .original import Original
from .qualify import Compare,ML_PREFIX,SLH_PREFIX,ROSTER_PREFIX,key_id,records,save,need,words
from .verify import compare_streams


def public_roster(seed):
    rows=[]
    for tag,prefix,size in ((1,ML_PREFIX,2592),(2,SLH_PREFIX,64)):
        for symbol in (1,2,3):
            rows.append((tag,prefix+bytes((((i&255)*(symbol+1))&255)^symbol^seed for i in range(size))))
    rows.sort(key=lambda row:(row[0],key_id(*row)))
    return ROSTER_PREFIX+records(rows)


def canonical(scope,now,expiry,wire):
    policy=b'TRNM/RootRecovery/Policy/v3\0'+struct.pack('>QI',expiry,len(wire))+wire
    state=b'TRNM/RootRecovery/State/v3\0'+scope+struct.pack('>QQQI',1,0,now,len(policy))+policy+bytes(12)
    domain=b'TRNM/RootRecovery/Checkpoint/v3\0'
    checkpoint=hashlib.sha512(struct.pack('>Q',len(domain))+domain+struct.pack('>Q',len(state))+state).digest()
    return checkpoint,state


def state_cases(elf,original,output):
    pair=Compare(elf,original,output)
    try:
        wire=public_roster(0)
        roster=pair.call('inert-public-roster',1,data=wire,status=0)['result']
        budget=pair.budget('unrelated-budget')
        for label,args,code in (
            ('zero-scope',dict(a=roster,arg=0,key=bytes(64),data=words(10)),102),
            ('zero-expiry',dict(a=roster,arg=0,key=bytes([1])*64,data=words(0)),102),
            ('equal-expiry',dict(a=roster,arg=10,key=bytes([1])*64,data=words(10)),102),
            ('past-expiry',dict(a=roster,arg=11,key=bytes([1])*64,data=words(10)),102),
            ('maximum-now',dict(a=roster,arg=(1<<64)-1,key=bytes([1])*64,data=words((1<<64)-1)),102),
            ('unknown-roster',dict(a=123456,key=bytes([1])*64,data=words(10)),65),
            ('budget-is-not-roster',dict(a=budget,key=bytes([1])*64,data=words(10)),68),
            ('short-scope',dict(a=roster,key=bytes(63),data=words(10)),64),
            ('long-scope',dict(a=roster,key=bytes(65),data=words(10)),64),
            ('short-expiry',dict(a=roster,key=bytes(64),data=bytes(7)),64),
            ('long-expiry',dict(a=roster,key=bytes(64),data=bytes(9)),64),
            ('unused-second-handle',dict(a=roster,b=1,key=bytes(64),data=words(10)),64),
        ):
            pair.call('bootstrap-'+label,17,status=code,**args)
        states=[]
        # Full-width explicit times preserve original boundary semantics. All
        # roster bodies are inert public values; no signature is generated.
        times=[(0,1),(0,255),(254,255),(255,256),(256,257),(65535,65536),
               ((1<<32)-1,1<<32),((1<<63)-1,1<<63),((1<<64)-2,(1<<64)-1)]
        for index,(now,expiry) in enumerate(times):
            scope=bytes([index+1])*64
            state=pair.call('bootstrap-'+str(index),17,a=roster,arg=now,key=scope,data=words(expiry),status=0)['result']
            checkpoint,raw=canonical(scope,now,expiry,wire)
            got=pair.call('complete-state-'+str(index),18,a=state,b=len(raw),status=0,expected=checkpoint+raw)
            need(got['result']==len(raw),'Whole state extent differs')
            for offset,count in ((0,0),(0,1),(26,2),(91,24),(115,4),(119,8192),(8311,12),(8323,0)):
                pair.call('state-window-'+str(index)+'-'+str(offset)+'-'+str(count),18,a=state,b=count,arg=offset,
                          status=0,expected=checkpoint+raw[offset:offset+count])
            states.append((state,checkpoint,raw))
        state,checkpoint,raw=states[0]
        for label,args,code in (
            ('unknown',dict(a=123456),65),('roster',dict(a=roster),68),('budget',dict(a=budget),68),
            ('offset-after-end',dict(a=state,arg=len(raw)+1),64),
            ('extent-after-end',dict(a=state,arg=len(raw),b=1),64),
            ('huge-offset',dict(a=state,arg=(1<<64)-1),64),
            ('huge-count',dict(a=state,b=(1<<64)-1),64),
            ('count-limit',dict(a=state,b=65537),64),
            ('unused-key',dict(a=state,key=b'x'),64),('unused-data',dict(a=state,data=b'x'),64),
        ):
            pair.call('snapshot-'+label,18,status=code,**args)
        clones=[]
        # Exceeds the carrier's initial private arena; the unchanged allocator
        # and actual mremap keep the same full objects and serial identities.
        for index in range(24):
            clone=pair.call('independent-clone-'+str(index),19,a=state,status=0)['result']
            clones.append(clone)
        pair.call('release-original-roster',5,a=roster,status=0)
        pair.call('release-original-state',20,a=state,status=0)
        pair.call('state-handle-does-not-revive',18,a=state,status=65)
        pair.call('released-roster-cannot-bootstrap',17,a=roster,key=bytes([1])*64,data=words(10),status=65)
        for index,clone in enumerate(clones):
            pair.call('clone-retains-complete-private-state-'+str(index),18,a=clone,b=len(raw),status=0,expected=checkpoint+raw)
            pair.call('drop-clone-'+str(index),20,a=clone,status=0)
            pair.call('drop-is-not-idempotent-'+str(index),20,a=clone,status=65)
        for op in (19,20):
            for label,args,code in (
                ('unknown',dict(a=123456),65),('budget',dict(a=budget),68),
                ('unused-b',dict(a=states[1][0],b=1),64),('unused-arg',dict(a=states[1][0],arg=1),64),
                ('unused-key',dict(a=states[1][0],key=b'x'),64),('unused-data',dict(a=states[1][0],data=b'x'),64),
            ):pair.call(str(op)+'-'+label,op,status=code,**args)
        pair.call('unrelated-budget-uncharged',8,a=budget,status=0,expected=words(0,0))
        pair.call('complete-close-and-erasure',26,status=0)
    finally:receipt=pair.finish()
    need(receipt['all_equal'] and not receipt['cleanup_errors'],'Incomplete original/native comparison')
    need(all(r['exit_code']==0 and r['clean_close'] and not r['cleanup'] for r in receipt['sessions'].values()),
         'State process did not close naturally')
    return receipt


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    output=args.output.absolute();output.mkdir(mode=0o700);started=time.monotonic_ns()
    report={'schema':'trnm.hia.root-v3-state-custody.v1','status':'RUNNING','failure':None,
            'trusted_current_root_authority':False,'root_state_apply':False,'production_activation':False,
            'synthetic_public_rosters_only':True,'explicit_original_unix_time_argument':True}
    builder=original=None
    def write():save(output/'report.json',report)
    write()
    try:
        builder=Build(output/'native-build');report['native_build']=builder.build();write()
        original=Original(output/'original-build',os.environ);original.build()
        initial=dict(sorted({**builder.inputs,**original.inputs}.items()))
        report.update(source_inputs=initial,source_set_sha256=digest(initial),original_build=original.report);write()
        report['comparison']=state_cases(builder.executable,original,output/'states');write()
        report['independent_stream_readback']=compare_streams(output/'states',report['comparison'],
            builder.report['executable'],{k:original.report['executable'][k] for k in ('bytes','sha256')})
        original.report.update(status='BUILT_AND_ACTUALLY_EXECUTED',actual_original_root_state_bootstrap=True,
                               actual_original_root_state_clone_and_snapshot=True,production_authority_claim=False)
        original.save();builder.check();original.check()
        after=dict(sorted({**compose()[1],**original.inputs}.items()))
        need(after==initial,'Complete source graph changed during state qualification')
        report['source_after']={'status':'PASS','inputs':after};report['status']='PASS'
    except BaseException as error:
        report.update(status='FAIL',failure=repr(error),traceback=traceback.format_exc());raise
    finally:
        report['elapsed_ns']=time.monotonic_ns()-started;write()
        print(json.dumps({k:report.get(k) for k in ('status','failure','elapsed_ns')},sort_keys=True))

if __name__=='__main__':main()
