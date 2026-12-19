"""Actual-kernel journal controls; successful syscall results are never fabricated."""
from pathlib import Path
import argparse
import array
import ctypes as C
import errno
import fcntl
import hashlib
import json
import os
import re
import resource
import select
import signal
import socket
import stat
import struct
import subprocess
import sys
import time

LIBC=C.CDLL(None,use_errno=True)
LIBC.syscall.restype=C.c_long
LIBC.prctl.restype=C.c_int
NR={0:'read',1:'write',3:'close',5:'fstat',7:'poll',72:'fcntl',74:'fsync',82:'rename',87:'unlink',202:'futex',257:'openat',262:'newfstatat',318:'getrandom',332:'statx'}
SCENARIOS=(
 'success','empty-data','filename-before-entropy','nul-after-entropy',
 'cold-enosys','cold-eperm','cold-eio','cold-eintr',
 'warm-enosys','warm-eperm','fill-eintr','fill-eio',
 'fallback-cached','fallback-init-eacces-retry','fallback-read-eintr','fallback-read-eio-warm',
 'open-eacces','open-eintr','open-collision','write-eintr','write-eio','write-short-efbig',
 'file-sync-eintr','file-sync-eio','named-first-eio','named-fd-eio',
 'named-first-replaced','named-first-directory','named-first-directory-fd-eio',
 'rename-eintr','rename-eio','named-second-eio','named-second-replaced',
 'parent-open-eacces','parent-open-eintr','parent-sync-eio','parent-sync-eintr',
 'cleanup-error-suppressed','temporary-close-eio','parent-close-eio',
)
REQUIRED_INJECTIONS={
 'cold-enosys':{'cold-probe'},'cold-eperm':{'cold-probe'},'cold-eio':{'cold-probe'},'cold-eintr':{'cold-probe'},
 'warm-enosys':{'warm-fill'},'warm-eperm':{'warm-fill'},'fill-eintr':{'fill'},'fill-eio':{'fill'},
 'fallback-cached':{'cold-probe'},'fallback-init-eacces-retry':{'cold-probe','fallback-open'},
 'fallback-read-eintr':{'cold-probe','fallback-read'},'fallback-read-eio-warm':{'cold-probe','fallback-read'},
 'open-eacces':{'open'},'open-eintr':{'open'},'open-collision':{'collision'},
 'write-eintr':{'write'},'write-eio':{'write'},'file-sync-eintr':{'file-sync'},'file-sync-eio':{'file-sync'},
 'named-first-eio':{'named-first'},'named-fd-eio':{'named-fd'},
 'named-first-replaced':{'replacement'},'named-first-directory':{'replacement'},
 'named-first-directory-fd-eio':{'replacement','named-fd'},'rename-eintr':{'rename'},'rename-eio':{'rename'},
 'named-second-eio':{'named-second'},'named-second-replaced':{'replacement'},
 'parent-open-eacces':{'parent-open'},'parent-open-eintr':{'parent-open'},
 'parent-sync-eio':{'parent-sync'},'parent-sync-eintr':{'parent-sync'},
 'cleanup-error-suppressed':{'write','cleanup'},'temporary-close-eio':{'temporary-close'},'parent-close-eio':{'parent-close'},
}
EXPECTED_STATUSES={case:[0] for case in SCENARIOS}
EXPECTED_STATUSES.update({
 'filename-before-entropy':[(3<<32)|11],'nul-after-entropy':[(3<<32)|6],
 'cold-eio':[0,0],'cold-eintr':[0,0],'warm-enosys':[0,(7<<32)|38,0],'warm-eperm':[0,(7<<32)|1,0],
 'fill-eio':[(7<<32)|5,0],'fallback-cached':[0,0],
 'fallback-init-eacces-retry':[(7<<32)|13,0],'fallback-read-eio-warm':[(7<<32)|5,0],
 'open-eacces':[(1<<32)|13],'open-collision':[(1<<32)|17],'write-eio':[(1<<32)|5],
 'write-short-efbig':[(1<<32)|27],'file-sync-eio':[(1<<32)|5],
 'named-first-eio':[(1<<32)|5],'named-fd-eio':[(1<<32)|5],
 'named-first-replaced':[(3<<32)|4],'named-first-directory':[(3<<32)|3],
 'named-first-directory-fd-eio':[(1<<32)|5],'rename-eintr':[(1<<32)|4],'rename-eio':[(1<<32)|5],
 'named-second-eio':[(1<<32)|5],'named-second-replaced':[(3<<32)|4],
 'parent-open-eacces':[(1<<32)|13],'parent-sync-eio':[(1<<32)|5],'cleanup-error-suppressed':[(1<<32)|5],
})


def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(path,value):Path(path).write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')


class Filter(C.Structure):
    _fields_=[('code',C.c_ushort),('jt',C.c_ubyte),('jf',C.c_ubyte),('k',C.c_uint)]
class Program(C.Structure):
    _fields_=[('length',C.c_ushort),('filter',C.POINTER(Filter))]
class DlInfo(C.Structure):
    _fields_=[('filename',C.c_char_p),('base',C.c_void_p),('symbol',C.c_char_p),('address',C.c_void_p)]


def install():
    rows=[(0x20,0,0,4),(0x15,1,0,0xc000003e),(6,0,0,0x80000000),(0x20,0,0,0)]
    for n in sorted(NR):rows += [(0x15,0,1,n),(6,0,0,0x7fc00000)]
    rows += [(6,0,0,0x7fff0000)]
    entries=(Filter*len(rows))(*(Filter(*r) for r in rows));p=Program(len(rows),entries)
    assert LIBC.prctl(38,1,0,0,0)==0
    fd=LIBC.syscall(317,1,8,C.byref(p));assert fd>=0,C.get_errno()
    return int(fd),b''.join(struct.pack('<HBBI',*r)for r in rows)


def child(sockfd,library,config):
    config=json.loads(Path(config).read_bytes());s=socket.socket(fileno=sockfd)
    image=Path(library).read_bytes();assert sha(image)==config['artifact_sha256']
    imagefd=os.memfd_create('trnm-journal-write-'+config['backend'],os.MFD_ALLOW_SEALING)
    position=0
    while position<len(image):
        count=os.write(imagefd,image[position:]);assert count>0;position+=count
    os.fchmod(imagefd,0o500);fcntl.fcntl(imagefd,getattr(fcntl,'F_ADD_SEALS',1033),15)
    assert fcntl.fcntl(imagefd,getattr(fcntl,'F_GET_SEALS',1034))==15
    lib=C.CDLL('/proc/self/fd/'+str(imagefd))
    fn=getattr(lib,'trnm_original_journal_atomic_write_v1' if config['backend']=='original'
               else 'trnm_worker_journal_atomic_write_v1')
    fn.argtypes=[C.c_void_p,C.c_uint64,C.c_void_p,C.c_uint64];fn.restype=C.c_uint64
    getrandom_address=C.cast(LIBC.getrandom,C.c_void_p).value
    dl=LIBC.dladdr;dl.argtypes=[C.c_void_p,C.POINTER(DlInfo)];dl.restype=C.c_int
    info=DlInfo();assert dl(getrandom_address,C.byref(info))!=0
    resolved=os.fsdecode(info.filename);runtime_maps=Path('/proc/self/maps').read_text().splitlines()
    libc_paths={line.split()[-1] for line in runtime_maps if line.split()[-1].endswith('/libc.so.6')}
    assert len(libc_paths)==1
    libc_path=libc_paths.pop();LIBC.gnu_get_libc_version.restype=C.c_char_p
    runtime={'libc_version':LIBC.gnu_get_libc_version().decode(),'libc_path':libc_path,
             'libc_sha256':sha(Path(libc_path).read_bytes()),'getrandom_address':getrandom_address,
             'getrandom_provider':resolved,'provider_sha256':sha(Path(resolved).read_bytes()),
             'symbol':None if info.symbol is None else info.symbol.decode(),
             'provider_base':info.base,'provider_symbol_address':info.address,
             'runtime_maps':[line for line in runtime_maps if libc_path in line or resolved in line or '/memfd:trnm-journal-write-' in line],
             'image_seals':15,'image_sha256':sha(image),
             'callable_address':C.cast(fn,C.c_void_p).value}
    inputs=[]
    for row in config['calls']:
        path=bytes.fromhex(row['path_hex']);data=bytes.fromhex(row['data_hex'])
        inputs.append((C.create_string_buffer(path),len(path),C.create_string_buffer(data),len(data)))
    if config['scenario']=='write-short-efbig':
        signal.signal(signal.SIGXFSZ,signal.SIG_IGN);resource.setrlimit(resource.RLIMIT_FSIZE,(7,7))
    listener,raw=install()
    s.sendmsg([b'L'+raw],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,array.array('i',[listener]))])
    # Retain the child's listener until process exit; closing it would add a
    # controlled close before the observed original/native operation.
    values=[]
    for i,args in enumerate(inputs):
        s.send(b'B'+struct.pack('<I',i));assert s.recv(1)==b'A'
        status=int(fn(*args));values.append(status)
        s.send(b'E'+struct.pack('<IQ',i,status));assert s.recv(1)==b'A'
    s.send(b'D');assert s.recv(1)==b'A'
    os.write(1,json.dumps({'statuses':values,'listener_fd':listener,'runtime':runtime},sort_keys=True).encode()+b'\n')
    os._exit(0)


def read_cstring(memory,address):
    if address==0:return None
    raw=os.pread(memory,4096,address)
    end=raw.find(b'\0');assert end>=0,'unterminated observed syscall path'
    return raw[:end]


def fd_info(pid,fd):
    p=Path('/proc')/str(pid)/'fd'/str(fd)
    try:
        raw=os.readlink(os.fsencode(p));st=os.stat(p)
        return {'path_hex':raw.hex(),'mode':st.st_mode,'size':st.st_size,'dev':st.st_dev,'ino':st.st_ino}
    except FileNotFoundError:return None


def run_one(library,backend,scenario,directory,provider=None):
    directory=Path(directory);directory.mkdir(mode=0o700,parents=True,exist_ok=False)
    fixture=directory/'fixture';fixture.mkdir(mode=0o700)
    calls=3 if scenario in ('warm-enosys','warm-eperm') else 2 if scenario in (
        'fallback-cached','fallback-init-eacces-retry','fallback-read-eio-warm','cold-eio','cold-eintr','fill-eio') else 1
    rows=[]
    for i in range(calls):
        p=fixture/('journal'+str(i));p.write_bytes(b'old-original-destination\n');p.chmod(0o600)
        path=os.fsencode(p);data=b'new-journal-payload-data\n'
        if scenario=='empty-data':data=b''
        if scenario=='filename-before-entropy':path=b'/'
        if scenario=='nul-after-entropy':path+=b'\0bad'
        rows.append({'path_hex':path.hex(),'data_hex':data.hex()})
    config={'backend':backend,'scenario':scenario,'calls':rows,'artifact_sha256':sha(Path(library).read_bytes())};save(directory/'config.json',config)
    left,right=socket.socketpair(socket.AF_UNIX,socket.SOCK_DGRAM)
    argv=[str(Path(sys.executable).resolve()),'-B',str(Path(__file__).resolve()),'--child',str(right.fileno()),str(library),str(directory/'config.json')]
    started=time.monotonic()
    environment={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}
    if provider:environment['LD_PRELOAD']=str(Path(provider).resolve(strict=True))
    process=subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,stdin=subprocess.DEVNULL,
        pass_fds=(right.fileno(),),env=environment,cwd=fixture)
    right.close();left.settimeout(5);listener=None;memory=None;events=[];messages=[];phase=-1;injected={};ended=[]
    expected_old=b'old-original-destination\n';frozen_library=Path(library).read_bytes()
    def once(key,value):
        if injected.get(key,0):return 0
        injected[key]=1;return value
    def decide(row,path,fd):
        nr=row['number'];args=row['args'];mode=fd['mode'] if fd else 0
        is_temp=path is not None and path.startswith(os.fsencode(fixture)+b'/.journal') and path.endswith(b'.tmp')
        is_destination=path is not None and path in [bytes.fromhex(r['path_hex'])for r in rows]
        fdpath=bytes.fromhex(fd['path_hex']) if fd else b''
        is_file=stat.S_ISREG(mode) and fdpath.startswith(os.fsencode(fixture))
        is_directory=stat.S_ISDIR(mode) and fdpath==os.fsencode(fixture)
        if phase<0 or phase>=calls:return 0
        if nr==318:
            if args[1]==0 and scenario in ('cold-enosys','cold-eperm','cold-eio','cold-eintr'):
                return once('cold-probe',{'cold-enosys':38,'cold-eperm':1,'cold-eio':5,'cold-eintr':4}[scenario])
            if args[1]==0 and scenario.startswith('fallback-'):return once('cold-probe',38)
            if args[1]>0 and phase==1 and scenario in ('warm-enosys','warm-eperm'):
                return once('warm-fill',38 if scenario=='warm-enosys' else 1)
            if args[1]>0 and scenario in ('fill-eintr','fill-eio'):
                return once('fill',4 if scenario=='fill-eintr' else 5)
        if nr==0 and fdpath==b'/dev/urandom':
            if scenario=='fallback-read-eintr':return once('fallback-read',4)
            if scenario=='fallback-read-eio-warm':return once('fallback-read',5)
        if nr==257:
            if path==b'/dev/random' and scenario=='fallback-init-eacces-retry':return once('fallback-open',13)
            if is_temp:
                if scenario=='open-eacces':return once('open',13)
                if scenario=='open-eintr':return once('open',4)
                if scenario=='open-collision' and not injected.get('collision'):
                    injected['collision']=1
                    f=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC,0o600)
                    os.write(f,b'actual-competing-file\n');os.close(f);row['mutation']='created-real-collision'
            if path==os.fsencode(fixture):
                if scenario=='parent-open-eacces':return once('parent-open',13)
                if scenario=='parent-open-eintr':return once('parent-open',4)
        if nr==1 and is_file:
            if scenario=='write-eintr':return once('write',4)
            if scenario in ('write-eio','cleanup-error-suppressed'):return once('write',5)
        if nr==74 and is_file:
            if scenario=='file-sync-eintr':return once('file-sync',4)
            if scenario=='file-sync-eio':return once('file-sync',5)
        if nr==74 and is_directory:
            if scenario=='parent-sync-eintr':return once('parent-sync',4)
            if scenario=='parent-sync-eio':return once('parent-sync',5)
        if nr==332:
            if is_temp and scenario=='named-first-eio':return once('named-first',5)
            if args[2]==0x1000 and is_file and scenario in ('named-fd-eio','named-first-directory-fd-eio'):
                return once('named-fd',5)
            if is_destination and scenario=='named-second-eio':return once('named-second',5)
            replace=(is_temp and scenario in ('named-first-replaced','named-first-directory','named-first-directory-fd-eio')) or (is_destination and scenario=='named-second-replaced')
            if replace and not injected.get('replacement'):
                injected['replacement']=1;os.rename(path,path+b'.retained')
                if 'directory' in scenario:os.mkdir(path,0o700);row['mutation']='real-directory-replacement'
                else:
                    f=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC,0o600);os.write(f,b'actual-new-inode\n');os.close(f);row['mutation']='real-file-replacement'
        if nr==82:
            if scenario=='rename-eintr':return once('rename',4)
            if scenario=='rename-eio':return once('rename',5)
        if nr==87 and scenario=='cleanup-error-suppressed':return once('cleanup',13)
        if nr==3:
            if is_file and scenario=='temporary-close-eio':return once('temporary-close',5)
            if is_directory and scenario=='parent-close-eio':return once('parent-close',5)
        return 0
    try:
        message,ancillary,_,_=left.recvmsg(16384,socket.CMSG_SPACE(4));assert message.startswith(b'L')
        assert len(ancillary)==1 and ancillary[0][:2]==(socket.SOL_SOCKET,socket.SCM_RIGHTS)
        descriptors=array.array('i');descriptors.frombytes(ancillary[0][2][:4]);assert len(descriptors)==1
        listener=descriptors[0];filter_raw=message[1:];memory=os.open('/proc/'+str(process.pid)+'/mem',os.O_RDONLY|os.O_CLOEXEC)
        deadline=started+20
        while process.poll() is None and time.monotonic()<deadline:
            ready=select.select([left,listener],[],[],.02)[0]
            if left in ready:
                msg=left.recv(128);messages.append(msg.hex())
                if msg[:1]==b'B':phase=struct.unpack('<I',msg[1:])[0]
                elif msg[:1]==b'E':
                    i,status=struct.unpack('<IQ',msg[1:]);assert i==phase
                    facts=[]
                    for d in sorted((Path('/proc')/str(process.pid)/'fd').iterdir(),key=lambda p:int(p.name)):
                        fact=fd_info(process.pid,int(d.name))
                        if fact and (bytes.fromhex(fact['path_hex']).startswith(os.fsencode(fixture)) or bytes.fromhex(fact['path_hex'])==b'/dev/urandom'):facts.append({'fd':int(d.name),**fact})
                    ended.append({'call':phase,'status':status,'actual_fds':facts})
                elif msg==b'D':phase=calls
                else:raise AssertionError(('control message',msg))
                left.send(b'A')
            if listener not in ready:continue
            if process.poll() is not None:break
            incoming=bytearray(80)
            try:fcntl.ioctl(listener,0xc0502100,incoming,True)
            except OSError as e:
                if e.errno in (errno.ENOENT,errno.EINTR):continue
                raise
            ident,pid,flags,nr,arch,ip,*args=struct.unpack('<QIIiIQ6Q',incoming)
            assert pid==process.pid and flags==0 and nr in NR and arch==0xc000003e
            path=None
            if nr in (257,262,332):path=read_cstring(memory,args[1])
            elif nr in (82,87):path=read_cstring(memory,args[0])
            fd=None
            if nr in (0,1,3,5,72,74) or nr==332 and args[2]==0x1000:fd=fd_info(pid,args[0])
            row={'phase':phase,'number':nr,'name':NR[nr],'args':args,'request_hex':incoming.hex(),
                 'path_hex':None if path is None else path.hex(),'fd':fd}
            if nr==202:
                row['futex_word_before']=struct.unpack('<i',os.pread(memory,4,args[0]))[0]
            if nr==7:
                pollraw=os.pread(memory,8,args[0]);pollfd,pollevents,pollrevents=struct.unpack('<ihh',pollraw)
                row['pollfd_before']={'fd':pollfd,'events':pollevents,'revents':pollrevents,'actual_fd':fd_info(pid,pollfd)}
            if nr==82:row['rename_destination_hex']=read_cstring(memory,args[1]).hex()
            error=decide(row,path,fd)
            assert 0<=error<=4095
            response=struct.pack('<QqiI',ident,0,-error,0 if error else 1)
            fcntl.ioctl(listener,0xc0182101,response)
            row.update(errno=error,continue_actual_io=not bool(error),response_hex=response.hex())
            events.append(row)
        if process.poll() is None:process.kill();process.wait(timeout=3);timed=True
        else:timed=False
        stdout,stderr=process.communicate(timeout=3)
        (directory/'stdout.raw').write_bytes(stdout);(directory/'stderr.raw').write_bytes(stderr)
        content=[]
        for p in sorted(fixture.iterdir()):
            st=p.lstat();content.append({'name_hex':os.fsencode(p.name).hex(),'mode':stat.S_IFMT(st.st_mode)|stat.S_IMODE(st.st_mode),'bytes':st.st_size,
                 'data_hex':p.read_bytes().hex() if p.is_file() else None})
        required=REQUIRED_INJECTIONS.get(scenario,set())
        report={'schema':'trnm.worker-journal-write-notify.v1','backend':backend,'scenario':scenario,
            'argv':argv,'artifact_sha256':sha(frozen_library),'exit_code':process.returncode,'timed_out':timed,
            'seconds':time.monotonic()-started,'filter_hex':filter_raw.hex(),'events':events,'messages':messages,
            'injections':injected,'ended_calls':ended,'final_directory':content,'stdout_sha256':sha(stdout),
            'stderr_sha256':sha(stderr),'successful_io_fabricated':False,'claim':'bounded actual-kernel observation; full qualification is a separate gate',
            'required_injections':sorted(required),'control_reached':required<=set(injected),
            'platform_provider':None if not provider else {'path':str(provider),'sha256':sha(Path(provider).read_bytes()),'behavior':'transparent real SYS_getrandom forwarding; no fabricated return'}}
        save(directory/'report.json',report)
        assert process.returncode==0 and not timed and not stderr,report
        assert report['control_reached'],('requested errno control was not reached',scenario,report['required_injections'],injected)
        parsed=json.loads(stdout);assert parsed['statuses']==[r['status']for r in ended]
        assert parsed['statuses']==EXPECTED_STATUSES[scenario],(scenario,parsed['statuses'],EXPECTED_STATUSES[scenario])
        if scenario=='write-short-efbig':
            writes=[e for e in events if e['phase']==0 and e['number']==1 and e['fd'] and stat.S_ISREG(e['fd']['mode'])]
            assert len(writes)==2 and [e['args'][2]for e in writes]==[25,18] and writes[1]['fd']['size']==7
            assert all(e['continue_actual_io'] for e in writes),'short-write result was fabricated'
        return report
    except BaseException as error:
        save(directory/'controller-failure.json',{'error':repr(error),'events':events,'messages':messages,'injections':injected})
        raise
    finally:
        if process.poll() is None:process.kill();process.wait(timeout=3)
        for fd in (listener,memory):
            if fd is not None:os.close(fd)
        left.close()


def comparable(report):
    def normalize(path):
        if path is None:return None
        path=bytes.fromhex(path)
        if b'/fixture/' in path:path=path.split(b'/fixture/',1)[1]
        elif path.endswith(b'/fixture'):path=b'<directory>'
        return re.sub(rb'\.[a-f0-9]{32}\.tmp',b'.<entropy>.tmp',path).hex()
    names=[]
    for row in report['final_directory']:
        name=bytes.fromhex(row['name_hex']);name=re.sub(rb'\.[a-f0-9]{32}\.tmp',b'.<entropy>.tmp',name)
        names.append({**row,'name_hex':name.hex()})
    fds=[]
    for row in report['ended_calls']:
        facts=[]
        for f in row['actual_fds']:
            path=bytes.fromhex(f['path_hex'])
            if path==b'/dev/urandom':tail=path
            else:tail=path.split(b'/fixture/',1)[-1] if b'/fixture/' in path else b'<directory>'
            tail=re.sub(rb'\.[a-f0-9]{32}\.tmp',b'.<entropy>.tmp',tail)
            facts.append({'name':tail.hex(),'mode':stat.S_IFMT(f['mode']),'bytes':f['size']})
        fds.append({'status':row['status'],'fds':sorted(facts,key=lambda r:json.dumps(r,sort_keys=True))})
    trace=[]
    for e in report['events']:
        if e['phase']<0 or e['phase']>=len(report['ended_calls']):continue
        nr=e['number'];args=e['args'];path=normalize(e['path_hex']);fdpath=normalize(e['fd']['path_hex']) if e['fd'] else None
        row=[e['phase'],e['name'],e['errno']]
        if nr==318:row += [args[1],args[2]]
        elif nr==257:row += [path,args[2],args[3] if args[2]&0x40 else None]
        elif nr in (0,1):row += [fdpath,args[2]]
        elif nr in (3,5,74):row += [fdpath]
        elif nr==72:row += [fdpath,args[1]]
        elif nr in (262,332):row += [fdpath if path=='' else path,args[2] if nr==332 else args[3]]
        elif nr==82:row += [path,normalize(e['rename_destination_hex'])]
        elif nr==87:row += [path]
        elif nr==202:row += [args[1]&0xffffffff,args[2]&0xffffffff]
        elif nr==7:row += [args[1],args[2]&0xffffffff]
        else:raise AssertionError(e)
        trace.append(row)
    return {'statuses':[r['status']for r in report['ended_calls']],'directory':names,'fds':fds,'injections':report['injections'],'ordered_calls':trace}


if __name__=='__main__':
    if sys.argv[1:2]==['--child']:child(int(sys.argv[2]),sys.argv[3],sys.argv[4]);raise SystemExit
    p=argparse.ArgumentParser();p.add_argument('--native',type=Path,required=True);p.add_argument('--original',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--case',action='append');p.add_argument('--provider',type=Path);a=p.parse_args()
    a.output.mkdir(mode=0o700,parents=True,exist_ok=False);summary=[]
    for case in a.case or SCENARIOS:
        assert case in SCENARIOS
        native=run_one(a.native,'native',case,a.output/case/'native',a.provider)
        row={'scenario':case,'native':comparable(native)}
        if a.original:
            original=run_one(a.original,'original',case,a.output/case/'original',a.provider);row['original']=comparable(original)
            row['equal']=row['native']==row['original']
        summary.append(row);save(a.output/'summary.json',summary)
        print(json.dumps({'case':case,'statuses':row['native']['statuses'],'injections':row['native']['injections'],'equal':row.get('equal')},sort_keys=True),flush=True)
        if a.original:assert row['equal'],row
