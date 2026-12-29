"""New-epoch runtime of unchanged original concurrency controllers.

Only the image admission, source namespace and exact libc observation differ.
The prior complete Once/thread/fork/fault controller functions remain unedited.
"""
from pathlib import Path
import argparse
import ctypes
import errno
import json
import os
import signal
import struct
import sys
import threading

from hia.platform.worker_subreaper_shared import controls as prior
from hia.platform.worker_subreaper_consumer_v1 import libc_profile

LIBC=prior.LIBC
require=prior.require
Original=prior.Original
ActualSetPause=prior.ActualSetPause
concurrent=prior.concurrent
fd_names=prior.fd_names


class Native(prior.Native):
    def __init__(self,path):
        raw=Path(path).read_bytes()
        require(len(raw)==40960 and prior.contract.digest(raw)==
                "e50758cddb89b92be9123ad4a1b31255f6befc583d571efda43695e449e49cea",
                "Complete new ordinary image differs")
        require(raw[36864:]==b"\3"+bytes(4095),"Native Once initial state differs")
        self.fd=prior.sealed(raw,"trnm-ordinary-install-"+prior.contract.digest(raw))
        self.base=LIBC.mmap(None,len(raw),3,2,self.fd,0)
        require(self.base not in (None,2**64-1),"Actual private ordinary ELF mapping failed")
        require(LIBC.mprotect(self.base,36864,5)==0,"Actual ordinary RX permission failed")
        self.install=ctypes.CFUNCTYPE(ctypes.c_uint64)(self.base+744)
        self.snapshot=ctypes.CFUNCTYPE(ctypes.c_int64,ctypes.c_uint64,ctypes.c_void_p)(self.base+1768)
        self.release=ctypes.CFUNCTYPE(ctypes.c_int64,ctypes.c_uint64)(self.base+2024)
        self.once_address=self.base+36864
        selected=[line for line in Path("/proc/self/maps").read_text().splitlines()
                  if self.base<=int(line.split("-",1)[0],16)<self.base+40960]
        require(len(selected)==2 and selected[0].split()[1]=="r-xp" and selected[1].split()[1]=="rw-p",
                "Actual owner W^X mapping differs")
        self.mapping={"base":self.base,"once_address":self.once_address,"maps":selected,"seals":15}


def fields(raw):
    require(len(raw)==128 and raw[:12] in (b'WSHC0001\1\0\0\0',b'WSCO0001\1\0\0\0'),'Incomplete actual installation observation')
    u32=lambda at:struct.unpack_from('<I',raw,at)[0]
    u64=lambda at:struct.unpack_from('<Q',raw,at)[0]
    return {'failed':u32(12),'stage':u32(16),'detail':u32(20),'cache':u32(24),'cache_errno':u32(28),
            'ordinal':u64(32),'set_attempts':u64(40),'property':u32(52),'reader_kind':u32(76),
            'reader_detail':u32(80),'wait_return':struct.unpack_from('<q',raw,112)[0],
            'actual_once_waits':u64(120)}


def run(backend,artifact,original_sha256,scenario,directory):
    directory=Path(directory);directory.mkdir(parents=True)
    selected_libc=libc_profile.current()
    owner=Native(artifact) if backend=='native' else Original(artifact,original_sha256)
    libc_profile.require_current(selected_libc)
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
            require(row['raw'][:8]==(b'WSCO0001' if backend=='native' else b'WSHC0001'),
                    'Actual backend record namespace differs')
            name=f'{phase}-{row["index"]:02d}.raw';(directory/name).write_bytes(row['raw'])
            values.append({'index':row['index'],'tid':row['tid'],'raw':name,'observation':fields(row['raw']),
                           'fault_hex':row['fault_hex'],'lifetime':row['lifetime']})
        summary.append({'name':phase,'rows':values})
    libc_profile.require_current(selected_libc)
    report={'status':'PASS','backend':backend,'scenario':scenario,'phases':summary,'before_fds':before,
            'libc_profile':selected_libc,
            'after_fds':after,'actual_set_pause':pause.events,'initial_filter_hex':pause.filter_raw.hex(),
            'pid':os.getpid(),'mapping':owner.mapping,'fork':fork_receipt,
            'schema':'trnm.worker-subreaper-consumer-controls.v1',
            'old_shared_qualification_claimed':False,
            'owned_result_lifetimes_checked':backend=='native','business_outcomes_supplied_by_host':False,
            'kernel_success_injected':False,'external_operation_timeout_seconds':20}
    (directory/'report.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
    signal.setitimer(signal.ITIMER_REAL,0);return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend",choices=("original","native"),required=True)
    parser.add_argument("--artifact",type=Path,required=True)
    parser.add_argument("--original-sha256",required=True)
    parser.add_argument("--scenario",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report=run(args.backend,args.artifact,args.original_sha256,args.scenario,args.output)
    print(json.dumps({"status":report["status"],"backend":args.backend,"scenario":args.scenario,
                      "phases":[row["name"] for row in report["phases"]]},sort_keys=True))
