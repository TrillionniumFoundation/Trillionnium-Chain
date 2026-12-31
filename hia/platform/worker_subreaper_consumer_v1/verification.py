"""Strict new-epoch readback of the original complete shared thread contract."""
from pathlib import Path
import json
import os
import struct
from hia.platform.worker_subreaper_shared import contract
from hia.platform.worker_subreaper_shared.verification import SCENARIOS,FAULTS,phase_spec,semantic_expected
from hia.platform.worker_subreaper_consumer_v1 import controls,libc_profile
require=controls.require
IMAGE_SHA256="e50758cddb89b92be9123ad4a1b31255f6befc583d571efda43695e449e49cea"


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def require_retained_libc(value):
    actual=libc_profile.current()
    require(type(value) is dict and set(value)==set(actual),"Incomplete exact libc observation")
    require(encoded({k:v for k,v in value.items() if k!="loaded_symbol_map"})==
            encoded({k:v for k,v in actual.items() if k!="loaded_symbol_map"}),
            "Complete current libc/loader physical identity differs")
    words=value["loaded_symbol_map"].split(maxsplit=5)
    require(len(words)==6 and words[1]=="r-xp" and words[5]==value["libc_path"],
            "Retained loaded libc mapping path/permission differs")
    start,end=(int(x,16) for x in words[0].split("-"))
    state=value["libc_identity"]["state"]
    require(0<start<end and int(words[2],16)==163840 and int(words[4])==state["st_ino"]
            and tuple(int(x,16) for x in words[3].split(":"))==
                (os.major(state["st_dev"]),os.minor(state["st_dev"])),
            "Retained loaded libc mapping identity differs")


def require_thread_report(directory,report,backend,scenario):
    directory=Path(directory)
    require_retained_libc(report['libc_profile'])
    require(report['status']=='PASS' and report['backend']==backend and report['scenario']==scenario
            and report['before_fds']==report['after_fds'] and len(set(report['before_fds']))==len(report['before_fds'])
            and report['owned_result_lifetimes_checked'] is (backend=='native')
            and report['business_outcomes_supplied_by_host'] is False and report['kernel_success_injected'] is False
            and report['external_operation_timeout_seconds']==20,'Actual concurrent installation scope differs')
    require(report['schema']=='trnm.worker-subreaper-consumer-controls.v1' and
            report['old_shared_qualification_claimed'] is False,'Wrong consumer control epoch')
    pid=report['pid'];require(type(pid) is int and 0<pid<=0x7fffffff,'Owned process identity absent or unrepresentable')
    specs=phase_spec(scenario)
    require([(p['name'],len(p['rows'])) for p in report['phases']]==specs,'Complete original concurrency/fork phases omitted')
    mapping=report['mapping']
    if backend=='native':
        base=mapping['base'];require(type(base) is int and base>0 and base%4096==0
            and mapping['once_address']==base+contract.STATE and mapping['seals']==15 and len(mapping['maps'])==2,
            'Actual shared native mapping identity differs')
        for raw,start,end,flags in zip(mapping['maps'],(base,base+contract.STATE),
                (base+contract.STATE,base+contract.IMAGE_BYTES),('r-xp','rw-p'),strict=True):
            words=raw.split();bounds=[int(value,16) for value in words[0].split('-')]
            require(bounds==[start,end] and words[1]==flags
                    and 'memfd:trnm-ordinary-install-'+IMAGE_SHA256 in raw,
                    'Actual native W^X split changed')
    else:require(mapping is None,'Original result invented native memory ownership')
    ordinal=1
    for phase,count in specs:
        rows=next(row['rows'] for row in report['phases'] if row['name']==phase)
        require([row['index'] for row in rows]==list(range(count)) and len({row['tid'] for row in rows})==count,
                'Actual owned thread roster differs')
        require(all(type(row['tid']) is int and 0<row['tid']<=0x7fffffff and row['tid']!=pid for row in rows),
                'Actual owned kernel thread identity absent or unrepresentable')
        observations=[];handles=[]
        for row in rows:
            require(row['raw']==f'{phase}-{row["index"]:02d}.raw','Actual thread raw record name differs')
            raw=(directory/row['raw']).read_bytes()
            require(raw[:8]==(b'WSCO0001' if backend=='native' else b'WSHC0001'),'Actual backend namespace differs')
            observed=controls.fields(raw);observations.append(observed)
            require(encoded(row['observation'])==encoded(observed),'Actual thread observation summary differs')
            expected=semantic_expected(scenario,phase,row['index'])
            require({key:observed[key] for key in expected}==expected,'Original installation stage/cache/result differs')
            fault=FAULTS.get(scenario) if phase=='contended' and row['index']==0 else None
            raw_filter=b''.join(struct.pack('<HBBI',*instruction) for instruction in controls.prior.fault_filter(*fault)) if fault else None
            require(row['fault_hex']==(raw_filter.hex() if raw_filter is not None else None),'Actual per-thread fault filter changed')
            if backend=='native':
                require(observed['actual_once_waits']>=1,'Initial native Once never actually contended')
                lifetime=row['lifetime'];handle=lifetime['handle'];handles.append(handle)
                require(type(handle) is int and 4096<=handle<2**64-4095 and handle%4096==0
                    and lifetime['snapshot_after_hex']==raw.hex() and lifetime['mincore_before']==[0,0]
                    and lifetime['release']==0 and lifetime['mincore_after']==[-1,12],
                    'Owned per-call result persistence or actual release proof changed')
            else:require(observed['actual_once_waits']==0 and row['lifetime'] is None,'Original observation invented a native lifetime')
        require(sorted(row['ordinal'] for row in observations)==list(range(ordinal,ordinal+count)),
                'Concurrent request ordinals are not unique/exact')
        if phase!='fork-child':ordinal+=count
        if backend=='native':require(len(set(handles))==len(handles),'Simultaneously live native results alias')
    events=report['actual_set_pause'];require(len(events)==1,'Actual first SET notification omitted or duplicated')
    event=events[0];raw=bytes.fromhex(event['request_hex']);require(len(raw)==80,'Incomplete actual kernel request')
    identifier,tid,flags,nr,arch,ip,*args=struct.unpack('<QIIiIQ6Q',raw)
    require(flags==0 and nr==157 and arch==0xc000003e and ip>0 and args[:2]==[36,pid]
            and event['initializer_tid']==tid and event['syscall']==nr and event['arguments']==args,
            'Actual initial SET kernel observation differs')
    error=13 if scenario in ('failed-set','failed-cache-fork') else 0
    require(event['response_hex']==struct.pack('<QqiI',identifier,0,-error,0 if error else 1).hex()
            and event['action']==('ERRNO' if error else 'CONTINUE') and event['errno']==error,
            'Actual kernel failure/CONTINUE response differs')
    tids={row['tid'] for row in report['phases'][0]['rows']}
    blocked=event['blocked_worker'];words=blocked['syscall_raw'].split()
    require(tid in tids and blocked['tid'] in tids and tid!=blocked['tid'] and len(words)==9 and words[0]=='202',
            'Kernel contention was not observed in an owned competing thread')
    address,operation,expected=map(lambda value:int(value,0),words[1:4])
    stat=bytes.fromhex(blocked['stat_raw_hex'])
    require(int(stat.split(b' ',1)[0])==blocked['tid'] and stat.rsplit(b')',1)[1].split()[0]==b'S'
            and blocked['address']==address and blocked['operation']==operation==137
            and blocked['expected']==expected==5 and blocked['state']=='S', 'Actual kernel sleeping futex evidence differs')
    if backend=='native':require(address==mapping['once_address'],'Observed futex did not belong to native shared Once')
    initial=[(0x20,0,0,0),(0x15,0,5,157),(0x20,0,0,16),(0x15,0,3,36),
             (0x20,0,0,24),(0x15,0,1,pid),(6,0,0,0x7fc00000),(6,0,0,0x7fff0000)]
    require(report['initial_filter_hex']==b''.join(struct.pack('<HBBI',*row) for row in initial).hex(),
            'Actual initial SET filter differs')
    if scenario in ('fork-after-complete','failed-cache-fork'):
        fork=report['fork'];child=json.loads((directory/'fork-child.stdout.raw').read_text())
        require(fork['waited_pid']==fork['pid']==next(p['rows'][0]['tid'] for p in report['phases'] if p['name']=='fork-child')
                and fork['wait_status']==0 and fork['child_watchdog_seconds']==10
                and fork['child']==child and child['before_fds']==child['after_fds']
                and child['raw_hex']==(directory/'fork-child-00.raw').read_bytes().hex()
                and child['lifetime']==next(p['rows'][0]['lifetime'] for p in report['phases'] if p['name']=='fork-child'),
                'Actual owned fork child execution/lifetime/reap proof differs')
    else:require(report['fork'] is None,'Unexpected fork result')



def compare(directory,scenario):
    directory=Path(directory);pair={}
    for backend in ("original","native"):
        report=json.loads((directory/backend/"report.json").read_bytes())
        require_thread_report(directory/backend,report,backend,scenario)
        pair[backend]=report
    for old,new in zip(pair["original"]["phases"],pair["native"]["phases"],strict=True):
        for left,right in zip(old["rows"],new["rows"],strict=True):
            def normalized(row):
                return {key:value for key,value in row["observation"].items()
                        if key not in ("ordinal","actual_once_waits")}
            require(encoded(normalized(left))==encoded(normalized(right)),
                    "Complete actual original/native result differs")
    return {"name":scenario,"status":"PASS","same_original_result":True,
            "original":pair["original"],"native":pair["native"]}
