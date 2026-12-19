"""Real private Snapshot allocation refusal in isolated qualification workers.

RLIMIT_AS constrains only the current worker around an actual libc allocation.
The wrapper forwards the true pointer, errno and business results unchanged.
"""
from __future__ import annotations
import argparse
import ctypes
import errno
import json
import os
from pathlib import Path
import re
import resource
import shutil
import struct
import subprocess
import sys
import time
import traceback

from ..build import ROOT
from ..public_qualification import Client, EXPECTED, query, small, snapshot
from ..qualify import REFERENCE_SOURCES
from .arena_qualification import CALLBACK, MASK, Observation, raw_identity
from .build_arena_observer import ArenaObserverBuild
from .wal_qualification import read_after, run_owned_worker
from hia.platform.task_kernel.build_provider import environment_fence, identity, need

MODES=('heap','output','result')

class ResourceObservation(Observation):
    def __init__(self,output,contract,mode):
        super().__init__(output,contract);need(mode in MODES,'Unknown allocation failure boundary')
        self.mode=mode;self.active_limit=False;self.fault=None;self.resets=[];self.allocator_policy=None
        if mode=='result':
            # The isolated fixture selects a documented libc allocation policy.
            # It does not return NULL or bypass the actual allocation call.
            self.libc.mallopt.argtypes=[ctypes.c_int,ctypes.c_int];self.libc.mallopt.restype=ctypes.c_int
            self.libc.malloc_trim.argtypes=[ctypes.c_size_t];self.libc.malloc_trim.restype=ctypes.c_int
            accepted=self.libc.mallopt(-3,65536);need(accepted==1,'Actual libc mmap-threshold fixture refused')
            trimmed=self.libc.malloc_trim(0)
            self.allocator_policy={'mallopt_parameter':'M_MMAP_THRESHOLD','parameter_value':-3,
                'threshold':65536,'actual_return':accepted,'malloc_trim_actual_return':trimmed,
                'scope':'Only this isolated result-allocation qualification worker'}

    def restore_limit(self):
        if not self.active_limit:return
        old=tuple(self.fault['limit_before']);resource.setrlimit(resource.RLIMIT_AS,old);self.active_limit=False
        actual=resource.getrlimit(resource.RLIMIT_AS);need(actual==old,'Own worker address-space limit not restored')
        self.fault.update(limit_restored=list(actual),limit_restored_ns=time.monotonic_ns())

    def activate(self,event,args):
        before=resource.getrlimit(resource.RLIMIT_AS)
        virtual=int(Path('/proc/self/statm').read_text().split()[0])*self.page
        new=virtual+65536
        need(before[0] in (-1,resource.RLIM_INFINITY) or before[0]>new,'Inherited limit does not permit reviewed fixture')
        need(before[1] in (-1,resource.RLIM_INFINITY) or before[1]>=new,'Inherited hard limit too small')
        record={'event':event,'name':'mremap' if event==4 else 'malloc','arguments':list(args),
            'limit_before':list(before),'virtual_bytes_before':virtual,'headroom_bytes':65536,
            'limit_during':[new,before[1]],'limit_started_ns':time.monotonic_ns(),'completed':False,
            'only_own_process_modified':True,'return_or_errno_replaced':False}
        if event==4:
            record.update(region=self.growth['region'],old_address=args[0],old_bytes=args[1],new_bytes=args[2])
        else:
            need(self.last_coordinator_result==0,'Result allocation lacks actual native publication dispatch')
            state=self.sql[0];field=self.fields
            source=ctypes.c_uint64.from_address(state+field['publish_source']).value
            offset=ctypes.c_uint64.from_address(state+field['publish_offset']).value
            length=ctypes.c_uint64.from_address(state+field['publish_length']).value
            need(source==1 and args[0]==length+8 and length>1048576,'Fault target is not the actual independently owned row result')
            record.update(requested_bytes=args[0],native_publish_source=source,native_publish_offset=offset,
                          native_publish_length=length)
        self.fault=record;self.record({'phase':'limit-before',**record})
        self.active_limit=True
        try:resource.setrlimit(resource.RLIMIT_AS,(new,before[1]))
        except BaseException:
            self.active_limit=False;raise

    def should_fault(self,event,args):
        if self.fault is not None:return False
        if event==4 and self.mode in ('heap','output'):
            return self.growth is not None and self.growth['region']==self.mode and args[2]-args[1]>=1048576
        return event==5 and self.mode=='result' and args[0]>1048576 and self.last_coordinator_result==0

    def callback(self,event,phase,*values):
        try:
            # Restore the process limit before allocating any diagnostic output.
            if phase==1 and self.active_limit:self.restore_limit()
            args=values[:6];result,error=values[6:]
            self.observe(event,phase,args,result,error)
            if phase==0 and self.should_fault(event,args):self.activate(event,args)
        except BaseException as error:
            try:self.restore_limit()
            except BaseException as cleanup:self.errors.append({'error':'limit cleanup '+repr(cleanup)})
            self.errors.append({'event':event,'phase':phase,'error':repr(error),'traceback':traceback.format_exc()})

    def remap_after(self,args,result,error):
        if self.fault is None or self.fault['event']!=4 or self.fault['completed']:
            return super().remap_after(args,result,error)
        row=self.growth;need(row is not None and tuple(args)==tuple(self.fault['arguments']),'Failed allocation arguments changed')
        guard=row['guard']
        try:
            need(result==MASK and error==errno.ENOMEM,'Real constrained mremap did not fail ENOMEM')
            raw=ctypes.string_at(row['old_address'],row['old_bytes'])
            path=self.out/'failed-mapping-retained.raw';path.write_bytes(raw)
            need(raw_identity(raw)==row['mapping_before'],'Failed mremap changed original mapping')
            need({key:raw_identity(value) for key,value in self.sql_bytes().items()}==row['sql_before'],
                 'Failed mremap changed SQL continuation before native abort')
            self.fault.update(actual_return=result,actual_errno=error,completed=True,
                retained_old_mapping=identity(path),captured_command=row['captured_command'],
                native_row_dispatch=row['row_dispatch'],no_retry_requested_after_failure=True)
            self.growth=None;self.record({'phase':'actual-allocation-refusal',**self.fault})
        finally:
            if guard['created']:
                need(guard['address'] in self.guards,'Unowned guard cleanup')
                code=self.libc.munmap(guard['address'],guard['bytes'])
                need(code==0,'Actual guard cleanup failed');self.guards.remove(guard['address'])

    def observe(self,event,phase,args,result,error):
        super().observe(event,phase,args,result,error)
        if phase==1 and event==5 and self.fault is not None and self.fault['event']==5 and not self.fault['completed']:
            need(tuple(args)==tuple(self.fault['arguments']) and result==0 and error==errno.ENOMEM,
                 'Real constrained publication malloc did not fail ENOMEM')
            self.fault.update(actual_return=result,actual_errno=error,completed=True)
            self.record({'phase':'actual-allocation-refusal',**self.fault})
        if phase==1 and event==6:self.resets.append({'provider':args[0],'actual_released_resources':result,'completed_ns':time.monotonic_ns()})

    def finish(self):
        self.restore_limit();super().finish()

def observe_poison(owner,contract,output):
    fields=contract['context_constants'];extent=fields['CONTEXT_BYTES']
    raw=ctypes.string_at(owner,extent);(output/'poisoned-owner.raw').write_bytes(raw)
    def value(name):return struct.unpack_from('<Q',raw,fields[name])[0]
    need(value('C_MAGIC')==int(contract['owner_magic_hex'],16) and value('C_DEAD')==1,'Actual owner was not permanently invalidated')
    need(all(value(name)==0 for name in ('C_INPUT','C_INPUT_LEN','C_ROW_INPUT','C_ROW_INPUT_LEN')),
         'Failed owner retained a captured input')
    records={}
    for name,pointer,capacity in (
        ('sql-state',value('C_STATE'),contract['sql_extent']),
        ('sql-work',value('C_WORK'),contract['sql_extent']),
        ('provider-response',value('C_RESPONSE'),contract['sql_extent']),
        ('heap',value('C_HEAP'),value('C_HEAP_CAP')),
        ('output',value('C_OUTPUT'),value('C_OUTPUT_CAP')),
    ):
        need(pointer and capacity>0,'Missing actual private region after refusal')
        observed=ctypes.string_at(pointer,capacity);path=output/(name+'-after-refusal.raw');path.write_bytes(observed)
        need(observed.count(0)==capacity,'Failed owner did not erase the whole '+name)
        records[name]={'address':pointer,'bytes':capacity,'all_zero':True,'artifact':identity(path)}
    return {'owner':owner,'context':identity(output/'poisoned-owner.raw'),'dead':1,
        'captured_input_pointers_and_lengths_zero':True,'regions':records,
        'void_destructor_is_not_a_close_certificate':True}

def worker(build,output,original,reference,mode):
    build,output,original,reference=map(lambda p:Path(p).absolute(),(build,output,original,reference))
    need(mode in MODES and not output.exists() and output.resolve()==output,'Fresh isolated resource worker required');output.mkdir(mode=0o700)
    environment_fence(os.environ);record=json.loads((build/'build.json').read_text())
    need(record['schema']=='trnm.hia.snapshot-arena-observer-build.v2' and record['status']=='PASS','Captured exact production observer required')
    reference_record=json.loads(reference.read_text());need(identity(original)==reference_record['original']['snapshot_executable'],'Original executable changed')
    before={str(p):identity(p) for p in (Path(__file__).absolute(),original,reference,build/'build.json')}
    for name in REFERENCE_SOURCES:
        path=ROOT/name;actual=identity(path);need(actual==reference_record['build']['source_inputs'][name],'Original reference source changed');before[str(path)]=actual
    for name,expected in record['source_before'].items():
        actual=identity(name);need(actual==expected,'Observer captured source changed');before[name]=actual
    for name,expected in record['artifacts'].items():
        path=build/name;actual=identity(path);need(actual==expected,'Observer actual artifact changed');before[str(path)]=actual
    native=observer=callback=setter=None;failure=None;oracles=[];poison=None;closed=False;post_refusal=None;started=time.monotonic_ns()
    libc_before=os.confstr('CS_GNU_LIBC_VERSION')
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
        database=output/'original-stream.db';rust('seed','seed-stream',database)
        metadata,rows=snapshot(rust('export','export',database))
        need(len(rows)==6 and max(len(fields[2]) for fields,_ in rows)==16777216,'Original maximum-value fixture changed')
        need(rust('digest','read-digest',database)==metadata,'Original metadata API differs')
        largest=max(range(len(rows)),key=lambda index:len(rows[index][0][2]))
        native=Client(build,output);observer=ResourceObservation(output,record['observer_contract'],mode)
        callback=CALLBACK(observer.callback);setter=getattr(native.library,'trnm_snapshot_arena_observer_set')
        setter.argtypes=[ctypes.c_void_p];setter.restype=None;setter(ctypes.cast(callback,ctypes.c_void_p));owner=native.make()
        if mode=='heap':native.ask(owner,EXPECTED+os.fsencode(database),expected_driver=103)
        else:
            need(small(native.ask(owner,EXPECTED+os.fsencode(database)),1,0)==metadata,'Positive native open differs before resource failure')
            native.ask(owner,query(2,largest),expected_driver=103)
        need(observer.fault is not None and observer.fault['completed'] and not observer.active_limit
             and not observer.errors and observer.resets,'No actual allocation failure and provider reset')
        poison=observe_poison(owner,record['observer_contract'],output)
        counts=dict(observer.counts)
        native.ask(owner,query(1),expected_driver=104);native.ask(owner,b'',expected_driver=104)
        need(observer.counts==counts,'Permanently invalidated owner resumed native business work')
        post_refusal={'two_actual_public_refusals':True,'driver_codes':[104,104],
            'actual_native_call_counts_before':counts,'actual_native_call_counts_after':dict(observer.counts),
            'no_result_published':True}
        native.free(owner);closed=True
        need(observer.pending is None and observer.growth is None and observer.retry is None
             and not observer.errors and not observer.guards,'Incomplete allocation refusal observation')
    except BaseException as error:
        failure=repr(error);(output/'failure.txt').write_text(traceback.format_exc())
    finally:
        if observer is not None:
            try:observer.restore_limit()
            except BaseException as error:failure=(failure+'; ' if failure else '')+'limit cleanup '+repr(error)
        if setter is not None:setter(None)
        if native is not None:
            try:native.finish()
            except BaseException as error:failure=(failure+'; ' if failure else '')+'owner cleanup '+repr(error)
        if observer is not None:
            try:observer.finish()
            except BaseException as error:failure=(failure+'; ' if failure else '')+'observer cleanup '+repr(error)
        after=read_after(before);libc_after=os.confstr('CS_GNU_LIBC_VERSION')
        passed=failure is None and before==after and libc_before==libc_after and observer is not None and not observer.errors and closed
        result={'schema':'trnm.hia.snapshot-resource-worker.v1','status':'RESOURCE_FAILURE_PASS' if passed else 'FAIL',
            'mode':mode,'worker_pid':os.getpid(),'failure':failure,'source_before':before,'source_after':after,
            'source_equal':before==after,'elapsed_ns':time.monotonic_ns()-started,'original_calls':oracles,
            'native_public_calls':0 if native is None else len(native.calls),'public_calls':[] if native is None else native.calls,
            'actual_fault':None if observer is None else observer.fault,'allocator_fixture':None if observer is None else observer.allocator_policy,
            'actual_provider_resets':[] if observer is None else observer.resets,'poison':poison,
            'post_refusal':post_refusal,'destructor_executed':closed,'observer_errors':[] if observer is None else observer.errors,
            'actual_call_counts':{} if observer is None else observer.counts,
            'libc_before':libc_before,'libc_after':libc_after,'libc_binary_integrity_fenced':False,
            'production_library':record['production_library'],'qualification_library':record['artifacts']['state-import-snapshot.so'],
            'exact_production_objects':record['exact_production_objects'],'full_snapshot_qualification':False,
            'full_qualification_passed':False,'physical_qualified':False,'production_node_qualified':False,
            'rust_retirement_authorized':False,'original_stream_full_gate_replaced':False}
        (output/'report.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    return result

def limit_value(value):
    if value.strip()=='RLIM64_INFINITY':return -1
    parts=value.strip().split('*');need(all(re.fullmatch(r'[0-9]+',part) for part in parts),'Unexpected actual resource-limit notation')
    number=1
    for part in parts:number*=int(part)
    return number

def kernel_confirmation(output,observed):
    trace=output/('syscalls.'+str(observed['worker_pid']));lines=trace.read_text().splitlines();fault=observed['actual_fault']
    sets=[]
    for index,line in enumerate(lines):
        match=re.fullmatch(r'prlimit64\(0, RLIMIT_AS, \{rlim_cur=([^,}]+), rlim_max=([^}]+)\}, NULL\)\s+= 0',line)
        if match:sets.append((index,[limit_value(match[1]),limit_value(match[2])],line))
    need(len(sets)==2 and sets[0][1]==fault['limit_during'] and sets[1][1]==fault['limit_before'],
         'Actual own-process RLIMIT_AS constrain/restore pair differs')
    window=lines[sets[0][0]+1:sets[1][0]]
    if fault['name']=='mremap':
        pattern=r'mremap\('+hex(fault['old_address'])+', '+str(fault['old_bytes'])+', '+str(fault['new_bytes'])+r', MREMAP_MAYMOVE\)\s+= -1 ENOMEM.*'
        failures=[line for line in window if re.fullmatch(pattern,line)]
        need(len(failures)==1,'No exact real mremap ENOMEM inside the constrained interval')
    else:
        failures=[]
        for line in window:
            match=re.fullmatch(r'mmap\([^,]+, ([0-9]+), .*\)\s+= -1 ENOMEM.*',line)
            if match and int(match[1])>=fault['requested_bytes']:failures.append(line)
        need(failures,'Actual large publication malloc lacks a real kernel ENOMEM mapping request')
    released=[]
    after=lines[sets[1][0]+1:]
    for name in ('heap','output'):
        region=observed['poison']['regions'][name]
        pattern=r'munmap\('+hex(region['address'])+', '+str(region['bytes'])+r'\)\s+= 0'
        matches=[line for line in after if re.fullmatch(pattern,line)]
        need(matches,'Actual private '+name+' mapping was not unmapped after refusal')
        released.append({'region':name,'address':region['address'],'bytes':region['bytes'],'actual_lines':matches})
    return {'trace':{'path':str(trace),**identity(trace)},'actual_limit_set':sets[0][2],
        'actual_limit_restore':sets[1][2],'actual_kernel_failure':failures,'actual_mapping_release':released,
        'syscall_return_injection':False}

def qualify(production,output,original,reference):
    output=Path(output).absolute();need(output.resolve()==output and not output.exists() and ROOT not in output.parents,'Fresh external resource qualification directory required')
    output.mkdir(mode=0o700);builder=None;failure=None;source_error=None;workers={};processes={};kernel={}
    try:
        tracer=shutil.which('strace');need(tracer is not None,'Actual syscall tracer required')
        builder=ArenaObserverBuild(production,output/'observer-build');builder.capture(Path(tracer).resolve(strict=True));builder.run()
        for mode in MODES:
            case=output/mode;case.mkdir(mode=0o700)
            argv=[tracer,'-ff','-qq','-s','96','-e','trace=mmap,mremap,munmap,brk,prlimit64,close',
                '-o',str(case/'syscalls'),sys.executable,'-B','-m',
                'hia.platform.state_import_snapshot.qualification.resource_qualification',
                '--worker','--mode',mode,'--build',str(builder.output),'--output',str(case/'worker'),
                '--original',str(Path(original).absolute()),'--reference',str(Path(reference).absolute())]
            (case/'invocation.json').write_text(json.dumps({'argv':argv,'cwd':str(ROOT),'timeout_seconds':240,
                'cleanup_seconds':3,'owned_new_process_group':True,'actual_kernel_resource_limit':True,
                'syscall_fault_injection':False},indent=2)+'\n')
            process=run_owned_worker(argv,case);processes[mode]=process
            path=case/'worker/report.json'
            observed=json.loads(path.read_text()) if path.is_file() else None;workers[mode]=observed
            need(process['failure'] is None and not process['timed_out'] and process['leader_exit_code']==0
                 and process['owned_group_absent'] and process['stderr']['bytes']==0
                 and observed is not None and observed['status']=='RESOURCE_FAILURE_PASS',
                 'Actual '+mode+' allocation refusal worker did not pass')
            kernel[mode]=kernel_confirmation(case,observed)
            (case/'kernel-confirmation.json').write_text(json.dumps(kernel[mode],indent=2,sort_keys=True)+'\n')
    except BaseException as error:
        failure=repr(error);(output/'failure.txt').write_text(traceback.format_exc())
    finally:
        if builder is not None:
            try:builder.fence()
            except BaseException as error:source_error=repr(error)
        passed=failure is None and source_error is None and set(kernel)==set(workers)==set(processes)==set(MODES)
        result={'schema':'trnm.hia.snapshot-resource-qualification.v1','status':'RESOURCE_FAILURE_PASS' if passed else 'FAIL',
            'scope':'Actual private Snapshot heap/output/publication allocation refusal; all three original production objects unchanged',
            'workers':workers,'worker_processes':processes,'kernel_confirmations':kernel,
            'failure':failure,'source_error':source_error,'required_boundaries':list(MODES),
            'all_original_rust_sources_retained':True,'syscall_return_injection':False,
            'full_snapshot_qualification':False,'full_qualification_passed':False,'physical_qualified':False,
            'production_node_qualified':False,'rust_retirement_authorized':False,'original_stream_full_gate_replaced':False}
        (output/'report.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',action='store_true');parser.add_argument('--mode',choices=MODES)
    parser.add_argument('--build',required=True,type=Path);parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--original',required=True,type=Path);parser.add_argument('--reference',required=True,type=Path)
    args=parser.parse_args()
    report=(worker(args.build,args.output,args.original,args.reference,args.mode) if args.worker
            else qualify(args.build,args.output,args.original,args.reference))
    print(json.dumps({key:report[key] for key in ('status','full_snapshot_qualification','failure')},sort_keys=True))
    return 0 if report['status']=='RESOURCE_FAILURE_PASS' else 1

if __name__=='__main__':raise SystemExit(main())
