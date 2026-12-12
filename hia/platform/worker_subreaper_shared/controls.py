"""Owned actual threads and syscall notification controls, never a policy oracle."""
from pathlib import Path
import argparse
import ctypes
import errno
import fcntl
import json
import os
import select
import signal
import struct
import threading
import time
from hia.platform.worker_subreaper_shared import contract
from hia.platform.worker_subreaper_install.libc_profile import current_profile, require_process

LIBC=ctypes.CDLL(None,use_errno=True)
LIBC.mmap.restype=ctypes.c_void_p
LIBC.mmap.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_long]
LIBC.mprotect.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int]
LIBC.munmap.argtypes=[ctypes.c_void_p,ctypes.c_size_t]
LIBC.mincore.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p]
LIBC.syscall.restype=ctypes.c_long
LIBC.prctl.restype=ctypes.c_int


def require(value,message):
    if not value:raise ValueError(message)


def sealed(raw,label):
    fd=os.memfd_create(label,os.MFD_ALLOW_SEALING)
    position=0
    while position<len(raw):
        count=os.write(fd,raw[position:]);require(count>0,'Short held executable capture');position+=count
    os.fchmod(fd,0o500);fcntl.fcntl(fd,getattr(fcntl,'F_ADD_SEALS',1033),15)
    require(fcntl.fcntl(fd,getattr(fcntl,'F_GET_SEALS',1034))==15,'Held executable is not sealed')
    return fd


class Native:
    def __init__(self,path):
        raw=Path(path).read_bytes();contract.inspect_image(raw)
        self.fd=sealed(raw,'trnm-shared-install-'+contract.digest(raw))
        self.base=LIBC.mmap(None,len(raw),3,2,self.fd,0)
        require(self.base not in (None,2**64-1),'Actual private ELF mapping failed')
        require(LIBC.mprotect(self.base,contract.STATE,5)==0,'Actual RX code permission failed')
        self.install=ctypes.CFUNCTYPE(ctypes.c_uint64)(self.base+contract.ENTRIES['install'])
        self.snapshot=ctypes.CFUNCTYPE(ctypes.c_int64,ctypes.c_uint64,ctypes.c_void_p)(self.base+contract.ENTRIES['snapshot'])
        self.release=ctypes.CFUNCTYPE(ctypes.c_int64,ctypes.c_uint64)(self.base+contract.ENTRIES['release'])
        self.once_address=self.base+contract.STATE
        maps=Path('/proc/self/maps').read_text().splitlines()
        selected=[line for line in maps if self.base<=int(line.split('-',1)[0],16)<self.base+contract.IMAGE_BYTES]
        require(len(selected)==2 and selected[0].split()[1]=='r-xp' and selected[1].split()[1]=='rw-p',
                'Actual shared owner mapping permissions differ')
        self.mapping={'base':self.base,'once_address':self.once_address,'maps':selected,'seals':15}

    def call(self):
        target=ctypes.create_string_buffer(128)
        handle=self.install();require(handle<2**64-4095,'Native per-call mapping failed')
        require(self.snapshot(handle,target)==0,'Native owned result copy failed')
        return target.raw,handle

    def finish(self,rows):
        vector=ctypes.create_string_buffer(1)
        for row in rows:
            target=ctypes.create_string_buffer(128)
            require(self.snapshot(row['handle'],target)==0 and target.raw==row['raw'],
                    'Concurrent native call overwrote another owned result')
            ctypes.set_errno(0);before=LIBC.mincore(row['handle'],4096,vector);before_errno=ctypes.get_errno()
            require(before==0,'Returned native result has no actual mapping')
            released=self.release(row['handle']);require(released==0,'Native result release failed')
            ctypes.set_errno(0)
            after=LIBC.mincore(row['handle'],4096,vector);after_errno=ctypes.get_errno()
            require(after==-1 and after_errno==errno.ENOMEM,
                    'Native result mapping remained after release')
            row['lifetime']={'handle':row['handle'],'snapshot_after_hex':target.raw.hex(),
                             'mincore_before':[before,before_errno],'release':released,
                             'mincore_after':[after,after_errno]}


class Original:
    def __init__(self,path,expected):
        raw=Path(path).read_bytes();require(contract.digest(raw)==expected,'Actual original shared library differs')
        self.fd=sealed(raw,'trnm-shared-original-'+expected)
        self.library=ctypes.CDLL('/proc/self/fd/'+str(self.fd))
        self.install=self.library.trnm_original_install
        self.install.argtypes=[ctypes.c_void_p];self.install.restype=None
        self.once_address=None
        self.mapping=None

    def call(self):
        target=ctypes.create_string_buffer(128);self.install(target)
        return target.raw,None

    def finish(self,rows):
        require(all(row['handle'] is None for row in rows),'Original observer invented an owned native mapping')
        for row in rows:row['lifetime']=None


class Filter(ctypes.Structure):
    _fields_=[('code',ctypes.c_ushort),('jt',ctypes.c_ubyte),('jf',ctypes.c_ubyte),('k',ctypes.c_uint)]


class Program(ctypes.Structure):
    _fields_=[('length',ctypes.c_ushort),('filter',ctypes.POINTER(Filter))]


def install_filter(rows,flags=0):
    storage=(Filter*len(rows))(*(Filter(*row) for row in rows));program=Program(len(rows),storage)
    require(LIBC.prctl(38,1,0,0,0)==0,'Actual NO_NEW_PRIVS failed')
    result=LIBC.syscall(317,1,flags,ctypes.byref(program))
    require(result>=0,'Actual seccomp filter failed: '+str(ctypes.get_errno()))
    return result,b''.join(struct.pack('<HBBI',*row) for row in rows)


def fault_filter(kind,code):
    nr={'get':157,'pidfd':434,'wait':247,'open':257}[kind]
    if kind=='get':
        return [(0x20,0,0,0),(0x15,0,3,nr),(0x20,0,0,16),(0x15,0,1,37),
                (6,0,0,0x50000|code),(6,0,0,0x7fff0000)]
    return [(0x20,0,0,0),(0x15,0,1,nr),(6,0,0,0x50000|code),(6,0,0,0x7fff0000)]


class ActualSetPause:
    """Hold only a real initial SET, then continue that very kernel operation.

    No successful result is fabricated. A failure case uses the kernel's
    notification errno response. Sleeping futex evidence is read from only the
    owned worker threads while the actual initializer remains stopped.
    """
    def __init__(self,owner,worker_ids,error=0):
        self.owner=owner;self.worker_ids=worker_ids;self.error=error
        self.ready=threading.Event();self.done=threading.Event();self.errors=[];self.events=[];self.fd=None
        self.thread=threading.Thread(target=self.control,name='owned-set-controller')
        self.thread.start() # This controller is created before the filter.

    def attach(self):
        rows=[(0x20,0,0,0),(0x15,0,5,157),(0x20,0,0,16),(0x15,0,3,36),
              (0x20,0,0,24),(0x15,0,1,os.getpid()),(6,0,0,0x7fc00000),(6,0,0,0x7fff0000)]
        self.fd,self.filter_raw=install_filter(rows,8)
        self.ready.set()

    def response(self,identifier):
        raw=struct.pack('<QqiI',identifier,0,-self.error,0 if self.error else 1)
        fcntl.ioctl(self.fd,0xc0182101,raw)
        return raw

    def blocked_worker(self,initializer):
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            for tid in tuple(self.worker_ids):
                if tid==initializer:continue
                root=Path('/proc/self/task')/str(tid)
                try:
                    raw=(root/'syscall').read_bytes();stat=(root/'stat').read_bytes()
                except FileNotFoundError:continue
                words=raw.split()
                if len(words)<7 or words[0]!=b'202':continue
                address,operation,expected=(int(value,0) for value in words[1:4])
                state=stat.rsplit(b')',1)[1].split()[0]
                if operation!=137 or expected!=5 or state!=b'S':continue
                if self.owner.once_address is not None and address!=self.owner.once_address:continue
                return {'tid':tid,'syscall_raw':raw.decode('ascii'),'stat_raw_hex':stat.hex(),
                        'address':address,'operation':operation,'expected':expected,'state':'S'}
            time.sleep(.001)
        raise ValueError('Actual stopped initializer did not create a kernel-sleeping Once contender')

    def control(self):
        pending=None
        try:
            require(self.ready.wait(5),'Listener was not installed')
            poll=select.poll();poll.register(self.fd,select.POLLIN)
            while not self.done.is_set():
                if not poll.poll(50):continue
                incoming=bytearray(80);fcntl.ioctl(self.fd,0xc0502100,incoming,True)
                identifier,tid,flags,nr,arch,ip,*args=struct.unpack('<QIIiIQ6Q',incoming)
                pending=identifier
                require(nr==157 and args[0]==36 and args[1]==os.getpid() and flags==0,
                        'Unexpected actual syscall notification')
                require(not self.events,'More than one actual initial SET was attempted')
                blocked=self.blocked_worker(tid)
                response=self.response(identifier);pending=None
                self.events.append({'request_hex':incoming.hex(),'response_hex':response.hex(),
                                    'initializer_tid':tid,'syscall':nr,'arguments':args,
                                    'action':'ERRNO' if self.error else 'CONTINUE','errno':self.error,
                                    'blocked_worker':blocked})
        except BaseException as error:
            self.errors.append(repr(error))
            if pending is not None:
                try:self.response(pending)
                except OSError:pass
            if self.fd is not None:
                try:os.close(self.fd)
                except OSError:pass
                self.fd=None

    def close(self):
        self.done.set();self.thread.join(5)
        require(not self.thread.is_alive(),'Owned notification controller did not stop')
        if self.fd is not None:os.close(self.fd);self.fd=None
        require(not self.errors,'Actual syscall pause failed: '+repr(self.errors))
        require(len(self.events)==1,'Missing actual first SET notification')


def fields(raw):
    require(len(raw)==128 and raw[:12]==b'WSHC0001\1\0\0\0','Incomplete actual installation observation')
    u32=lambda at:struct.unpack_from('<I',raw,at)[0]
    u64=lambda at:struct.unpack_from('<Q',raw,at)[0]
    return {'failed':u32(12),'stage':u32(16),'detail':u32(20),'cache':u32(24),'cache_errno':u32(28),
            'ordinal':u64(32),'set_attempts':u64(40),'property':u32(52),'reader_kind':u32(76),
            'reader_detail':u32(80),'wait_return':struct.unpack_from('<q',raw,112)[0],
            'actual_once_waits':u64(120)}


def fd_names():
    return sorted(p.name for p in Path('/proc/self/fd').iterdir())


def concurrent(owner,count,worker_ids,fault=None):
    barrier=threading.Barrier(count);rows=[];errors=[]
    def invoke(index):
        try:
            barrier.wait();worker_ids.append(threading.get_native_id())
            installed=None
            if fault is not None and index==0:
                _,installed=install_filter(fault_filter(*fault))
            raw,handle=owner.call()
            rows.append({'index':index,'tid':threading.get_native_id(),'raw':raw,'handle':handle,
                         'fault_hex':None if installed is None else installed.hex()})
        except BaseException as error:errors.append(repr(error))
    threads=[threading.Thread(target=invoke,args=(index,)) for index in range(count)]
    for thread in threads:thread.start()
    for thread in threads:thread.join(8);require(not thread.is_alive(),'Owned install thread did not return')
    require(not errors and len(rows)==count,'Actual original/native install calls failed: '+repr(errors))
    owner.finish(rows)
    return sorted(rows,key=lambda row:row['index'])


def run(backend,artifact,original_sha256,scenario,directory):
    directory=Path(directory);directory.mkdir(parents=True)
    selected_libc=current_profile()
    owner=Native(artifact) if backend=='native' else Original(artifact,original_sha256)
    require_process(os.getpid(),selected_libc)
    before=fd_names();worker_ids=[];phases=[]
    signal.signal(signal.SIGALRM,lambda *_:os._exit(124));signal.setitimer(signal.ITIMER_REAL,20)
    pause=ActualSetPause(owner,worker_ids,13 if scenario in ('failed-set','failed-cache-fork') else 0)
    pause.attach()
    fault={'thread-get-fault':('get',13),'thread-pidfd-fault':('pidfd',13),
           'thread-wait-fault':('wait',4),'thread-open-fault':('open',13)}.get(scenario)
    phases.append(('contended',concurrent(owner,16,worker_ids,fault)))
    pause.close()
    if scenario=='disabled-after-install':
        require(LIBC.prctl(36,0,0,0,0)==0,'Actual property disable failed')
        phases.append(('disabled',concurrent(owner,8,worker_ids)))
        require(LIBC.prctl(36,2 if os.getpid()!=2 else 3,0,0,0)==0,'Actual property recovery failed')
        phases.append(('recovered',concurrent(owner,8,worker_ids)))
    elif scenario in ('failed-set','failed-cache-fork'):
        require(LIBC.prctl(36,2 if os.getpid()!=2 else 3,0,0,0)==0,'Actual property enable after cached failure failed')
        phases.append(('enabled-but-cached',concurrent(owner,8,worker_ids)))
    elif scenario in ('thread-get-fault','thread-pidfd-fault','thread-wait-fault','thread-open-fault'):
        phases.append(('fresh-unfiltered-callers',concurrent(owner,8,worker_ids)))
    else:
        require(scenario in ('success','fork-after-complete'),'Unknown complete original scenario')
    fork_receipt=None
    if scenario in ('fork-after-complete','failed-cache-fork'):
        read,write=os.pipe();pid=os.fork()
        if pid==0:
            signal.setitimer(signal.ITIMER_REAL,10)
            os.close(read);child_before=fd_names();raw,handle=owner.call();row={'raw':raw,'handle':handle}
            owner.finish([row]);child_after=fd_names();require(child_before==child_after,'Fork child leaked descriptors')
            report={'raw_hex':raw.hex(),'lifetime':row['lifetime'],'before_fds':child_before,'after_fds':child_after}
            payload=(json.dumps(report,sort_keys=True)+'\n').encode()
            require(len(payload)<4096 and os.write(write,payload)==len(payload),'Short child observation')
            os.close(write);os._exit(0)
        os.close(write);payload=b''
        while True:
            part=os.read(read,4096)
            if not part:break
            payload+=part;require(len(payload)<4096,'Oversized child observation')
        os.close(read);waited,status=os.waitpid(pid,0);require(waited==pid and status==0,'Owned fork child failed')
        child=json.loads(payload);raw=bytes.fromhex(child['raw_hex'])
        (directory/'fork-child.stdout.raw').write_bytes(payload)
        fork_receipt={'pid':pid,'waited_pid':waited,'wait_status':status,'child':child,'child_watchdog_seconds':10}
        phases.append(('fork-child',[{'index':0,'tid':pid,'raw':raw,'handle':None,'fault_hex':None,
                                      'lifetime':child['lifetime']}]))
        phases.append(('parent-preserved',concurrent(owner,8,worker_ids)))
    after=fd_names();require(before==after,'Actual install leaked descriptors')
    summary=[]
    for phase,rows in phases:
        values=[]
        for row in rows:
            name=f'{phase}-{row["index"]:02d}.raw';(directory/name).write_bytes(row['raw'])
            values.append({'index':row['index'],'tid':row['tid'],'raw':name,'observation':fields(row['raw']),
                           'fault_hex':row['fault_hex'],'lifetime':row['lifetime']})
        summary.append({'name':phase,'rows':values})
    require_process(os.getpid(),selected_libc)
    report={'status':'PASS','backend':backend,'scenario':scenario,'phases':summary,'before_fds':before,
            'libc_profile':selected_libc,
            'after_fds':after,'actual_set_pause':pause.events,'initial_filter_hex':pause.filter_raw.hex(),
            'pid':os.getpid(),'mapping':owner.mapping,'fork':fork_receipt,
            'owned_result_lifetimes_checked':backend=='native','business_outcomes_supplied_by_host':False,
            'kernel_success_injected':False,'external_operation_timeout_seconds':20}
    (directory/'report.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
    signal.setitimer(signal.ITIMER_REAL,0);return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend',choices=('original','native'),required=True)
    parser.add_argument('--artifact',type=Path,required=True)
    parser.add_argument('--original-sha256',default='')
    parser.add_argument('--scenario',required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();report=run(args.backend,args.artifact,args.original_sha256,args.scenario,args.output)
    print(json.dumps({'status':report['status'],'backend':args.backend,'scenario':args.scenario,
                      'phases':[row['name'] for row in report['phases']]},sort_keys=True))
