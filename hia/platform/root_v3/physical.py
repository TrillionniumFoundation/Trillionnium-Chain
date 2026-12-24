"""Real kernel faults and guarded calls; never production clock/result inputs."""
from __future__ import annotations
import ctypes,json,mmap,os,re,selectors,struct,subprocess,time
from pathlib import Path
from hia.platform.build import sealed_executable
from hia.platform.execution_state.native_io import Session,command,decode
from hia.platform.execution_state.physical import Guarded
from .build import HERE,identity

def need(value,message):
    if not value:raise AssertionError(message)
def save(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')

class TracedSession(Session):
    """The tracer alters actual syscall outcomes/timing only when named."""
    def __init__(self,elf,output,*,injection=None):
        self.output=Path(output);self.output.mkdir(mode=0o700);self.elf_identity=identity(elf)
        self.started=time.monotonic_ns();self.seconds=60;self.deadline=time.monotonic()+self.seconds
        self.stdin_log=(self.output/'stdin.raw').open('xb');self.stdout_log=(self.output/'stdout.raw').open('xb');self.stderr_log=(self.output/'stderr.raw').open('xb')
        self.attempted=0;self.written=0;self.received=0;self.stderr_bytes=0;self.buffer=bytearray();self.sequence=0;self.commands=[]
        self.closed=False;self.finished=False;self.cleanup=None;self.failure=None
        self.instrumentation={'trace':True,'kernel_fault_or_delay':injection,'clock_supplied_by_python':False,'arithmetic_result_supplied_by_python':False}
        fd=sealed_executable(elf,'root-v3-private-owner')
        argv=['/usr/bin/strace','-qq','-f','-xx','-s','128','-o',str(self.output/'syscalls.raw'),
            '-e','trace=mmap,mremap,mprotect,munmap,clock_gettime,read,write,exit,exit_group']
        if injection:argv.extend(['-e','inject='+injection])
        argv.append('/proc/self/fd/'+str(fd))
        try:self.process=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            cwd=self.output,env={'PATH':''},pass_fds=(fd,),start_new_session=True,umask=0o077,bufsize=0)
        finally:os.close(fd)
        for file in (self.process.stdin,self.process.stdout,self.process.stderr):os.set_blocking(file.fileno(),False)
        self.selector=selectors.DefaultSelector();self.selector.register(self.process.stdout,selectors.EVENT_READ,'stdout');self.selector.register(self.process.stderr,selectors.EVENT_READ,'stderr')

def natural_fault(child):
    """Fault outputs are at most one response; allow the tracer to reap naturally."""
    try:child.process.wait(timeout=2.5)
    except subprocess.TimeoutExpired:pass
    receipt=child.finish(allow_failure=True)
    need(receipt['cleanup'] is None,'Fault did not terminate naturally within its shared observation window')
    return receipt

class Calls:
    def __init__(self,image,path,heap_size):
        self.code=mmap.mmap(-1,len(image),prot=3);self.code.write(image)
        address=ctypes.addressof(ctypes.c_ubyte.from_buffer(self.code));libc=ctypes.CDLL(None,use_errno=True)
        libc.mprotect.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int]
        need(libc.mprotect(address,len(image),5)==0,'Native image RX protection failed')
        self.fn=ctypes.CFUNCTYPE(ctypes.c_uint32,ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64)(address)
        self.heap=Guarded(heap_size,bytes(heap_size));self.path=path;self.stream=path.open('x');self.count=0
    def invoke(self,label,raw,*,cap=32,hcap=None):
        source=Guarded(len(raw),raw,True);output=Guarded(cap,b'\xa5'*cap);before=self.heap.read();self.count+=1
        row={'name':label,'index':self.count,'input_hex':raw.hex(),'heap_before_hex':before.hex(),
             'output_capacity':cap,'heap_capacity':self.heap.n if hcap is None else hcap}
        self.stream.write(json.dumps({'kind':'native-start',**row},sort_keys=True)+'\n');self.stream.flush()
        try:
            code=self.fn(source.address,source.n,output.address,output.n,self.heap.address,self.heap.n if hcap is None else hcap)
            out=output.read();after=self.heap.read();source.check();output.check();self.heap.check()
            need(source.read()==raw,'Actual read-only input changed')
            self.stream.write(json.dumps({'kind':'native-complete',**row,'code':code,'output_hex':out.hex(),'heap_after_hex':after.hex()},sort_keys=True)+'\n');self.stream.flush()
            return code,out,before,after
        finally:source.close();output.close()
    def close(self):
        self.stream.close();self.heap.close();self.code.close()
        return {'path':self.path.name,**identity(self.path.read_bytes()),'actual_native_calls':self.count,
                'private_clock_or_crypto_result_injection':False}

def arithmetic_guards(builder,output,corpus):
    output.mkdir(mode=0o700);journals=[]
    for label,index,key_size,signature_size,work in [('ml',0,2592,4627,32768),('slh',3,64,29792,136192)]:
        der=corpus['groups']['old']['keys'][index][1];signature=corpus['approvals'][index][1];message=corpus['approval']
        raw=struct.pack('<4Q',key_size,signature_size,len(message),0)+der[-key_size:]+signature+message
        calls=Calls(builder.images[label],output/(label+'.jsonl'),work)
        try:
            variants=[('empty',b''),('short-header',raw[:31]),('truncated',raw[:-1]),('trailing',raw+b'\0')]
            for at in (0,8,16,24):
                changed=bytearray(raw);changed[at]^=1;variants.append(('header-'+str(at),bytes(changed)))
            for name,bad in variants:
                code,out,before,after=calls.invoke(name,bad)
                need(code==100 and out==b'\xa5'*32 and before==after,'Arithmetic malformed frame mutated buffers: '+label+'/'+name)
            for cap,hcap in ((31,work),(32,work-1)):
                code,out,before,after=calls.invoke('short-work-or-output',raw,cap=cap,hcap=hcap)
                need(code==102 and out==b'\xa5'*cap and before==after,'Arithmetic short buffer changed bytes: '+label)
            code,out,_,_=calls.invoke('actual-positive',raw);need(code==0,'Actual guarded signature refused: '+label)
            if label=='ml':need(out==b'\xa5'*32,'ML verifier wrote a success surrogate')
            bad=bytearray(raw);bad[32+key_size+signature_size//2]^=1
            code,out,_,_=calls.invoke('actual-negative',bytes(bad));need(code==1 and out==b'\xa5'*32,'Actual guarded invalid signature accepted or published output: '+label)
        finally:journals.append(calls.close())
    owner=Calls(builder.images['owner'],output/'owner.jsonl',262144)
    try:
        for cap,hcap in ((262143,262144),(262144,131071)):
            code,out,before,after=owner.invoke('short-owner-capacity',command(0)[8:],cap=cap,hcap=hcap)
            need(code==6 and out==b'\xa5'*cap and before==after,'Owner touched bytes before capacity checks')
        for name,raw in [('stats',command(0)[8:]),('roster',command(1,data=corpus['groups']['old']['wire'])[8:]),('close',command(26)[8:])]:
            code,out,_,after=owner.invoke(name,raw,cap=262144);need(code==(4 if name=='close' else 1),'Owner private dispatch differs')
            count=64+struct.unpack_from('<Q',out,40)[0];result=decode(out[:count]);need(result['status']==0,'Guarded owner rejected valid command')
            if name=='close':need(after==bytes(262144),'Private complete heap not erased on close')
    finally:journals.append(owner.close())
    return {'journals':journals,'actual_native_calls':sum(row['actual_native_calls'] for row in journals)}

def carrier_exact(builder,output):
    """Independent assembler is a test oracle only, never the artifact builder."""
    output.mkdir(mode=0o700);commands=[]
    def run(label,argv):
        result=subprocess.run(argv,capture_output=True,timeout=10,check=False)
        for name,data in [('stdout',result.stdout),('stderr',result.stderr)]: (output/(label+'.'+name)).write_bytes(data)
        commands.append({'label':label,'argv':list(map(str,argv)),'exit_code':result.returncode})
        need(result.returncode==0 and not result.stderr,'Carrier oracle failed: '+label);return result.stdout
    obj=output/'carrier.o';raw_path=output/'carrier.text'
    run('as',['as','--64',str(HERE/'adapter_linux_x64.S'),'-o',str(obj)])
    need(b'There are no relocations in this file.' in run('relocations',['readelf','-r',str(obj)]),'Carrier contains unbound relocation')
    run('objcopy',['objcopy','-O','binary','--only-section=.text',str(obj),str(raw_path)])
    symbols=run('symbols',['nm','-n',str(obj)]).decode()
    offset=int(next(line.split()[0] for line in symbols.splitlines() if line.endswith(' image_sizes')),16)
    raw=bytearray(raw_path.read_bytes());need(len(raw)<=4096,'Oversized fixed carrier')
    struct.pack_into('<QQ',raw,offset,len(builder.images['owner']),len(builder.images['ml']))
    need(builder.executable[176:176+len(raw)]==raw,'Native emitter differs from independently assembled carrier')
    need(builder.executable[176+len(raw):4272]==bytes(4272-176-len(raw)),'Nonzero unbound executable padding')
    result={'commands':commands,'independent_carrier':identity(raw_path.read_bytes()),'image_size_slot':176+offset,
            'exact_fixed_prefix':identity(builder.executable[:4272]),'runtime_assembler_or_loader':False}
    save(output/'report.json',result);return result

def kernel_cases(builder,output,corpus):
    output.mkdir(mode=0o700);controls=[];wire=corpus['groups']['old']['wire']
    good=[corpus['approvals'][i] for i in (0,1,3,4)];message=corpus['approval']
    payload=b''.join(key+struct.pack('<Q',len(sig))+sig for key,sig in good)
    charged=len(message)+8152+sum(64+len(sig) for _,sig in good)
    def setup(child,deadline=None,maximum=16):
        roster=child.request(1,data=wire);need(roster['status']==0,'Kernel fixture roster refused')
        budget=child.request(6 if deadline is None else 7,arg=maximum,data=b'' if deadline is None else struct.pack('<Q',deadline))
        need(budget['status']==0,'Kernel fixture budget refused');return roster['result'],budget['result']
    for name,injection in [('real-four-signature-trace',None),('actual-post-arithmetic-deadline','clock_gettime:delay_enter=700ms:when=4')]:
        child=TracedSession(builder.executable,output/name,injection=injection)
        try:
            roster,budget=setup(child,time.monotonic_ns()+500_000_000 if 'deadline' in name else None)
            result=child.request(12,a=roster,b=budget,arg=4,key=message,data=payload)
            expected=0 if injection is None else 11
            need(result['status']==expected,'Actual clock control differed: '+name)
            need(bool(result['data_hex'])==(expected==0),'Failed authorization published signer IDs')
            counters=child.request(8,a=budget);need(bytes.fromhex(counters['data_hex'])==struct.pack('<2Q',4,charged),'Kernel failure refunded reservation')
            need(child.request(26)['status']==0,'Kernel child close failed')
        finally:receipt=child.finish(allow_failure=not child.closed)
        need(receipt['exit_code']==0 and receipt['clean_close'] and receipt['cleanup'] is None,'Kernel child did not close naturally')
        trace=(child.output/'syscalls.raw').read_text()
        clocks=len(re.findall(r'clock_gettime\(CLOCK_MONOTONIC,',trace))
        protected=len(re.findall(r'mprotect\(0x[0-9a-f]+, 65536, PROT_READ\)\s*=\s*0',trace))
        need(clocks==({'real-four-signature-trace':10,'actual-post-arithmetic-deadline':4}[name]),'Actual checkpoint count differs')
        need(protected==({'real-four-signature-trace':4,'actual-post-arithmetic-deadline':1}[name]),'Actual protected arithmetic calls differ')
        if 'deadline' in name:need('DELAYED' in trace,'Actual kernel delay missing')
        controls.append({'name':name,'status':'PASS','process':receipt,'actual_monotonic_calls':clocks,'actual_readonly_arithmetic_frames':protected})
    # A failed clock observation has no original recoverable Budget analogue.
    # The owner intentionally returns fatal dispatch, and the carrier exits
    # without publishing a result. Do not replace it with a fabricated time.
    for name,injection,system,error,exit_code in [
        ('actual-reservation-clock-error','clock_gettime:error=EIO:when=2','clock_gettime','EIO',73),
        ('actual-enomem','mremap:error=ENOMEM:when=1','mremap','ENOMEM',72),
        ('actual-frame-protection-refusal','mprotect:error=EACCES:when=7','mprotect','EACCES',72)]:
        child=TracedSession(builder.executable,output/name,injection=injection)
        before=None
        try:
            roster,budget=setup(child)
            if name=='actual-enomem':
                for _ in range(40):
                    before=child.received;result=child.request(3,a=roster);need(result['status']==0,'Unexpected clone status before physical failure')
                raise AssertionError('Actual growth did not fail')
            before=child.received;child.request(12,a=roster,b=budget,arg=4,key=message,data=payload)
            raise AssertionError('Failed memory protection still published a result')
        except (RuntimeError,BrokenPipeError):pass
        finally:receipt=natural_fault(child)
        need(receipt['exit_code']==exit_code and receipt['stdout_bytes']==before and not receipt['stderr_bytes'] and not receipt['unconsumed_stdout_hex'],'Physical failure published partial/success output or wrong status')
        trace=(child.output/'syscalls.raw').read_text()
        need(re.search(system+r'\([^\n]+-1 '+error+r'[^\n]+INJECTED',trace),'Actual kernel fault missing')
        if system=='clock_gettime':
            need(len(re.findall(r'clock_gettime\(CLOCK_MONOTONIC,',trace))==2,'Clock fault occurred at the wrong checkpoint')
            need(not re.search(r'mprotect\(0x[0-9a-f]+, 65536,',trace),'Arithmetic ran after failed clock observation')
        controls.append({'name':name,'status':'PASS','process':receipt,'actual_kernel_fault':error,'real_host_exhaustion_claim':False})
    # Regression: the original checkpoint's cancellation/counter predicates
    # short-circuit before reading Instant. Arm a real later syscall fault and
    # require it never occurs after the local refusal condition is established.
    for kind,when,maximum in [('cancelled',2,16),('attempts',3,4),('cumulative',130,4096),('oversized',2,16)]:
        name='actual-'+kind+'-short-circuit-before-clock'
        child=TracedSession(builder.executable,output/name,injection='clock_gettime:error=EIO:when='+str(when))
        try:
            roster,budget=setup(child,maximum=maximum)
            if kind=='cancelled':
                need(child.request(9,a=budget)['status']==0,'Cancellation failed')
                need(child.request(10,a=budget)['status']==11,'Cancelled checkpoint did not short-circuit')
                need(child.request(12,a=roster,b=budget,arg=4,key=message,data=payload)['status']==11,'Cancelled reservation did not short-circuit')
                expected=(4,charged)
            elif kind=='attempts':
                need(child.request(12,a=roster,b=budget)['status']==7,'Exact attempt bound refused before original message error')
                need(child.request(12,a=roster,b=budget)['status']==11,'Exhausted reservation observed time')
                need(child.request(10,a=budget)['status']==11,'Exhausted checkpoint observed time')
                expected=(8,16304)
            elif kind=='cumulative':
                for _ in range(128):need(child.request(12,a=roster,b=budget,key=bytes(524288-8152))['status']==7,'Exact cumulative input bound differs')
                need(child.request(12,a=roster,b=budget)['status']==11,'Exceeded cumulative bytes observed time')
                need(child.request(10,a=budget)['status']==11,'Exceeded cumulative checkpoint observed time')
                expected=(516,67108864+8152)
            else:
                need(child.request(12,a=roster,b=budget,arg=7)['status']==11,'Oversized reservation observed time')
                need(child.request(10,a=budget)['status']==11,'Oversized reservation did not permanently cancel')
                need(child.request(12,a=roster,b=budget)['status']==11,'Cancelled saturated followup observed time')
                expected=(8,(1<<64)-1)
            need(bytes.fromhex(child.request(8,a=budget)['data_hex'])==struct.pack('<2Q',*expected),'Local refusal refunded actual counters')
            need(child.request(26)['status']==0,'Local refusal prevented clean close')
        finally:receipt=child.finish(allow_failure=not child.closed)
        need(receipt['exit_code']==0 and receipt['clean_close'] and receipt['cleanup'] is None,'Local refusal did not complete naturally')
        trace=(child.output/'syscalls.raw').read_text();clocks=len(re.findall(r'clock_gettime\(CLOCK_MONOTONIC,',trace))
        need(clocks==when-1 and 'INJECTED' not in trace,'Original local short-circuit performed unnecessary clock syscall')
        need(not re.search(r'mprotect\(0x[0-9a-f]+, 65536,',trace),'Arithmetic ran after local budget refusal')
        controls.append({'name':name,'status':'PASS','process':receipt,'actual_monotonic_calls':clocks,
            'armed_failing_syscall_number':when,'fault_was_reached':False,'original_local_refusal_precedes_time':True})
    save(output/'report.json',controls);return controls
