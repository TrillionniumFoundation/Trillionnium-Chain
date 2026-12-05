"""Independent receipt reader: recompute raw evidence, never infer a gate pass."""
from __future__ import annotations
import argparse,hashlib,json,re,struct
from pathlib import Path
from .build import REPOSITORY,identity

EXPECTED={
 'fresh-original-signing-and-framing','original-actual-cryptography-and-custody',
 'original-full-reservation-and-real-time','guarded-native-arithmetic-and-private-owner',
 'independent-mechanical-carrier','real-four-signature-trace','actual-post-arithmetic-deadline',
 'actual-reservation-clock-error','actual-enomem','actual-frame-protection-refusal',
 'actual-cancelled-short-circuit-before-clock','actual-attempts-short-circuit-before-clock',
 'actual-cumulative-short-circuit-before-clock','actual-oversized-short-circuit-before-clock'}
FIELDS=('op','sequence','status','result','data_hex','live_objects')
def need(value,message):
    if not value:raise ValueError(message)
def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Duplicate evidence key')
        result[key]=value
    return result
def document(path):return json.loads(path.read_text(),object_pairs_hook=unique)
def mark(path):return identity(path.read_bytes())
def bound_file(base,name,expected):
    name=Path(name);need(not name.is_absolute() and '..' not in name.parts,'Escaping evidence path')
    path=base
    for part in name.parts:
        path=path/part;need(not path.is_symlink(),'Symlinked evidence path')
    need(path.is_file(),'Nonregular evidence file')
    need(mark(path)=={k:expected[k] for k in ('bytes','sha256')},'Evidence identity differs: '+str(path));return path
def frames(raw):
    at=0
    while at<len(raw):
        need(len(raw)-at>=8,'Short frame prefix');size=struct.unpack_from('<Q',raw,at)[0];at+=8
        need(64<=size<=1048576 and size<=len(raw)-at,'Impossible complete frame extent')
        yield raw[at:at+size];at+=size
    need(at==len(raw),'Trailing frame bytes')
def request(raw):
    need(raw[:8]==b'SVP00001','Unexpected command domain')
    op,a,b,arg,kn,dn,reserved=struct.unpack_from('<7Q',raw,8)
    need(reserved==0 and kn+dn==len(raw)-64,'Private request fields do not match bytes')
    return op
def response(raw):
    need(raw[:8]==b'SVPR0001','Unexpected response domain')
    op,sequence,status,result,n,objects,blocks=struct.unpack_from('<7Q',raw,8)
    need(n==len(raw)-64,'Response length differs')
    if status:need(result==0 and n==0,'Refusal published result bytes')
    return {'op':op,'sequence':sequence,'status':status,'result':result,'data_hex':raw[64:].hex(),'live_objects':objects,'live_blocks':blocks}

def reservation_bytes(raw):
    op,_,_,count,kn,_,_=struct.unpack_from('<7Q',raw,8)
    need(op==12,'Short-circuit fixture is not a quorum reservation')
    if count>6:return (1<<64)-1
    at=64+kn;total=kn+8152
    for _ in range(count):
        need(len(raw)-at>=72,'Short signature record in actual reservation')
        size=struct.unpack_from('<Q',raw,at+64)[0];at+=72
        need(size<=len(raw)-at,'Signature extends beyond actual reservation')
        total=min((1<<64)-1,total+64+size);at+=size
    need(at==len(raw),'Trailing signature reservation data');return total

def local_budget_bytes(name,requests,answers):
    """Recompute local refusal semantics from actual byte streams independently."""
    if name=='actual-cancelled-short-circuit-before-clock':
        ops=[1,6,9,10,12,8,26];statuses=[0,0,0,11,11,0,0];expected=(4,reservation_bytes(requests[4]))
    elif name=='actual-attempts-short-circuit-before-clock':
        ops=[1,6,12,12,10,8,26];statuses=[0,0,7,11,11,0,0];expected=(8,16304)
        need(all(reservation_bytes(requests[i])==8152 for i in (2,3)),'Attempt fixture reservation changed')
    elif name=='actual-cumulative-short-circuit-before-clock':
        ops=[1,6]+[12]*129+[10,8,26];statuses=[0,0]+[7]*128+[11,11,0,0];expected=(516,67108864+8152)
        need(all(reservation_bytes(raw)==524288 for raw in requests[2:130])
            and reservation_bytes(requests[130])==8152,'Cumulative reservation bytes changed')
    elif name=='actual-oversized-short-circuit-before-clock':
        ops=[1,6,12,10,12,8,26];statuses=[0,0,11,11,11,0,0];expected=(8,(1<<64)-1)
        need(reservation_bytes(requests[2])==(1<<64)-1 and reservation_bytes(requests[4])==8152,'Oversized reservation fixture changed')
    else:raise ValueError('Unknown local budget control')
    need(len(requests)==len(answers)==len(ops),'Short-circuit command count differs')
    need([request(raw) for raw in requests]==ops,'Short-circuit command order differs')
    for i,(raw,answer,op,status) in enumerate(zip(requests,answers,ops,statuses)):
        need(answer['op']==op and answer['status']==status,'Short-circuit status differs: '+name)
        need(answer['result']==(i+1 if i<2 else 0),'Short-circuit result handle differs')
        need(answer['live_objects']==(i+1 if i<2 else 0 if op==26 else 2),'Short-circuit object count differs')
        if op==8:need(bytes.fromhex(answer['data_hex'])==struct.pack('<2Q',*expected),'Short-circuit counter bytes differ: '+name)
        else:need(answer['data_hex']=='','Unexpected short-circuit publication')
        if op==26:need(answer['live_blocks']==0,'Terminal short-circuit owner was not released')

def compare_streams(directory,declared,elf,original_executable):
    cases=document(directory/'cases.json');comparison=document(directory/'comparison.json')
    need(comparison==declared and comparison['all_equal'] and not comparison['cleanup_errors'],'Comparison receipt differs')
    observed={};inputs={};outputs={};raw_outputs={}
    for role,image in [('native',elf),('original',original_executable)]:
        child=directory/role;receipt=document(child/'receipt.json')
        need(receipt==comparison['sessions'][role],'Child receipt differs from comparison')
        need(receipt['executable']==image and receipt['exit_code']==0 and receipt['clean_close'] and receipt['cleanup'] is None,'Child did not naturally complete bound executable')
        need(not receipt['failure'] and not receipt['stderr_bytes'] and not receipt['unconsumed_stdout_hex'],'Incomplete child observation')
        need(set(receipt['files'])=={'stdin.raw','stdout.raw','stderr.raw'},'Incomplete child stream identity roster')
        for name,expected in receipt['files'].items():bound_file(child,name,expected)
        need((child/'stderr.raw').read_bytes()==b'','Nonempty verifier stderr')
        raw=(child/'stdin.raw').read_bytes();inputs[role]=identity(raw)
        commands=[request(row) for row in frames(raw)]
        raw_outputs[role]=(child/'stdout.raw').read_bytes();outputs[role]=identity(raw_outputs[role])
        answers=[response(row) for row in frames(raw_outputs[role])]
        need(len(commands)==len(answers)==receipt['commands']==len(cases)==comparison['cases'],'Actual command/answer count differs')
        need(len(raw)==receipt['stdin_actual_write_bytes']==receipt['stdin_attempted_bytes'],'Incomplete command write')
        for i,(op,answer,case) in enumerate(zip(commands,answers,cases),1):
            need(answer['op']==op and answer['sequence']==i,'Operation/sequence detached from actual request')
            need({k:answer[k] for k in FIELDS}==case[role],'Published case differs from actual bytes')
            if role=='native':need(case['native_live_blocks']==answer['live_blocks'],'Published allocator count differs from actual bytes')
        need(commands[-1]==26 and answers[-1]['status']==0 and answers[-1]['live_objects']==0,'Missing complete terminal erasure response')
        if role=='native':need(answers[-1]['live_blocks']==0,'Native terminal allocator blocks were not released')
        observed[role]=answers
    need(inputs['native']==inputs['original'],'Original/native request byte streams differ')
    need(all(all(a[k]==b[k] for k in FIELDS) for a,b in zip(observed['native'],observed['original'])),'Actual original/native response streams differ')
    return {'cases':len(cases),'input':inputs['native'],'semantic_fields_equal':True,
            'compared_fields':list(FIELDS),'excluded_comparison_fields':['live_blocks'],
            'raw_output_streams_equal':raw_outputs['native']==raw_outputs['original'],
            'output_streams':outputs,'native_terminal_live_blocks':observed['native'][-1]['live_blocks']}

def verify(directory):
    directory=directory.absolute();report=document(directory/'report.json')
    need(report['schema']=='trnm.hia.root-v3-owner-qualification.v1' and report['status']=='PASS' and report['failure'] is None,'Qualification did not pass')
    controls=report['controls'];need(len(controls)==len(EXPECTED) and {r['name'] for r in controls}==EXPECTED and all(r['status']=='PASS' for r in controls),'Missing, duplicate or failed control')
    by_name={r['name']:r for r in controls}
    need(report['source_after']['status']=='PASS' and report['source_after']['inputs']==report['source_inputs'],'Terminal source fence differs')
    source_set=hashlib.sha256(json.dumps(report['source_inputs'],sort_keys=True,separators=(',',':')).encode()).hexdigest()
    need(source_set==report['source_set_sha256'],'Source set digest differs')
    for name,expected in report['source_inputs'].items():bound_file(REPOSITORY,name,expected)
    build=document(directory/'native-build/build.json');need(build==report['native_build'] and build['status']=='PASS' and build['source_after']['status']=='PASS','Native build receipt differs')
    elf=bound_file(directory/'native-build','owner.elf',build['executable'])
    for name,expected in build['images'].items():bound_file(directory/'native-build',name+'.image',expected)
    images=b''.join((directory/'native-build'/(name+'.image')).read_bytes() for name in ('owner','ml','slh'))
    need(elf.read_bytes()[4272:]==images,'Published executable changed a bound arithmetic image')
    original=report['original_build'];original_path=directory/'original-build'
    need(original['status']=='BUILT_AND_ACTUALLY_EXECUTED' and original['actual_original_roster_verification']
        and original['actual_original_persistent_budget'] and not original['production_authority_claim'],'Original execution identity incomplete')
    need(document(original_path/'report.json')==original,'Original build receipt differs')
    combined=bound_file(original_path,'original_pq_root.rs',original['combined_module']).read_bytes()
    source=(REPOSITORY/'trillionnium/crates/trnm-crypto-primitives/src/pq_root_v3.rs').read_bytes()
    fixture=(REPOSITORY/'hia/platform/root_v3/rust_reference.rs').read_bytes()
    need(combined==source+b'\n'+fixture,'Original module was not retained byte-identically')
    state=bound_file(original_path,'original_root_state.rs',original['original_state_module']).read_bytes()
    need(state==(REPOSITORY/'trillionnium/crates/trnm-release-bundle/src/root_recovery_v3.rs').read_bytes(),
         'Original RootState module was not retained byte-identically')
    original_executable={k:original['executable'][k] for k in ('bytes','sha256')}
    bound_file(original_path,'original-root-v3',original_executable)
    for stage in original['stages']:
        need(stage['exit_code']==0 and not stage['timed_out'],'Failed original stage')
        for stream in ('stdin','stdout','stderr'):
            if stream in stage:bound_file(original_path,stage[stream]['path'],stage[stream])
    comparisons={name:compare_streams(directory/name,by_name[name]['comparison'],build['executable'],original_executable)
        for name in ('original-actual-cryptography-and-custody','original-full-reservation-and-real-time')}
    guards=by_name['guarded-native-arithmetic-and-private-owner']['observation']
    calls=0
    for journal in guards['journals']:
        path=bound_file(directory/'guarded-native-arithmetic-and-private-owner',journal['path'],journal)
        rows=[json.loads(line,object_pairs_hook=unique) for line in path.read_text().splitlines()]
        need(len(rows)==2*journal['actual_native_calls'],'Missing guarded call start/completion')
        for start,end in zip(rows[::2],rows[1::2]):
            need(start['kind']=='native-start' and end['kind']=='native-complete' and all(end[k]==v for k,v in start.items() if k!='kind'),'Guarded call evidence detached')
            if end['code'] in (100,102,6):
                need(end['heap_before_hex']==end['heap_after_hex'] and end['output_hex']=='a5'*end['output_capacity'],'Refused guarded call changed bytes')
            calls+=1
    need(calls==guards['actual_native_calls'],'Guarded call total differs')
    kernel=document(directory/'actual-kernel-controls/report.json')
    need(len(kernel)==9 and all(row==by_name[row['name']] for row in kernel),'Kernel receipt roster differs')
    for row in kernel:
        child=directory/'actual-kernel-controls'/row['name'];receipt=document(child/'receipt.json')
        need(receipt==row['process'] and receipt['cleanup'] is None and not receipt['stderr_bytes'],'Kernel process receipt differs')
        for name,expected in receipt['files'].items():bound_file(child,name,expected)
        bound_file(child,'syscalls.raw',receipt['syscall_trace'])
        trace=(child/'syscalls.raw').read_text()
        if row['name'].endswith('-short-circuit-before-clock'):
            clocks=len(re.findall(r'clock_gettime\(CLOCK_MONOTONIC,',trace))
            need(clocks==row['actual_monotonic_calls']==row['armed_failing_syscall_number']-1
                and 'INJECTED' not in trace and row['fault_was_reached'] is False,'Local budget refusal observed forbidden clock call')
            need(not re.search(r'mprotect\(0x[0-9a-f]+, 65536,',trace),'Local refusal performed arithmetic')
        expected=73 if row['name']=='actual-reservation-clock-error' else 72 if row['name'] in ('actual-enomem','actual-frame-protection-refusal') else 0
        need(receipt['exit_code']==expected,'Actual kernel failure/close exit differs')
        answers=list(frames((child/'stdout.raw').read_bytes()))
        need(len(answers)==receipt['commands'],'Partial physical response')
        for index,raw in enumerate(answers,1):need(response(raw)['sequence']==index,'Physical sequence differs')
        if row['name'].endswith('-short-circuit-before-clock'):
            local_budget_bytes(row['name'],list(frames((child/'stdin.raw').read_bytes())),[response(raw) for raw in answers])
        if expected:need(not receipt['clean_close'] and receipt['failure'] is not None,'Injected failure mislabeled clean completion')
        else:need(receipt['clean_close'] and receipt['failure'] is None,'Successful trace lacks natural close')
    return {'schema':'trnm.hia.root-v3-owner-evidence-reader.v1','status':'PASS','source_set_sha256':source_set,
        'source_inputs':len(report['source_inputs']),'controls':len(controls),'comparisons':comparisons,
        'guarded_actual_calls':calls,'kernel_controls':len(kernel),'executable':build['executable'],
        'trusted_current_root_authority':False,'hosted_ci_claim':False}

def main():
    p=argparse.ArgumentParser();p.add_argument('--directory',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    result=verify(args.directory)
    with args.output.open('x') as file:json.dump(result,file,sort_keys=True,indent=2);file.write('\n')
    print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
