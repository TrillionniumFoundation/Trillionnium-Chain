"""Qualification-only real WAL interleave, with no replacement provider reply."""
from __future__ import annotations
import argparse
import ctypes
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import threading
import time
import traceback

from ..build import HERE, ROOT
from ..public_qualification import Client, EXPECTED, query, small, snapshot
from ..qualify import REFERENCE_SOURCES, STRICT_CONTROLS
from .build_wal_observer import ObserverBuild
from hia.platform.task_kernel.build_provider import environment_fence, identity, need

# An outer deadline terminates a worker which cannot join its native thread.
# Retain callback/client objects rather than destroy a still borrowed owner.
LIVE_WORKERS=[]
CALLBACK=ctypes.CFUNCTYPE(None,ctypes.c_uint64,ctypes.c_uint64,ctypes.c_void_p,
    ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64,ctypes.c_uint64)

def read_after(before):
    result={}
    for path in before:
        try:result[path]=identity(path)
        except BaseException as error:result[path]={'read_failure':repr(error)}
    return result

def run_owned_worker(argv,output):
    """Bound the worker and all of its descendants to our own new session."""
    row={'argv':argv,'cwd':str(ROOT),'timeout_seconds':240,'cleanup_seconds':3,
         'start_new_session':True,'started':False,'timed_out':False}
    child=None;stdout=stderr=b'';failure=None
    def group_exists(group):
        try:os.killpg(group,0);return True
        except ProcessLookupError:return False
    def save():
        (output/'worker-process.json').write_text(json.dumps(row,indent=2,sort_keys=True)+'\n')
    save()
    try:
        child=subprocess.Popen(argv,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        row.update(started=True,pid=child.pid,process_group=child.pid,started_ns=time.monotonic_ns());save()
        try:stdout,stderr=child.communicate(timeout=240)
        except subprocess.TimeoutExpired as error:
            row['timed_out']=True;failure=repr(error)
            stdout,stderr=error.stdout or b'',error.stderr or b''
            (output/'worker-timeout.stdout.raw').write_bytes(stdout)
            (output/'worker-timeout.stderr.raw').write_bytes(stderr)
    except BaseException as error:failure=repr(error)
    finally:
        if child is not None:
            deadline=time.monotonic()+3
            try:
                unreaped=child.returncode is None
                live=group_exists(child.pid);row['group_live_after_communicate']=live
                row['leader_identity_held_before_cleanup']=unreaped
                if live:
                    if failure is None:failure='Worker left a live owned process group'
                    if unreaped:
                        # No wait/poll has reaped this leader. Its retained PID
                        # still anchors the session/process-group identity.
                        try:os.killpg(child.pid,signal.SIGKILL);row['cleanup_signal']='SIGKILL'
                        except ProcessLookupError:row['cleanup_signal']='GROUP_ALREADY_ABSENT'
                    else:
                        # A same-number group after reaping is not authority
                        # to signal it. The read-only probe can only fail.
                        row['cleanup_signal']='NOT_SIGNALED_REAPED_LEADER'
                if child.returncode is None or row['timed_out']:
                    try:stdout,stderr=child.communicate(timeout=max(0.001,deadline-time.monotonic()))
                    except subprocess.TimeoutExpired as error:
                        stdout=error.stdout if error.stdout is not None else stdout
                        stderr=error.stderr if error.stderr is not None else stderr
                        row['cleanup_timeout']=True;failure=(failure+'; ' if failure else '')+repr(error)
                while group_exists(child.pid) and time.monotonic()<deadline:
                    child.poll();time.sleep(0.01)
                row['leader_exit_code']=child.poll()
                row['owned_group_absent']=not group_exists(child.pid)
                row['cleanup_completed_ns']=time.monotonic_ns()
                if row['leader_exit_code'] is None or not row['owned_group_absent']:
                    failure=(failure+'; ' if failure else '')+'Owned worker/descendants not fully reclaimed within three seconds'
            except BaseException as error:
                failure=(failure+'; ' if failure else '')+'cleanup '+repr(error)
                row.setdefault('leader_exit_code',child.returncode);row.setdefault('owned_group_absent',False)
        else:row.update(leader_exit_code=None,owned_group_absent=False)
        (output/'worker.stdout.raw').write_bytes(stdout);(output/'worker.stderr.raw').write_bytes(stderr)
        row.update(failure=failure,stdout=identity(output/'worker.stdout.raw'),stderr=identity(output/'worker.stderr.raw'))
        save()
    return row

class Observation:
    def __init__(self,output,queries):
        self.out=output;self.queries={key:bytes.fromhex(value['sql_hex']) for key,value in queries.items()}
        self.reached=threading.Event();self.release=threading.Event()
        self.pending=None;self.calls=[];self.errors=[];self.pause=None
        self.begin_stmt=None;self.begin_done=False;self.begin_finalized=False
        self.meta_stmt=None;self.meta_row=False;self.meta_done=False;self.meta_finalized=False
        self.journal=(output/'provider.jsonl').open('x')

    def record(self,row):
        self.journal.write(json.dumps(row,sort_keys=True)+'\n');self.journal.flush()

    @staticmethod
    def sql(op,raw):
        if op!=5:return None
        need(len(raw)>=16,'Observed PREPARE header')
        _,size=struct.unpack_from('<2Q',raw)
        need(size==len(raw)-16,'Observed PREPARE exact extent')
        return raw[16:]

    def callback(self,phase,op,request,size,response,required,capacity):
        # Never raise through ctypes, write into native buffers, or return a
        # decision. Every observer error fails the final qualification.
        try:self.observe(phase,op,request,size,response,required,capacity)
        except BaseException as error:
            self.errors.append({'error':repr(error),'traceback':traceback.format_exc()})
            self.release.set();self.reached.set()

    def observe(self,phase,op,request,size,response,required,capacity):
        need(phase in (0,1) and size<=1048576 and capacity==1048576,'Observed mechanical provider extent')
        raw=ctypes.string_at(request,size) if size else b''
        if phase==0:
            need(self.pending is None and not response and required==0,'Exactly one observed provider call')
            index=len(self.calls);path=self.out/f'provider-{index:04d}.request.raw';path.write_bytes(raw)
            row={'index':index,'op':op,'request':identity(path),'request_bytes':size,
                 'capacity':capacity,'before_ns':time.monotonic_ns()}
            self.calls.append(row);self.pending=(op,raw,capacity,row)
            self.record({'phase':'before',**row})
            if self.sql(op,raw)==self.queries['rows'] and self.pause is None:
                need(self.begin_done and self.begin_finalized and self.meta_row and self.meta_done
                     and self.meta_finalized,'Rows PREPARE must follow actual held metadata read')
                self.pause={'provider_index':index,'reached_ns':time.monotonic_ns(),
                    'actual_begin_done':self.begin_done,'actual_begin_finalized':self.begin_finalized,
                    'actual_metadata_row':self.meta_row,'actual_metadata_done':self.meta_done,
                    'actual_metadata_finalized':self.meta_finalized}
                self.record({'phase':'pause',**self.pause});self.reached.set()
                need(self.release.wait(120),'Timed out waiting for the actual original writer')
                self.pause['resumed_ns']=time.monotonic_ns();self.record({'phase':'resume',**self.pause})
            return
        need(self.pending is not None,'Provider return without matching call')
        old_op,old_raw,old_capacity,row=self.pending
        need((op,raw,capacity)==(old_op,old_raw,old_capacity),'Original provider arguments changed')
        readable=required<=capacity and required<18446744073709551614
        need(bool(response)==readable,'Observer exposed invalid response span')
        answer=ctypes.string_at(response,required) if readable else b''
        path=self.out/f"provider-{row['index']:04d}.response.raw";path.write_bytes(answer)
        row.update(required_return=required,readable_bytes=len(answer),response=identity(path),after_ns=time.monotonic_ns())
        self.pending=None;self.record({'phase':'after',**row})
        # These observations establish the point at which the reader already
        # holds its metadata snapshot. They never choose a native continuation.
        if self.pause is not None:return
        sql=self.sql(op,raw)
        status=struct.unpack_from('<Q',answer)[0] if len(answer)>=24 else None
        if op==5 and sql in (self.queries['begin'],self.queries['metadata']):
            need(len(answer)==24 and status==0,'Observed real successful PREPARE')
            statement=struct.unpack_from('<Q',answer,8)[0];need(statement,'Observed retained statement')
            if sql==self.queries['begin']:self.begin_stmt=statement
            else:
                need(self.begin_done and self.begin_finalized,'Metadata read follows completed BEGIN')
                self.meta_stmt=statement
        elif op in (7,9):
            need(len(raw)==8 and len(answer)==24,'Observed statement scalar frame')
            statement=struct.unpack('<Q',raw)[0]
            if statement==self.begin_stmt:
                if op==7:need(status==101,'Real BEGIN step');self.begin_done=True
                else:
                    need(status==0 and self.begin_done,'Real BEGIN finalize');self.begin_finalized=True;self.begin_stmt=None
            elif statement==self.meta_stmt:
                if op==7:
                    if not self.meta_row:need(status==100,'Real metadata row');self.meta_row=True
                    else:need(status==101,'Real metadata exhaustion');self.meta_done=True
                else:
                    need(status==0 and self.meta_row and self.meta_done,'Real metadata finalize');self.meta_finalized=True;self.meta_stmt=None

def worker(build,output,original,reference):
    build,output,original,reference=map(lambda p:Path(p).absolute(),(build,output,original,reference))
    need(not output.exists() and output.resolve()==output,'Fresh worker output required');output.mkdir(mode=0o700)
    environment_fence(os.environ)
    build_report=json.loads((build/'build.json').read_text())
    need(build_report['schema']=='trnm.hia.snapshot-held-wal-observer-build.v1' and build_report['status']=='PASS',
         'Captured observer build required')
    original_record=json.loads(reference.read_text())
    need(identity(original)==original_record['original']['snapshot_executable'],'Actual original executable changed')
    source_before={str(p):identity(p) for p in (Path(__file__).absolute(),original,reference,build/'build.json')}
    for name in REFERENCE_SOURCES:
        path=ROOT/name;value=identity(path)
        need(value==original_record['build']['source_inputs'][name],'Original reference source changed')
        source_before[str(path)]=value
    for name,expected in build_report['source_before'].items():
        value=identity(name);need(value==expected,'Observer captured source changed');source_before[name]=value
    for name,expected in build_report['artifacts'].items():
        path=build/name;value=identity(path);need(value==expected,'Observer actual artifact changed');source_before[str(path)]=value
    native=None;observer=None;callback=None;setter=None;reader=None;failure=None;original_calls=[];opened=[];reader_errors=[]
    writer_completed=None;release_ns=None;retained_count=successor_count=0;reader_live=False

    def rust(name,*arguments):
        argv=[str(original),*map(str,arguments)];row={'name':name,'argv':argv,'started_ns':time.monotonic_ns()};original_calls.append(row)
        try:actual=subprocess.run(argv,capture_output=True,timeout=90)
        except subprocess.TimeoutExpired as error:
            (output/(name+'.stdout.raw')).write_bytes(error.stdout or b'');(output/(name+'.stderr.raw')).write_bytes(error.stderr or b'')
            row.update(timed_out=True,error=repr(error));raise
        (output/(name+'.stdout.raw')).write_bytes(actual.stdout);(output/(name+'.stderr.raw')).write_bytes(actual.stderr)
        row.update(exit_code=actual.returncode,completed_ns=time.monotonic_ns(),
            stdout=identity(output/(name+'.stdout.raw')),stderr=identity(output/(name+'.stderr.raw')))
        need(actual.returncode==0 and not actual.stderr,('Actual original command failed',name,actual.returncode))
        return actual.stdout

    def compare_rows(owner,expected):
        for index,(fields,digest) in enumerate(expected):
            raw=native.ask(owner,query(2,index))
            need(len(raw)>=64 and raw[:8]==b'SVPR0001','Actual retained row frame')
            op,sequence,status,result,length,owners,allocated=struct.unpack_from('<7Q',raw,8)
            need(op==6 and sequence>0 and status==0 and result==index and length==len(raw)-64,'Actual retained row header')
            need(raw[64:]==struct.pack('<3Q',*map(len,fields))+b''.join(fields)+digest,'Complete original row mismatch')

    try:
        database=output/'held.db';rust('seed','seed-stream',database)
        before,rows=snapshot(rust('before','export',database))
        need(len(rows)==6 and max(len(fields[2]) for fields,_ in rows)==16777216,'Complete maximum-value predecessor fixture')
        native=Client(build,output);observer=Observation(output,build_report['queries'])
        callback=CALLBACK(observer.callback)
        setter=getattr(native.library,'trnm_snapshot_wal_observer_set');setter.argtypes=[ctypes.c_void_p];setter.restype=None
        setter(ctypes.cast(callback,ctypes.c_void_p));owner=native.make()
        def read_snapshot():
            try:opened.append(native.ask(owner,EXPECTED+os.fsencode(database)))
            except BaseException as error:reader_errors.append({'error':repr(error),'traceback':traceback.format_exc()})
        reader=threading.Thread(target=read_snapshot,name='actual-native-held-snapshot',daemon=False);reader.start()
        try:
            need(observer.reached.wait(30),'Native reader did not reach the held metadata point')
            need(not observer.errors and observer.pause is not None and reader.is_alive() and not opened,
                 'Native reader was not held before row PREPARE')
            rust('actual-original-advance','advance',database)
            writer_completed=original_calls[-1]['completed_ns']
            need(reader.is_alive() and not opened,'Reader returned before actual writer commit was released')
        finally:
            release_ns=time.monotonic_ns();observer.release.set()
        reader.join(120)
        need(not reader.is_alive() and not reader_errors and not observer.errors,'Held reader failed to terminate cleanly')
        need(len(opened)==1 and small(opened[0],1,0)==before,'Held metadata differs from predecessor')
        need(writer_completed is not None and observer.pause['reached_ns']<=writer_completed<=release_ns<=observer.pause['resumed_ns'],
             'Writer commit was not inside the actual held reader interval')
        compare_rows(owner,rows);retained_count=len(rows)
        need(small(native.ask(owner,b''),3,0)==bytes(8),'Held snapshot normal cleanup');native.free(owner)
        after,new_rows=snapshot(rust('after','export',database))
        need(after!=before and len(new_rows)==5 and rust('after-digest','read-digest',database)==after,'Actual committed successor fixture')
        fresh=native.make();need(small(native.ask(fresh,EXPECTED+os.fsencode(database)),1,0)==after,'New native reader did not see committed successor')
        compare_rows(fresh,new_rows);successor_count=len(new_rows)
        need(small(native.ask(fresh,b''),3,0)==bytes(8),'Successor normal cleanup');native.free(fresh)
        need(observer.pending is None and not observer.errors,'Unpaired actual provider observation')
    except BaseException as error:
        failure=repr(error);(output/'failure.txt').write_text(traceback.format_exc())
    finally:
        if observer is not None:observer.release.set()
        if reader is not None and reader.is_alive():reader.join(10)
        reader_live=reader is not None and reader.is_alive()
        if reader_live:
            failure=(failure+'; ' if failure else '')+'Native reader remains live; outer worker deadline must reclaim it'
            LIVE_WORKERS.append((native,observer,callback,setter,reader))
        else:
            if setter is not None:setter(None)
            if native is not None:
                try:native.finish()
                except BaseException as error:failure=(failure+'; ' if failure else '')+'cleanup '+repr(error)
            if observer is not None:observer.journal.close()
        source_after=read_after(source_before);source_equal=source_after==source_before
        passed=failure is None and source_equal and not reader_live
        report={'schema':'trnm.hia.snapshot-held-wal-worker.v1','status':'HELD_WAL_PASS' if passed else 'FAIL',
            'scope':'Actual original writer commits during native held snapshot, qualification-only wrapper',
            'source_location':build_report['source_location'],'source_before':source_before,'source_after':source_after,
            'source_equal':source_equal,'failure':failure,'reader_still_live':reader_live,'reader_errors':reader_errors,
            'observer_errors':[] if observer is None else observer.errors,'pause':None if observer is None else observer.pause,
            'writer_completed_ns':writer_completed,'release_ns':release_ns,'original_calls':original_calls,
            'actual_provider_calls':0 if observer is None else len(observer.calls),
            'native_public_calls':0 if native is None else len(native.calls),
            'predecessor_complete_rows':retained_count,'successor_complete_rows':successor_count,
            'full_snapshot_qualification':False,'physical_qualified':False,'production_node_qualified':False,
            'rust_retirement_authorized':False,'source_finality_verified':False,'application_root_recomputed':False,
            'production_library':build_report['production_library'],
            'qualification_library':build_report['artifacts']['state-import-snapshot.so'],
            'exact_production_objects':build_report['exact_production_objects']}
        (output/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    return report

def qualify(production,output,original,reference):
    output=Path(output).absolute();need(output.resolve()==output and not output.exists() and ROOT not in output.parents,'Fresh external WAL qualification directory required')
    output.mkdir(mode=0o700);builder=None;failure=None;child=None;child_report=None;source_error=None
    try:
        builder=ObserverBuild(production,output/'observer-build');builder.run()
        argv=[sys.executable,'-B','-m','hia.platform.state_import_snapshot.qualification.wal_qualification',
              '--worker','--build',str(builder.output),'--output',str(output/'worker'),
              '--original',str(Path(original).absolute()),'--reference',str(Path(reference).absolute())]
        (output/'invocation.json').write_text(json.dumps({'argv':argv,'cwd':str(ROOT),'timeout_seconds':240,'cleanup_seconds':3,'owned_new_process_group':True},indent=2)+'\n')
        child=run_owned_worker(argv,output)
        if (output/'worker/report.json').is_file():child_report=json.loads((output/'worker/report.json').read_text())
        need(child['failure'] is None and child['leader_exit_code']==0 and child['owned_group_absent']
             and child['stderr']['bytes']==0 and child_report is not None and child_report['status']=='HELD_WAL_PASS',
             'Actual held-WAL worker did not pass')
    except BaseException as error:
        failure=repr(error);(output/'failure.txt').write_text(traceback.format_exc())
    finally:
        if child_report is None and (output/'worker/report.json').is_file():
            try:child_report=json.loads((output/'worker/report.json').read_text())
            except BaseException as error:failure=(failure+'; ' if failure else '')+'worker report '+repr(error)
        if builder is not None:
            try:builder.fence()
            except BaseException as error:source_error=repr(error)
        passed=failure is None and source_error is None and child_report is not None and child_report['status']=='HELD_WAL_PASS'
        controls=[{'id':name,'status':'PASS' if name=='held-wal-interleave' and passed else
                   'FAIL' if name=='held-wal-interleave' else 'NOT_EXECUTED'} for name in STRICT_CONTROLS]
        report={'schema':'trnm.hia.snapshot-held-wal-qualification.v1','status':'HELD_WAL_PASS' if passed else 'FAIL',
            'scope':'Only the held-WAL interleave control','worker':child_report,'failure':failure,'source_error':source_error,
            'worker_process':child,'worker_exit_code':None if child is None else child['leader_exit_code'],
            'strict_qualification':{'status':'FAIL','controls':controls,'missing_required_controls':[r['id'] for r in controls if r['status']!='PASS']},
            'full_snapshot_qualification':False,'full_qualification_passed':False,'physical_qualified':False,
            'production_node_qualified':False,'rust_retirement_authorized':False,'original_stream_full_gate_replaced':False,
            'physical_status':'NOT_EXECUTED_BY_THIS_SCOPED_QUALIFIER'}
        (output/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',action='store_true');parser.add_argument('--build',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path);parser.add_argument('--original',required=True,type=Path)
    parser.add_argument('--reference',required=True,type=Path);args=parser.parse_args()
    report=(worker if args.worker else qualify)(args.build,args.output,args.original,args.reference)
    print(json.dumps({key:report[key] for key in ('status','full_snapshot_qualification','failure')},sort_keys=True))
    return 0 if report['status']=='HELD_WAL_PASS' else 1

if __name__=='__main__':raise SystemExit(main())
