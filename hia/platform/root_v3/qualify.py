"""Fresh original/native RootV3 ownership, actual signatures and budget histories."""
from __future__ import annotations
import argparse,hashlib,itertools,json,os,struct,tempfile,time,traceback
from pathlib import Path
from .build import Build,REPOSITORY,compose,digest,identity
from .native_io import NativeSession,OriginalSession
from .original import Original
from .physical import arithmetic_guards,carrier_exact,kernel_cases

FIELDS=('op','sequence','status','result','data_hex','live_objects')
ML_PREFIX=bytes.fromhex('30820a32300b060960864801650304031303820a2100')
SLH_PREFIX=bytes.fromhex('3050300b0609608648016503040318034100')
ROSTER_PREFIX=b'TRNM/RootV3/RosterWire/v3\0'+bytes([1,2,1,2,3,2,2,3])

def save(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
def need(condition,message):
    if not condition:raise AssertionError(message)
def words(*values):return struct.pack('<'+'Q'*len(values),*values)
def signatures(rows):return b''.join(signer+words(len(signature))+signature for signer,signature in rows)
def records(rows):return b''.join(bytes([tag])+struct.pack('>I',len(key))+key for tag,key in rows)
def framed(domain,parts):return domain+b''.join(struct.pack('>Q',len(part))+part for part in parts)
def key_id(tag,der):
    return hashlib.sha512(framed(b'TRNM/RootV3/Key/v3\0',[
        b'ML-DSA-87' if tag==1 else b'SLH-DSA-SHA2-256s',der])).digest()

class Compare:
    def __init__(self,elf,original,output,seconds=240):
        self.output=Path(output);self.output.mkdir(mode=0o700)
        self.native=NativeSession(elf,self.output/'native',seconds=seconds)
        self.original=OriginalSession(original.executable,original.env,self.output/'original',seconds=seconds)
        self.cases=[];self.finished=False
    def call(self,name,op,*,a=0,b=0,arg=0,key=b'',data=b'',status=None,expected=None):
        first=self.original.request(op,a,b,arg,key,data)
        second=self.native.request(op,a,b,arg,key,data)
        equal=all(first[field]==second[field] for field in FIELDS)
        row={'name':name,'op':op,'original':{k:first[k] for k in FIELDS},
             'native':{k:second[k] for k in FIELDS},'equal':equal,
             'native_live_blocks':second['live_blocks']}
        self.cases.append(row)
        need(equal,'Original/native mismatch: '+name+' '+repr(row))
        if status is not None:need(second['status']==status,'Unexpected status: '+name+' '+repr(row))
        if expected is not None:need(bytes.fromhex(second['data_hex'])==expected,'Unexpected exact output: '+name)
        return second
    def budget(self,name,maximum=4096,deadline=None):
        return self.call(name,6 if deadline is None else 7,arg=maximum,
            data=b'' if deadline is None else words(deadline),status=0)['result']
    def verify(self,name,roster,budget,message,rows,*,possession=False,status=0):
        return self.call(name,13 if possession else 12,a=roster,b=budget,arg=len(rows),
                         key=message,data=signatures(rows),status=status)
    def finish(self):
        if self.finished:return self.receipt
        self.finished=True;errors=[];receipts={}
        for role,session in (('native',self.native),('original',self.original)):
            try:receipts[role]=session.finish()
            except BaseException as error:errors.append(role+': '+repr(error))
        self.receipt={'cases':len(self.cases),'all_equal':all(row['equal'] for row in self.cases),
                      'sessions':receipts,'cleanup_errors':errors}
        save(self.output/'cases.json',self.cases);save(self.output/'comparison.json',self.receipt)
        if errors:raise RuntimeError('Owned comparison cleanup failed: '+repr(errors))
        return self.receipt

def make_corpus(original,directory):
    """Fresh independent EVP keys/signatures; no private key bytes are retained."""
    openssl=Path(original.env['TRNM_PQ_OPENSSL'])
    version=original.run('provider-cli-version',[openssl,'version']).decode().strip()
    need(version==original.provider['cli_version_output'],'Changed prepared provider version')
    directory.mkdir(mode=0o700)
    fixture=OriginalSession(original.executable,original.env,directory/'framing',seconds=240)
    result={};counter=0
    try:
        with tempfile.TemporaryDirectory(prefix='root-v3-private-',dir=directory) as temporary:
            private=Path(temporary);keys={};groups={}
            for group in ('old','next'):
                rows=[]
                for tag,algorithm,prefix,size in ((1,'ML-DSA-87',ML_PREFIX,2614),(2,'SLH-DSA-SHA2-256s',SLH_PREFIX,82)):
                    for index in range(3):
                        name=group+'-'+str(tag)+'-'+str(index);path=private/(name+'.der')
                        original.run('keygen-'+name,[openssl,'genpkey','-provider','default','-algorithm',algorithm,
                            '-outform','DER','-out',path],timeout=60);path.chmod(0o600)
                        der=original.run('public-'+name,[openssl,'pkey','-provider','default','-in',path,
                            '-inform','DER','-pubout','-outform','DER'],timeout=60)
                        need(len(der)==size and der.startswith(prefix),'Noncanonical generated SPKI: '+name)
                        identity0=key_id(tag,der);keys[identity0]=path;rows.append((tag,der))
                response=fixture.request(2,arg=6,data=records(list(reversed(rows))))
                need(response['status']==0,'Original roster constructor refused generated keys')
                handle=response['result'];response=fixture.request(4,a=handle);data=bytes.fromhex(response['data_hex'])
                expected=sorted(rows,key=lambda row:(row[0],key_id(*row)))
                ids=[key_id(*row) for row in expected];wire=ROSTER_PREFIX+records(expected)
                commitment=hashlib.sha512(framed(b'TRNM/RootV3/RosterCommitment/v3\0',[wire])).digest()
                need(data==commitment+b''.join(ids)+wire,'Independent original roster identity differs')
                groups[group]={'handle':handle,'keys':expected,'ids':ids,'wire':wire,'commitment':commitment}
            statement=b'TRNM RootV3 complete transition fixture\0'+groups['next']['wire']
            approval=bytes.fromhex(fixture.request(14,data=statement)['data_hex'])
            need(approval==framed(b'TRNM/RootV3/Approval/v3\0',[statement]),'Original approval framing differs')
            def sign(identity0,message,label):
                nonlocal counter
                counter+=1
                raw=original.run('signature-'+str(counter).zfill(3)+'-'+label,
                    [original.executable,'--sign',keys[identity0]],input=message,timeout=60)
                need(len(raw) in (4627,29792),'Unexpected original signature length');return raw
            approval_rows=[(key,sign(key,approval,'approval')) for key in groups['old']['ids']]
            possession_rows=[];messages=[]
            for key in groups['next']['ids']:
                raw=fixture.request(16,a=groups['next']['handle'],key=statement,data=key)
                need(raw['status']==0,'Original possession framing failed');message=bytes.fromhex(raw['data_hex'])
                messages.append(message);possession_rows.append((key,sign(key,message,'possession')))
            max_message=bytes((i*17+31)&255 for i in range(33024))
            maximum_rows=[(groups['old']['ids'][i],sign(groups['old']['ids'][i],max_message,'maximum-message')) for i in (0,1,3,4)]
            max_statement=bytes((i*53+7)&255 for i in range(32768));max_possessions=[]
            for key in groups['next']['ids']:
                raw=fixture.request(16,a=groups['next']['handle'],key=max_statement,data=key)
                need(raw['status']==0,'Original maximum possession framing failed')
                max_possessions.append((key,sign(key,bytes.fromhex(raw['data_hex']),'maximum-possession')))
            result={'groups':groups,'statement':statement,'approval':approval,'approvals':approval_rows,
                    'possessions':possession_rows,'possession_messages':messages,'max_message':max_message,
                    'maximum_rows':maximum_rows,'max_statement':max_statement,'max_possessions':max_possessions}
        need(fixture.request(26)['status']==0,'Original corpus close failed')
    finally:
        receipt=fixture.finish();save(directory/'framing-receipt.json',receipt)
    need(receipt['exit_code']==0 and receipt['clean_close'] and not receipt['cleanup'],'Original corpus process did not close cleanly')
    def encoded(value):
        if isinstance(value,bytes):return {'hex':value.hex()}
        if isinstance(value,dict):return {key:encoded(item) for key,item in value.items()}
        if isinstance(value,(tuple,list)):return [encoded(item) for item in value]
        return value
    save(directory/'public-corpus.json',encoded(result))
    return result

def semantic_cases(elf,original,output,corpus):
    pair=Compare(elf,original,output)
    try:
        groups=corpus['groups'];handles={}
        for name in ('old','next'):
            group=groups[name]
            handles[name]=pair.call(name+'-from-keys',2,arg=6,data=records(list(reversed(group['keys']))),status=0)['result']
            pair.call(name+'-complete-identity',4,a=handles[name],status=0,
                expected=group['commitment']+b''.join(group['ids'])+group['wire'])
            pair.call(name+'-canonical-decode',1,data=group['wire'],status=0)
        old,new=handles['old'],handles['next'];rows=corpus['approvals'];message=corpus['approval']
        good=[rows[i] for i in (0,1,3,4)]
        budget=pair.budget('shared-quorum-possession-budget',10)
        pair.verify('old-root-four-approval-signatures',old,budget,message,list(reversed(good)),status=0)
        pair.verify('all-six-successor-possession-signatures',new,budget,corpus['statement'],list(reversed(corpus['possessions'])),possession=True,status=0)
        pair.call('shared-reservation-is-ten',8,a=budget,status=0,
            expected=words(10,len(message)+8152+sum(64+len(s) for _,s in good)
                +6*(len(corpus['statement'])+256)+8152+sum(64+len(s) for _,s in corpus['possessions'])))
        pair.verify('same-budget-cannot-refund-after-success',old,budget,message,good,status=11)
        budget=pair.budget('all-distinct-two-of-three-quorums')
        for left in itertools.combinations(range(3),2):
            for right in itertools.combinations(range(3,6),2):
                selected=[rows[i] for i in (*left,*right)]
                pair.verify('quorum-'+''.join(map(str,(*left,*right))),old,budget,message,selected,status=0)
        pair.verify('maximum-generic-message',old,budget,corpus['max_message'],corpus['maximum_rows'],status=0)
        pair.verify('maximum-complete-possession-statement',new,budget,corpus['max_statement'],corpus['max_possessions'],possession=True,status=0)
        for index in range(4):
            bad=list(good);key,signature=bad[index];changed=bytearray(signature);changed[len(changed)//2]^=1;bad[index]=(key,bytes(changed))
            pair.verify('actual-tampered-quorum-signature-'+str(index),old,budget,message,bad,status=10)
        for index in range(6):
            bad=list(corpus['possessions']);key,signature=bad[index];changed=bytearray(signature);changed[-1]^=1;bad[index]=(key,bytes(changed))
            pair.verify('actual-tampered-possession-'+str(index),new,budget,corpus['statement'],bad,possession=True,status=10)
        for label,altered in [('statement',corpus['statement']),('message-short',message[:-1]),('message-long',message+b'\0'),
                              ('message-hash',hashlib.sha512(message).digest()),('message-domain',b'X'+message[1:])]:
            pair.verify('approval-'+label,old,budget,altered,good,status=10)
        pair.verify('possession-other-statement',new,budget,corpus['statement']+b'X',corpus['possessions'],possession=True,status=10)
        wrong=list(corpus['possessions']);wrong[0]=(groups['next']['ids'][1],wrong[0][1]);wrong[1]=(groups['next']['ids'][0],wrong[1][1])
        pair.verify('possession-wrong-exact-key-role',new,budget,corpus['statement'],wrong,possession=True,status=10)
        for label,bad,code in [('empty',[],8),('one-missing',good[:-1],8),('six-in-quorum',rows,8),
                              ('one-family-three',rows[:3]+rows[3:4],8),('duplicate',[good[0],good[0],good[2],good[3]],8),
                              ('unknown',[(bytes(64),good[0][1])]+good[1:],8),
                              ('short',[(good[0][0],good[0][1][:-1])]+good[1:],9),
                              ('long',[(good[0][0],good[0][1]+b'\0')]+good[1:],9)]:
            pair.verify('signer-shape-'+label,old,budget,message,bad,status=code)
        # Original walks all row lengths before detecting duplicate members.
        priority=[good[0],good[0],(good[2][0],good[2][1][:-1]),good[3]]
        pair.verify('length-error-before-late-duplicate-check',old,budget,message,priority,status=9)
        pair.verify('unknown-id-before-its-length',old,budget,message,[(bytes(64),b'')]+good[1:],status=8)
        pair.verify('message-error-before-signer-set',old,budget,b'',[],status=7)
        pair.verify('message-limit-before-signer-set',old,budget,bytes(33025),[],status=7)
        pair.verify('possession-limit-before-signer-set',new,budget,bytes(32769),[],possession=True,status=7)
        pair.verify('wrong-roster-rejects-unknown-witnesses',new,budget,message,good,status=8)
        for index in range(6):
            bad=list(groups['old']['keys']);tag,key=bad[index];bad[index]=(tag,bytes([key[0]^1])+key[1:])
            pair.call('invalid-even-unused-key-'+str(index),2,arg=6,data=records(bad),status=2)
        bad=list(groups['old']['keys']);bad[1]=bad[0]
        pair.call('duplicate-roster-key',2,arg=6,data=records(bad),status=5)
        bad=list(groups['old']['keys']);bad[5]=groups['next']['keys'][0]
        pair.call('wrong-three-per-family',2,arg=6,data=records(bad),status=4)
        for count in (0,5,7):pair.call('constructor-count-'+str(count),2,arg=count,data=b'',status=3)
        wire=groups['old']['wire']
        for label,raw in [('short',wire[:-1]),('trailing',wire+b'\0'),('domain',b'X'+wire[1:]),
                          ('rules',wire[:26]+b'\0'+wire[27:]),
                          ('order',ROSTER_PREFIX+records(list(reversed(groups['old']['keys']))))]:
            pair.call('wire-'+label,1,data=raw,status=6)
        for index in range(6):
            pair.call('exact-possession-frame-'+str(index),16,a=new,key=corpus['statement'],data=groups['next']['ids'][index],
                status=0,expected=corpus['possession_messages'][index])
        pair.call('approval-frame',14,data=corpus['statement'],status=0,expected=message)
        pair.call('operation-commitment',15,data=corpus['statement'],status=0,
            expected=hashlib.sha512(framed(b'TRNM/RootV3/Operation/v3\0',[corpus['statement']])).digest())
        for op in (14,15):
            for size in (0,32769):pair.call('message-helper-'+str(op)+'-'+str(size),op,data=bytes(size),status=7)
        pair.call('unknown-possession-role',16,a=new,key=corpus['statement'],data=bytes(64),status=8)
        pair.call('budget-is-not-cloneable-roster',3,a=budget,status=68)
        for i in range(25):pair.call('independent-roster-clone-'+str(i),3,a=old,status=0)
        clone=pair.call('final-clone',3,a=old,status=0)['result'];pair.call('drop-old-root-value',5,a=old,status=0)
        pair.call('stale-old-roster-handle',4,a=old,status=65)
        pair.call('clone-retains-complete-custody',4,a=clone,status=0,
            expected=groups['old']['commitment']+b''.join(groups['old']['ids'])+wire)
        pair.call('close',26,status=0)
    finally:receipt=pair.finish()
    return receipt

def budget_cases(elf,original,output,corpus):
    pair=Compare(elf,original,output,seconds=240)
    try:
        roster=pair.call('roster',1,data=corpus['groups']['old']['wire'],status=0)['result']
        for maximum in (0,4097,65535,(1<<64)-1):pair.call('bad-maximum-'+str(maximum),6,arg=maximum,status=11)
        pair.call('past-constructor-deadline',7,arg=10,data=words(time.monotonic_ns()-1_000_000),status=11)
        budget=pair.budget('cancelled-owner',8);pair.call('cancel',9,a=budget,status=0)
        pair.call('cancelled-checkpoint',10,a=budget,status=11)
        pair.verify('cancelled-attempt-still-spends',roster,budget,b'',[],status=11)
        pair.call('cancelled-observation',8,a=budget,status=0,expected=words(4,8152))
        pair.call('drop-cancelled-owner',11,a=budget,status=0)
        pair.call('old-budget-handle-not-reinitialized',8,a=budget,status=65)
        fresh=pair.budget('new-distinct-budget',4);need(fresh!=budget,'Budget handle reused')
        pair.verify('shape-refusal-at-exact-attempt-bound',roster,fresh,b'',[],status=7)
        pair.call('checkpoint-at-equal-attempt-bound',10,a=fresh,status=0)
        pair.verify('exceeded-attempt-bound',roster,fresh,b'',[],status=11)
        pair.call('attempts-not-refunded',8,a=fresh,status=0,expected=words(8,16304))
        exhausted=pair.budget('saturating-u16-owner',4096)
        for index in range(16385):
            pair.verify('actual-reservation-'+str(index),roster,exhausted,b'',[],status=7 if index<1024 else 11)
        pair.call('saturating-attempts-after-16385-real-calls',8,a=exhausted,status=0,
            expected=words(65535,16385*8152))
        oversized=pair.budget('oversized-collection-owner')
        pair.call('seven-signatures-spends-u64-max-before-iteration',12,a=roster,b=oversized,arg=7,key=b'',data=b'',status=11)
        pair.call('saturated-bytes',8,a=oversized,status=0,expected=words(4,(1<<64)-1))
        pair.verify('saturated-budget-does-not-wrap',roster,oversized,b'x',[],status=11)
        pair.call('still-saturated-bytes',8,a=oversized,status=0,expected=words(8,(1<<64)-1))
        one_over=pair.budget('input-byte-overrun-owner')
        pair.verify('one-over-per-call-byte-cap',roster,one_over,bytes(524288-8152+1),[],status=11)
        pair.verify('overrun-permanently-cancels-followup',roster,one_over,b'x',[],status=11)
        cumulative=pair.budget('cumulative-byte-owner')
        boundary=bytes(524288-8152)
        for index in range(128):
            pair.verify('exact-per-call-byte-cap-'+str(index),roster,cumulative,boundary,[],status=7)
        pair.call('exact-cumulative-bound-observation',8,a=cumulative,status=0,expected=words(512,67108864))
        pair.call('exact-cumulative-bound-checkpoint',10,a=cumulative,status=0)
        pair.verify('cumulative-byte-overrun',roster,cumulative,b'x',[],status=11)
        deadline=time.monotonic_ns()+200_000_000
        expiring=pair.budget('actual-absolute-deadline-owner',16,deadline)
        pair.call('checkpoint-before-actual-expiry',10,a=expiring,status=0)
        time.sleep(.22)
        pair.call('checkpoint-after-actual-expiry',10,a=expiring,status=11)
        pair.verify('expired-call-still-spends',roster,expiring,b'',[],status=11)
        pair.call('expired-reservation-observation',8,a=expiring,status=0,expected=words(4,8152))
        pair.call('close',26,status=0)
    finally:receipt=pair.finish()
    return receipt

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    output=args.output.absolute();output.mkdir(mode=0o700);started=time.monotonic_ns()
    report={'schema':'trnm.hia.root-v3-owner-qualification.v1','status':'RUNNING','controls':[],'failure':None,
        'scope':'Original DualFamilyRosterV3 mathematics and persistent VerificationBudgetV3 custody; no trusted current-root or RootState apply authority'}
    def write():save(output/'report.json',report)
    write();builder=None;original=None;initial=None
    try:
        builder=Build(output/'native-build');report['native_build']=builder.build();write()
        original=Original(output/'original-build',os.environ);original.build()
        initial={**builder.inputs,**original.inputs}
        for name,row in original.inputs.items():
            if name in builder.inputs:need(row==builder.inputs[name],'Conflicting source identities')
        report['source_inputs']=dict(sorted(initial.items()));report['source_set_sha256']=digest(report['source_inputs'])
        report['original_build']=original.report;write()
        corpus=make_corpus(original,output/'corpus')
        report['controls'].append({'name':'fresh-original-signing-and-framing','status':'PASS'});write()
        for name,fn in [('original-actual-cryptography-and-custody',semantic_cases),('original-full-reservation-and-real-time',budget_cases)]:
            receipt=fn(builder.executable,original,output/name,corpus)
            need(receipt['all_equal'] and not receipt['cleanup_errors'],'Comparison or cleanup failure')
            need(all(row['exit_code']==0 and row['clean_close'] and not row['cleanup'] for row in receipt['sessions'].values()),'Process did not close naturally')
            report['controls'].append({'name':name,'status':'PASS','comparison':receipt});write()
        original.report.update(status='BUILT_AND_ACTUALLY_EXECUTED',actual_original_roster_verification=True,
            actual_original_persistent_budget=True,production_authority_claim=False)
        original.save();write()
        for name,fn in [('guarded-native-arithmetic-and-private-owner',arithmetic_guards),('independent-mechanical-carrier',carrier_exact)]:
            receipt=fn(builder,output/name,corpus) if fn is arithmetic_guards else fn(builder,output/name)
            report['controls'].append({'name':name,'status':'PASS','observation':receipt});write()
        report['controls'].extend(kernel_cases(builder,output/'actual-kernel-controls',corpus));write()
        builder.check();original.check();report['source_after']={'status':'PASS','inputs':dict(sorted({**compose()[1],**original.inputs}.items()))}
        need(report['source_after']['inputs']==initial,'Complete source input set changed')
        report['status']='PASS'
    except BaseException as error:
        report['status']='FAIL';report['failure']=repr(error);report['traceback']=traceback.format_exc()
        raise
    finally:
        fence_errors=[]
        for label,check in [('native',None if builder is None else builder.check),('original',None if original is None else original.check)]:
            if check is None:continue
            try:check()
            except BaseException as error:fence_errors.append(label+': '+repr(error))
        if builder is not None:
            try:
                after=dict(sorted({**compose()[1],**({} if original is None else original.inputs)}.items()))
                if initial is not None:need(after==initial,'Complete terminal source input set changed')
                report['source_after']={'status':'FAIL' if fence_errors else 'PASS','inputs':after,'errors':fence_errors}
            except BaseException as error:fence_errors.append('terminal inventory: '+repr(error))
        if fence_errors:
            report['status']='FAIL';report['source_after']={'status':'FAIL','errors':fence_errors}
            if report['failure'] is None:report['failure']='Terminal source/provider/tool fence: '+repr(fence_errors)
        report['elapsed_ns']=time.monotonic_ns()-started;write()
        print(json.dumps({'status':report['status'],'controls':len(report['controls']),'failure':report['failure'],
            'elapsed_ns':report['elapsed_ns'],'output':str(output)},sort_keys=True),flush=True)
        if fence_errors:raise RuntimeError('Terminal input fence failed; exact evidence retained')

if __name__=='__main__':main()
