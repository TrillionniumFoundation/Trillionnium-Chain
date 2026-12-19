"""Actual Snapshot mapping relocation and captured-command retry observations.

Only the qualification wrapper reserves adjacent inaccessible guard pages.
All row/coordinator/provider calls and the real libc mremap execute unchanged.
"""
from __future__ import annotations
import argparse
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time
import traceback

from ..build import HERE, ROOT
from ..public_qualification import Client, EXPECTED, query, small, snapshot
from ..qualify import REFERENCE_SOURCES
from .build_arena_observer import ArenaObserverBuild
from .wal_qualification import read_after, run_owned_worker
from hia.platform.task_kernel.build_provider import environment_fence, identity, need

CALLBACK=ctypes.CFUNCTYPE(None,*([ctypes.c_uint64]*10))
EVENTS={1:'coordinator',2:'provider',3:'rows',4:'mremap',5:'malloc',6:'provider_reset'}
MASK=(1<<64)-1

def raw_identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def owner_offsets(raw):
    """Decode only a copied private observation; never edit a native offset."""
    def word(at):
        need(0<=at<=len(raw)-8,'Observed private offset extent')
        return struct.unpack_from('<Q',raw,at)[0]
    owners=[];seen=set();at=word(56)
    while at:
        need(at not in seen and at<=len(raw)-64,'Observed private owner list')
        seen.add(at)
        owners.append({'owner_offset':at,'id':word(at),'kind':word(at+8),
            'data_offset':word(at+32),'pending_row_offset':word(at+40),
            'received_bytes':word(at+48),'pending_context_offset':word(at+56)})
        at=word(at+16)
    return owners

def live_owner_offsets(address,capacity):
    """Read only bounded owner records from the actual live private mapping."""
    need(address and capacity>=4096,'Actual private owner arena extent')
    at=ctypes.c_uint64.from_address(address+56).value;seen=set();owners=[]
    while at:
        need(at not in seen and at<=capacity-64,'Actual live private owner offset')
        seen.add(at);words=struct.unpack('<8Q',ctypes.string_at(address+at,64))
        owners.append({'owner_offset':at,'id':words[0],'kind':words[1],
            'data_offset':words[4],'pending_row_offset':words[5],
            'received_bytes':words[6],'pending_context_offset':words[7]})
        at=words[2]
    return owners

class Observation:
    def __init__(self,output,contract):
        self.out=output;self.contract=contract;self.fields=contract['coordinator_fields']
        self.errors=[];self.calls=[];self.relocations=[];self.pending=None
        self.growth=None;self.retry=None;self.sql=None;self.guards=set()
        self.counts={name:0 for name in EVENTS.values()}
        self.pending_seen=0;self.pending_at_growth=0;self.last_coordinator_result=None
        self.page=os.sysconf('SC_PAGE_SIZE');need(self.page==4096,'Reviewed x86_64 page size')
        self.libc=ctypes.CDLL(None,use_errno=True)
        self.libc.mmap.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int,
            ctypes.c_int,ctypes.c_int,ctypes.c_long];self.libc.mmap.restype=ctypes.c_void_p
        self.libc.munmap.argtypes=[ctypes.c_void_p,ctypes.c_size_t];self.libc.munmap.restype=ctypes.c_int
        self.journal=(output/'observer.jsonl').open('x')

    def record(self,row):
        self.journal.write(json.dumps(row,sort_keys=True)+'\n');self.journal.flush()

    def callback(self,event,phase,*values):
        # No exception crosses ctypes. Failure remains explicit in the report.
        try:self.observe(event,phase,values[:6],values[6],values[7])
        except BaseException as error:
            self.errors.append({'event':event,'phase':phase,'error':repr(error),'traceback':traceback.format_exc()})

    def sql_bytes(self):
        need(self.sql is not None,'No observed SQL continuation')
        state,state_size,work,work_size=self.sql
        need(state_size==work_size==self.contract['sql_extent'],'Actual SQL extent differs')
        return {'state':ctypes.string_at(state,state_size),'work':ctypes.string_at(work,work_size)}

    def check_retry(self,args):
        row=self.retry;need(row is not None,'No pending actual mapping retry')
        expected=list(row['row_arguments'])
        slot=4 if row['region']=='heap' else 2
        expected[slot]=row['new_address'];expected[slot+1]=row['new_bytes']
        need(tuple(expected)==tuple(args),'Mapping growth retried different native row arguments')
        command=ctypes.string_at(args[0],args[1])
        need(raw_identity(command)==row['captured_command'],'Growth changed captured row input')
        need(self.counts['coordinator']==row['coordinator_calls']
             and self.counts['provider']==row['provider_calls'],'Growth consumed SQL or provider again')
        now=self.sql_bytes()
        need({key:raw_identity(raw) for key,raw in now.items()}==row['sql_before'],
             'Growth changed held SQL continuation or scratch bytes')
        row['retry_verified']=True;row['retry_row_call']=self.counts['rows']+1
        row['retry_ns']=time.monotonic_ns();self.record({'phase':'retry',**row});self.retry=None

    def prepare_growth(self,args,result,request):
        need(self.growth is None and self.retry is None,'Overlapping mechanical growth')
        region='heap' if result==2 else 'output'
        state=self.sql_bytes();index=len(self.relocations)
        for key,raw in state.items():(self.out/f'growth-{index:03d}.sql-{key}.raw').write_bytes(raw)
        heap=ctypes.string_at(args[4],args[5]);owners=owner_offsets(heap)
        self.pending_at_growth+=sum(bool(o['pending_row_offset'] or o['pending_context_offset']) for o in owners)
        row={'index':index,'region':region,'row_dispatch':result,'row_arguments':list(args),
             'captured_command':raw_identity(request),'provider_calls':self.counts['provider'],
             'coordinator_calls':self.counts['coordinator'],'row_calls':self.counts['rows'],
             'sql_before':{key:raw_identity(raw) for key,raw in state.items()},
             'owner_offsets_before':owners,'retry_verified':False}
        path=self.out/f'growth-{index:03d}.captured-row.raw';path.write_bytes(request)
        row['captured_command_file']=path.name;self.growth=row

    def remap_before(self,args):
        row=self.growth;need(row is not None and self.retry is None,'mremap without actual native grow dispatch')
        old,old_size,new_size,flags=args[:4];slot=4 if row['region']=='heap' else 2
        need((old,old_size)==tuple(row['row_arguments'][slot:slot+2]),'mremap grew a different mapping')
        need(new_size>old_size and new_size&(new_size-1)==0 and flags==1,'Changed actual growth arguments')
        need(old%self.page==old_size%self.page==new_size%self.page==0,'Unaligned growth')
        raw=ctypes.string_at(old,old_size);path=self.out/f"growth-{row['index']:03d}.mapping-before.raw";path.write_bytes(raw)
        need({key:raw_identity(value) for key,value in self.sql_bytes().items()}==row['sql_before'],'SQL changed before mremap')
        row.update(old_address=old,old_bytes=old_size,new_bytes=new_size,flags=flags,
            mapping_before=raw_identity(raw),mapping_before_file=path.name,
            syscall_before_ns=time.monotonic_ns())
        guard=old+old_size;ctypes.set_errno(0)
        actual=self.libc.mmap(guard,self.page,0,0x100022,-1,0);error=ctypes.get_errno()
        created=actual==guard
        if actual not in (None,MASK) and actual!=guard:
            # An older kernel may ignore an unsupported fixed-noreplace flag.
            # Release only the returned allocation, then refuse this fixture.
            self.libc.munmap(actual,self.page)
            raise AssertionError('Kernel ignored MAP_FIXED_NOREPLACE')
        need(created or (actual==MASK and error==errno.EEXIST),'Actual adjacent guard failed')
        if created:self.guards.add(guard)
        row['guard']={'address':guard,'bytes':self.page,'created':created,'actual_return':actual,
            'errno':error,'flags':0x100022,'existing_mapping_never_replaced':True}
        self.record({'phase':'mremap-before',**row})

    def remap_after(self,args,result,error):
        row=self.growth;need(row is not None,'mremap return without growth')
        row.update(new_address=result,actual_errno=error,syscall_after_ns=time.monotonic_ns())
        guard=row['guard']
        try:
            need(result not in (0,MASK) and result!=row['old_address'],'Actual kernel did not relocate mapping')
            prefix=ctypes.string_at(result,row['old_bytes'])
            path=self.out/f"growth-{row['index']:03d}.mapping-after-prefix.raw";path.write_bytes(prefix)
            row.update(mapping_after_prefix=raw_identity(prefix),mapping_after_prefix_file=path.name)
            need(row['mapping_after_prefix']==row['mapping_before'],'Kernel relocation changed retained bytes or offsets')
            now={key:raw_identity(raw) for key,raw in self.sql_bytes().items()}
            need(now==row['sql_before'],'mremap changed held SQL continuation')
            row['sql_after']=now
            heap_address=result if row['region']=='heap' else row['row_arguments'][4]
            heap_extent=row['new_bytes'] if row['region']=='heap' else row['row_arguments'][5]
            row['owner_offsets_after']=live_owner_offsets(heap_address,heap_extent)
            need(row['owner_offsets_after']==row['owner_offsets_before'],'Mapping growth changed pending/native owner offsets')
            need(self.counts['provider']==row['provider_calls'] and self.counts['coordinator']==row['coordinator_calls'],
                 'mremap crossed a provider or coordinator operation')
            row['moved']=True;self.retry=row;self.growth=None;self.relocations.append(row)
            self.record({'phase':'mremap-after',**row})
        finally:
            if guard['created']:
                need(guard['address'] in self.guards,'Unowned adjacent guard')
                code=self.libc.munmap(guard['address'],guard['bytes'])
                guard['release_code']=code;need(code==0,'Actual guard release failed');self.guards.remove(guard['address'])

    def observe(self,event,phase,args,result,error):
        need(event in EVENTS and phase in (0,1),'Unknown mechanical observation')
        name=EVENTS[event]
        if phase==0:
            need(self.pending is None,'Nested original wrapped entry')
            if self.retry is not None:
                need(event==3,'mremap did not immediately retry the same row operation')
                self.check_retry(args)
            self.counts[name]+=1
            row={'index':len(self.calls),'event':name,'arguments':list(args),
                 'before_ns':time.monotonic_ns(),'errno_before':error}
            self.calls.append(row);self.pending=(event,tuple(args),row)
            if event==1:
                need(self.growth is None,'SQL resumed before required mapping growth')
                self.sql=(args[2],args[3],args[4],args[5])
            elif event==2:
                need(self.growth is None,'Provider replayed before required mapping growth')
            elif event==3:
                need(self.growth is None,'Row repeated without actual requested mapping growth')
                need(64<=args[1]<=self.contract['sql_extent']-self.fields['row_command_bytes'],
                     'Actual captured row extent')
                request=ctypes.string_at(args[0],args[1]);row['request']=raw_identity(request)
                state=self.sql[0];count=ctypes.c_uint64.from_address(state+self.fields['row_command_length']).value
                need(count==args[1] and request==ctypes.string_at(state+self.fields['row_command_bytes'],count),
                     'Actual row call did not use the captured SQL command')
                ranges=((args[0],args[1]),(args[2],args[3]),(args[4],args[5]),(self.sql[0],self.sql[1]),(self.sql[2],self.sql[3]))
                for i,(a,n) in enumerate(ranges):
                    need(a and n,'Empty observed private region')
                    for b,m in ranges[i+1:]:need(a+n<=b or b+m<=a,'Private carrier regions overlap')
            elif event==4:self.remap_before(args)
            else:need(self.growth is None,'Allocator/reset interrupted a required native growth')
            self.record({'phase':'before',**row});return
        need(self.pending is not None and self.pending[:2]==(event,tuple(args)),'Original wrapped arguments changed')
        _,_,row=self.pending;self.pending=None
        row.update(result=result,errno_after=error,after_ns=time.monotonic_ns())
        if event==1:self.last_coordinator_result=result&0xffffffff
        if event==3:
            request=ctypes.string_at(args[0],args[1]);need(raw_identity(request)==row['request'],'Native row mutated captured input')
            dispatch=result&0xffffffff;row['dispatch_u32']=dispatch
            if dispatch in (2,3):self.prepare_growth(args,dispatch,request)
            elif dispatch!=4:
                # Reading a bounded copy is diagnostic only; a zeroed close has no owner list.
                owners=live_owner_offsets(args[4],args[5])
                row['nonzero_pending_owners']=sum(bool(o['pending_row_offset'] or o['pending_context_offset']) for o in owners)
                self.pending_seen+=row['nonzero_pending_owners']
        elif event==4:self.remap_after(args,result,error)
        self.record({'phase':'after',**row})

    def finish(self):
        for guard in tuple(self.guards):
            code=self.libc.munmap(guard,self.page)
            if code==0:self.guards.remove(guard)
            else:self.errors.append({'error':'Guard cleanup failed','address':guard,'errno':ctypes.get_errno()})
        self.journal.close()

def worker(build,output,original,reference):
    build,output,original,reference=map(lambda p:Path(p).absolute(),(build,output,original,reference))
    need(not output.exists() and output.resolve()==output,'Fresh arena worker output required');output.mkdir(mode=0o700)
    environment_fence(os.environ);production=json.loads((build/'build.json').read_text())
    need(production['schema']=='trnm.hia.snapshot-arena-observer-build.v2' and production['status']=='PASS','Captured arena observer build required')
    reference_record=json.loads(reference.read_text());need(identity(original)==reference_record['original']['snapshot_executable'],'Original executable changed')
    source_before={str(p):identity(p) for p in (Path(__file__).absolute(),original,reference,build/'build.json')}
    for name in REFERENCE_SOURCES:
        path=ROOT/name;actual=identity(path);need(actual==reference_record['build']['source_inputs'][name],'Original reference source changed')
        source_before[str(path)]=actual
    for name,expected in production['source_before'].items():
        actual=identity(name);need(actual==expected,'Arena captured source changed');source_before[name]=actual
    for name,expected in production['artifacts'].items():
        path=build/name;actual=identity(path);need(actual==expected,'Arena actual artifact changed');source_before[str(path)]=actual
    native=None;observer=None;callback=None;setter=None;failure=None;oracles=[];complete_rows=0;started=time.monotonic_ns()
    def rust(name,*arguments):
        argv=[str(original),*map(str,arguments)];row={'name':name,'argv':argv};oracles.append(row)
        try:p=subprocess.run(argv,capture_output=True,timeout=90)
        except subprocess.TimeoutExpired as error:
            (output/(name+'.stdout.raw')).write_bytes(error.stdout or b'');(output/(name+'.stderr.raw')).write_bytes(error.stderr or b'')
            row.update(timed_out=True,error=repr(error));raise
        (output/(name+'.stdout.raw')).write_bytes(p.stdout);(output/(name+'.stderr.raw')).write_bytes(p.stderr)
        row.update(exit_code=p.returncode,stdout=identity(output/(name+'.stdout.raw')),stderr=identity(output/(name+'.stderr.raw')))
        need(p.returncode==0 and not p.stderr,('Actual original command failed',name,p.returncode));return p.stdout
    try:
        database=output/'stream.db';rust('seed','seed-stream',database)
        expected,rows=snapshot(rust('export','export',database))
        need(len(rows)==6 and max(len(fields[2]) for fields,_ in rows)==16777216,'Actual complete original maximum-value fixture')
        need(rust('digest','read-digest',database)==expected,'Original metadata API agreement')
        native=Client(build,output);observer=Observation(output,production['observer_contract']);callback=CALLBACK(observer.callback)
        setter=getattr(native.library,'trnm_snapshot_arena_observer_set');setter.argtypes=[ctypes.c_void_p];setter.restype=None
        setter(ctypes.cast(callback,ctypes.c_void_p));owner=native.make()
        need(small(native.ask(owner,EXPECTED+os.fsencode(database)),1,0)==expected,'Relocated Snapshot metadata differs')
        retained=None
        for index,(fields,digest) in enumerate(rows):
            keep=len(fields[2])==16777216;answer=native.ask(owner,query(2,index),retain=keep)
            if keep:answer,retained=answer
            need(len(answer)>=64 and answer[:8]==b'SVPR0001','Actual retained row reply')
            op,sequence,status,result,length,owners,allocated=struct.unpack_from('<7Q',answer,8)
            need(op==6 and sequence>0 and status==0 and result==index and length==len(answer)-64,'Actual retained row header')
            need(answer[64:]==struct.pack('<3Q',*map(len,fields))+b''.join(fields)+digest,'Relocated complete original row differs')
            complete_rows+=1
        need(small(native.ask(owner,query(1)),1,0)==expected,'Relocation changed immutable metadata')
        need(small(native.ask(owner,b''),3,0)==bytes(8),'Relocated Snapshot close did not release real provider')
        small(native.ask(owner,query(1)),0,65);need(small(native.ask(owner,b''),3,0)==b'','Repeated close claimed cleanup')
        native.free(owner);need(retained is not None,'No independent largest-row result');native.release_result(retained)
        need(not observer.errors and observer.pending is None and observer.growth is None
             and observer.retry is None and not observer.guards,'Incomplete actual relocation observation')
        need({row['region'] for row in observer.relocations}=={'heap','output'},'Both actual private mappings must relocate')
        need(all(row['moved'] and row['retry_verified'] for row in observer.relocations),'An actual relocation lacks its immediate row retry')
        need(observer.pending_seen>0 and observer.pending_at_growth==0,'Captured reachable-growth invariant differs from actual pending observations')
    except BaseException as error:
        failure=repr(error);(output/'failure.txt').write_text(traceback.format_exc())
    finally:
        if setter is not None:setter(None)
        if native is not None:
            try:native.finish()
            except BaseException as error:failure=(failure+'; ' if failure else '')+'cleanup '+repr(error)
        if observer is not None:observer.finish()
        after=read_after(source_before);passed=failure is None and after==source_before and observer is not None and not observer.errors
        report={'schema':'trnm.hia.snapshot-arena-worker.v1','status':'ARENA_RELOCATION_PASS' if passed else 'FAIL',
            'worker_pid':os.getpid(),'scope':'Exact production Snapshot objects with real guarded mremap, unchanged native business returns',
            'source_location':production['source_location'],'source_before':source_before,'source_after':after,
            'source_equal':after==source_before,'failure':failure,'elapsed_ns':time.monotonic_ns()-started,
            'original_calls':oracles,'complete_original_rows':complete_rows,'maximum_original_value_bytes':16777216,
            'native_public_calls':0 if native is None else len(native.calls),
            'observer_errors':[] if observer is None else observer.errors,
            'actual_call_counts':{} if observer is None else observer.counts,
            'relocations':[] if observer is None else observer.relocations,
            'pending_owner_observations':0 if observer is None else observer.pending_seen,
            'nonzero_pending_owner_observations_at_growth':0 if observer is None else observer.pending_at_growth,
            'production_library':production['production_library'],'qualification_library':production['artifacts']['state-import-snapshot.so'],
            'exact_production_objects':production['exact_production_objects'],
            'full_snapshot_qualification':False,'full_qualification_passed':False,'physical_qualified':False,
            'production_node_qualified':False,'rust_retirement_authorized':False,'source_finality_verified':False,
            'application_root_recomputed':False,'strict_control_admitted':False}
        (output/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    return report

def qualify(production,output,original,reference):
    output=Path(output).absolute();need(output.resolve()==output and not output.exists() and ROOT not in output.parents,'Fresh external arena qualification directory required')
    output.mkdir(mode=0o700);builder=None;failure=None;child=None;observed=None;source_error=None;syscalls=[]
    try:
        tracer=shutil.which('strace');need(tracer is not None,'Actual syscall tracer required')
        builder=ArenaObserverBuild(production,output/'observer-build');builder.capture(Path(tracer).resolve(strict=True));builder.run()
        argv=[tracer,'-ff','-qq','-s','96','-e','trace=mmap,mremap,munmap','-o',str(output/'syscalls'),
            sys.executable,'-B','-m','hia.platform.state_import_snapshot.qualification.arena_qualification',
            '--worker','--build',str(builder.output),'--output',str(output/'worker'),
            '--original',str(Path(original).absolute()),'--reference',str(Path(reference).absolute())]
        (output/'invocation.json').write_text(json.dumps({'argv':argv,'cwd':str(ROOT),'timeout_seconds':240,
            'cleanup_seconds':3,'owned_new_process_group':True,'syscall_fault_injection':False},indent=2)+'\n')
        child=run_owned_worker(argv,output)
        if (output/'worker/report.json').is_file():observed=json.loads((output/'worker/report.json').read_text())
        need(child['failure'] is None and not child['timed_out'] and child['leader_exit_code']==0
             and child['owned_group_absent'] and child['stderr']['bytes']==0
             and observed is not None and observed['status']=='ARENA_RELOCATION_PASS',
             'Actual Snapshot relocation worker did not pass')
        trace=output/('syscalls.'+str(observed['worker_pid']));raw=trace.read_bytes();text=raw.decode()
        for row in observed['relocations']:
            pattern=r'(?m)^mremap\('+hex(row['old_address'])+r', '+str(row['old_bytes'])+r', '+str(row['new_bytes'])+r', MREMAP_MAYMOVE\) += '+hex(row['new_address'])+r'$'
            matches=re.findall(pattern,text);need(len(matches)==1,'Actual successful relocation missing or duplicated in kernel trace')
            syscalls.append({'relocation':row['index'],'kernel_line':matches[0]})
        need(syscalls and len(syscalls)==len(observed['relocations']),'Incomplete kernel syscall confirmation')
        trace_record={'path':str(trace),**identity(trace),'matched':syscalls}
        (output/'kernel-confirmation.json').write_text(json.dumps(trace_record,indent=2,sort_keys=True)+'\n')
    except BaseException as error:
        failure=repr(error);(output/'failure.txt').write_text(traceback.format_exc())
    finally:
        if observed is None and (output/'worker/report.json').is_file():
            try:observed=json.loads((output/'worker/report.json').read_text())
            except BaseException as error:failure=(failure+'; ' if failure else '')+'worker report '+repr(error)
        if builder is not None:
            try:builder.fence()
            except BaseException as error:source_error=repr(error)
        passed=failure is None and source_error is None and observed is not None and observed['status']=='ARENA_RELOCATION_PASS'
        report={'schema':'trnm.hia.snapshot-arena-qualification.v1',
            'status':'ARENA_RELOCATION_PASS' if passed else 'FAIL',
            'scope':'Actual Snapshot arena relocation, retained pending offsets, held SQL state and identical captured-row retry',
            'worker':observed,'worker_process':child,'failure':failure,'source_error':source_error,
            'kernel_confirmed_relocations':syscalls,'syscall_fault_injection':False,'strict_control_admitted':passed,
            'pending_growth_invariant':None if builder is None else builder.report.get('observer_contract',{}).get('pending_growth_invariant'),
            'full_snapshot_qualification':False,'full_qualification_passed':False,'physical_qualified':False,
            'production_node_qualified':False,'rust_retirement_authorized':False,'original_stream_full_gate_replaced':False}
        (output/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',action='store_true');parser.add_argument('--build',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path);parser.add_argument('--original',required=True,type=Path)
    parser.add_argument('--reference',required=True,type=Path);args=parser.parse_args()
    report=(worker if args.worker else qualify)(args.build,args.output,args.original,args.reference)
    print(json.dumps({key:report[key] for key in ('status','full_snapshot_qualification','failure')},sort_keys=True))
    return 0 if report['status']=='ARENA_RELOCATION_PASS' else 1

if __name__=='__main__':raise SystemExit(main())
