"""Required actual COMMIT/FINALIZE errors and CLOSE cleanup, with strict gaps retained."""
from __future__ import annotations
import argparse,ctypes,hashlib,json,os,pathlib,struct,subprocess,sys,time,traceback
from .build_sqlite_observer import SqliteObserverBuild,WRAPPED
from .sqlite_trace import MODES,audit_events
from .wal_qualification import run_owned_worker
from ..build import ROOT
root=ROOT
from hia.platform.state_import_snapshot.public_qualification import Client,EXPECTED,query,small,snapshot
from hia.platform.state_import_snapshot.qualification.arena_qualification import CALLBACK,EVENTS
from hia.platform.task_kernel.build_provider import environment_fence,identity,need

def raw_id(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def read_after(before):
    after={}
    for name in before:
        try:after[name]=identity(name)
        except BaseException as error:after[name]={'read_failure':repr(error)}
    return after

class NativeCalls:
    def __init__(self,out,contract,sqlite_fd):
        self.out=out;self.contract=contract;self.fields=contract['coordinator_fields'];self.sqlite_fd=sqlite_fd
        self.records=[];self.errors=[];self.pending=None;self.sql=None;self.heap=None;self.output=None
        self.seal=None;self.info=None;self.validated_before_sql=[];self.resets=[];self.row_closes=[]
        self.counts={name:0 for name in EVENTS.values()}
    def callback(self,event,phase,*values):
        try:self.observe(event,phase,values[:6],values[6],values[7])
        except BaseException as error:
            self.errors.append({'event':event,'phase':phase,'error':repr(error),'traceback':traceback.format_exc()})
    def observe(self,event,phase,args,result,error):
        need(event in EVENTS and phase in (0,1),'Unknown native observer event')
        if phase==0:
            need(self.pending is None,'Nested native wrapped call')
            self.counts[EVENTS[event]]+=1
            row={'event':EVENTS[event],'arguments':list(args),'before_ns':time.monotonic_ns(),
                 'errno_before':error,'index':len(self.records)}
            self.records.append(row);self.pending=(event,tuple(args),row)
            if event==1:
                need(args[3]==args[5]==1048576,'Actual private SQL buffer extent')
                self.sql=(args[2],args[4])
            elif event==2:
                need(0<=args[3]<=1048576,'Actual provider request extent')
                request=ctypes.string_at(args[2],args[3]);path=self.out/f"provider-{self.counts['provider']:04d}.request.raw"
                path.write_bytes(request);row['request']=identity(path)
                need(self.sql is not None,'Provider without observed continuation')
                state=self.sql[0]
                valid=ctypes.c_uint64.from_address(state+900112).value
                row['checked_hidden_candidate']=valid;row['sqlite_trace_bytes_before']=os.lseek(self.sqlite_fd,0,os.SEEK_CUR)
                if valid:
                    record={'native_call_index':row['index'],'provider_op':args[1],
                        'sql_phase':ctypes.c_uint64.from_address(state).value,
                        'snapshot_phase':ctypes.c_uint64.from_address(state+900000).value,
                        'hidden_owner':ctypes.c_uint64.from_address(state+900008).value,
                        'original_row_count':ctypes.c_uint64.from_address(state+900040).value,
                        'complete_candidate_validated':valid,'before_sql_ns':time.monotonic_ns(),
                        'sqlite_trace_bytes_before':row['sqlite_trace_bytes_before']}
                    self.validated_before_sql.append(record)
                    if len(self.validated_before_sql)==1:
                        need(self.seal is not None and self.info is not None,'SQL continued without actual private seal/info')
                        for label,address in zip(('state','work'),self.sql):
                            path=self.out/('hidden-seal-'+label+'.raw');path.write_bytes(ctypes.string_at(address,1048576))
                            record[label]=identity(path)
                        need(self.heap is not None,'No actual row mapping')
                        path=self.out/'hidden-seal-heap.raw';path.write_bytes(ctypes.string_at(*self.heap));record['heap']=identity(path)
            elif event==3:
                need(64<=args[1]<=1048576,'Actual row command extent')
                request=ctypes.string_at(args[0],args[1]);row['command']=raw_id(request)
                row['command_header']=request[:64].hex();row['operation']=struct.unpack_from('<Q',request,8)[0]
                self.heap=(args[4],args[5]);self.output=(args[2],args[3])
            return
        need(self.pending is not None and self.pending[:2]==(event,tuple(args)),'Native observation argument mismatch')
        _,_,row=self.pending;self.pending=None;row.update(result=result,errno_after=error,after_ns=time.monotonic_ns())
        if event==2:
            row['sqlite_trace_bytes_after']=os.lseek(self.sqlite_fd,0,os.SEEK_CUR)
            need(result<=args[5]<=1048576,'Actual provider result extent')
            path=self.out/f"provider-{self.counts['provider']:04d}.response.raw"
            path.write_bytes(ctypes.string_at(args[4],result));row['response']=identity(path)
        elif event==3:
            need(raw_id(ctypes.string_at(args[0],args[1]))==row['command'],'Native row command mutated')
            dispatch=result&0xffffffff;row['dispatch_u32']=dispatch
            if dispatch in (1,4):
                header=ctypes.string_at(args[2],64);words=struct.unpack('<8Q',header)
                row['reply_header']=header.hex()
                n=words[5];need(n<=args[3]-64,'Native row reply extent')
                if row['operation'] in (4,7):
                    path=self.out/('row-seal.raw' if row['operation']==4 else 'row-info.raw')
                    path.write_bytes(ctypes.string_at(args[2],64+n))
                    marker={'operation':row['operation'],'status':words[3],'result':words[4],
                            'payload_bytes':n,'reply':identity(path),'at_ns':time.monotonic_ns()}
                    if row['operation']==4:self.seal=marker
                    else:self.info=marker
                if dispatch==4:
                    path=self.out/f'row-close-{len(self.row_closes)}.heap.raw'
                    raw=ctypes.string_at(args[4],args[5]);path.write_bytes(raw)
                    self.row_closes.append({'all_zero':not any(raw),'heap':identity(path),'at_ns':time.monotonic_ns()})
        elif event==6:self.resets.append({'released_resources':result,'at_ns':time.monotonic_ns()})

def worker(build,out,original,reference,observed_original,exported,database,lane,mode):
    need(lane in ('native','original') and mode in MODES,'Unknown actual lane or case')
    build,original,reference,observed_original,out,exported,database=map(pathlib.Path,(build,original,reference,observed_original,out,exported,database))
    out.mkdir(mode=0o700);environment_fence(os.environ);failure=None;client=None;observer=None;started=time.monotonic_ns()
    expected,rows=snapshot(exported.read_bytes());need(len(rows)==6,'Complete six-row source fixture')
    production=json.loads((build/'build.json').read_text())
    captured={**production['source_before'],
        **{str(build/name):value for name,value in production['artifacts'].items()},
        **{str(path.resolve()):identity(path) for path in (pathlib.Path(__file__),build/'build.json',
                                                         original,reference,observed_original,exported,database)}}
    need(read_after(captured)==captured,'Captured SQLite observation source or image drift')
    before=captured
    report={'schema':'trnm.hia.snapshot-sqlite-worker.v1','lane':lane,'mode':mode,
        'worker_pid':os.getpid(),'strict_control_admitted':False,'source_before':before,
        'production_library':production['original_snapshot_library'],
        'production_provider':production['original_provider_library'],
        'exact_snapshot_objects':production['exact_snapshot_objects'],
        'exact_provider_objects':production['exact_provider_objects'],
        'full_snapshot_qualification':False,'full_qualification_passed':False,
        'physical_qualified':False,'production_node_qualified':False,'rust_retirement_authorized':False}
    events_file=out/'sqlite.raw';fd=os.open(events_file,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        environment={**os.environ,'TRNM_HIA_SNAPSHOT_LATE_SQL_CASE':mode,'TRNM_HIA_SNAPSHOT_LATE_SQL_FD':str(fd)}
        if lane=='original':
            argv=[str(observed_original),'read-digest',str(database)]
            p=subprocess.run(argv,env=environment,pass_fds=(fd,),capture_output=True,timeout=90)
            (out/'original.stdout.raw').write_bytes(p.stdout);(out/'original.stderr.raw').write_bytes(p.stderr)
            report['original']={'argv':argv,'exit_code':p.returncode,'stdout':raw_id(p.stdout),'stderr':raw_id(p.stderr),
                                'stderr_text':p.stderr.decode('utf-8','backslashreplace')}
            if mode=='passive':need(p.returncode==0 and p.stdout==expected and not p.stderr,'Passive full original metadata differs')
            else:
                expected_error={'commit-interrupt':b'Error: Sqlite("interrupted")\n',
                    'commit-authorization-denied':b'Error: Sqlite("not authorized")\n'}[mode]
                need(p.returncode==1 and not p.stdout and p.stderr==expected_error,
                     'Actual original failure did not preserve the complete expected error')
        else:
            os.environ.update({key:environment[key] for key in ('TRNM_HIA_SNAPSHOT_LATE_SQL_CASE','TRNM_HIA_SNAPSHOT_LATE_SQL_FD')})
            calls=out/'native-calls';calls.mkdir(mode=0o700)
            observer=NativeCalls(calls,json.loads((build/'snapshot-observer-contract.json').read_text()),fd)
            client=Client(build,calls);callback=CALLBACK(observer.callback)
            setter=client.library.trnm_snapshot_arena_observer_set
            setter.argtypes=[ctypes.c_void_p];setter.restype=None
            setter(ctypes.cast(callback,ctypes.c_void_p))
            owner=client.make();answer=client.ask(owner,EXPECTED+os.fsencode(database))
            if mode=='passive':
                need(small(answer,1,0)==expected,'Passive observed native metadata differs')
                for index,(fields,digest) in enumerate(rows):
                    raw=client.ask(owner,query(2,index))
                    need(raw[:8]==b'SVPR0001' and len(raw)>=64,'Actual native row frame')
                    op,seq,status,result,length,owners,allocated=struct.unpack_from('<7Q',raw,8)
                    need(op==6 and seq>0 and status==0 and result==index and length==len(raw)-64,'Actual row header')
                    need(raw[64:]==struct.pack('<3Q',*map(len,fields))+b''.join(fields)+digest,'Full original row differs')
                need(small(client.ask(owner,b''),3,0)==bytes(8),'Actual normal SQL cleanup count')
            else:
                refusal=small(answer,0,100);need(len(refusal)==8,'Late SQL failure did not return actual cleanup count')
                report['native_failure_frame']=answer.hex();report['actual_cleanup_resources']=int.from_bytes(refusal,'little')
                small(client.ask(owner,query(1)),0,65)
                small(client.ask(owner,b''),3,0)
            client.free(owner);client.finish();setter(None)
            provider=ctypes.CDLL(str(build/'provider.so'))
            finish=provider.trnm_snapshot_sql_observer_finish;finish.argtypes=[];finish.restype=ctypes.c_int
            need(finish()==0,'SQLite observer could not complete its real trace')
            need(not observer.errors and observer.pending is None,'Actual native observer error')
            need(observer.seal and observer.seal['status']==0 and observer.info and observer.info['status']==0,
                 'Missing real hidden candidate seal/info')
            need(observer.validated_before_sql and all(row['original_row_count']==6 for row in observer.validated_before_sql),
                 'Failure occurred before complete original rows and checked hidden candidate')
            report.update(native_public_calls=client.calls,complete_original_rows=len(rows),
                actual_private_seal=observer.seal,actual_private_info=observer.info,
                checked_candidate_before_sql=observer.validated_before_sql,
                actual_provider_resets=observer.resets,actual_row_close=observer.row_closes,
                native_call_counts=observer.counts,observer_errors=observer.errors)
            (out/'native-events.json').write_text(json.dumps(observer.records,indent=2,sort_keys=True)+'\n')
        os.fsync(fd);audited=audit_events(events_file,mode,lane);events=audited['records']
        (out/'sqlite-audit.json').write_text(json.dumps(audited,indent=2,sort_keys=True)+'\n')
        (out/'sqlite-events.json').write_text(json.dumps(events,indent=2,sort_keys=True)+'\n')
        if lane=='native':
            wanted=[(9,14),(5,15)]
            if mode!='commit-authorization-denied':wanted.append((7,16))
            if mode=='passive':wanted.extend(((9,17),(3,18)))
            need([(r['provider_op'],r['sql_phase']) for r in observer.validated_before_sql]==wanted,
                 'Real post-seal SQL continuation prefix differs')
            by_offset={pair['before']['file_offset']:pair for pair in audited['pairs'] if pair['depth']==0}
            bound=[]
            for row in observer.validated_before_sql:
                pair=by_offset.get(row['sqlite_trace_bytes_before'])
                need(pair is not None and pair['event']=={9:4,5:2,7:3,3:5}[row['provider_op']],
                     'Actual SQLite call does not start at the captured provider boundary')
                bound.append({'provider_op':row['provider_op'],'sql_phase':row['sql_phase'],
                    'sqlite_before_sequence':pair['before']['sequence'],
                    'sqlite_after_sequence':pair['after']['sequence'],'actual_code':pair['after']['code'],
                    'trace_bytes_before':row['sqlite_trace_bytes_before']})
            need(len(observer.row_closes)==1 and observer.row_closes[0]['all_zero'],
                 'Hidden native row heap was not actually erased by row close')
            need(len(observer.resets)==1 and observer.resets[0]['released_resources']=={
                'passive':0,'commit-interrupt':2,'commit-authorization-denied':1}[mode],
                'Real native provider release count differs')
            report['sqlite_to_checked_continuation']=bound
        faults=[r for r in events if r['event']==8]
        if mode=='passive':need(not faults and events[-1]['faults']==0,'Passive observer created a fault')
        else:need(len(faults)==1 and events[-1]['faults']==1,'Actual fixture was not reached exactly once')
        commit=[r for r in events if r['phase']==1 and r['event'] in (1,2,3) and
                bytes.fromhex(r['sql_hex']).rstrip(b'\0; \r\n\t')==b'COMMIT']
        if mode=='commit-interrupt':
            need(any(r['event']==3 and r['code']==9 for r in commit),'Actual COMMIT step did not return SQLITE_INTERRUPT')
            need(events[-1]['progress_calls']>=1,'No actual SQLite cancellation callback')
        if mode=='commit-authorization-denied':
            need(any(r['event'] in (1,2) and r['code']==23 for r in commit),'Actual COMMIT preparation did not return SQLITE_AUTH')
        report['sqlite']={'records':len(events),'faults':faults,'commit_calls':commit,
            'finalize_results':[r for r in events if r['event']==4 and r['phase']==1],
            'close_results':[r for r in events if r['event'] in (5,6) and r['phase']==1],
            'progress_callbacks':[r for r in events if r['event']==10],'finish':events[-1],'raw':identity(events_file),
            'audit':{key:audited[key] for key in ('commit_results','close_results','original_explicit_rollback',
                'live_external_handles_after','complete_internal_sqlite_call_graph_claimed','independent_close_failure_observed')},
            'start':events[0]}
    except BaseException as error:
        failure=repr(error);(out/'failure.txt').write_text(traceback.format_exc())
    finally:
        if client is not None:
            try:client.finish()
            except BaseException as error:failure=failure or repr(error)
        if client is not None:
            try:
                provider=ctypes.CDLL(str(build/'provider.so'))
                finish=provider.trnm_snapshot_sql_observer_finish;finish.argtypes=[];finish.restype=ctypes.c_int
                if finish()!=0:failure=failure or 'Actual SQLite observer finish failed during cleanup'
            except BaseException as error:failure=failure or repr(error)
        os.close(fd)
        for key in ('TRNM_HIA_SNAPSHOT_LATE_SQL_CASE','TRNM_HIA_SNAPSHOT_LATE_SQL_FD'):os.environ.pop(key,None)
    after=read_after(before)
    report.update(status='ACTUAL_CASE_PASS' if failure is None and before==after else 'FAIL',
                  failure=failure,source_after=after,source_equal=before==after,elapsed_ns=time.monotonic_ns()-started)
    (out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:report[k] for k in ('lane','mode','status','failure','source_equal','elapsed_ns')}))
    return report

def reject_changed_evidence(trace,output):
    """Negative reader tests use marked copies; none is execution evidence."""
    from .sqlite_trace import FIELDS,HEADER,decode_events,sql
    rows=decode_events(trace,'commit-interrupt')
    output.mkdir(mode=0o700)
    variants={}
    variants['missing-finalize']=[dict(row) for row in rows
        if not (row['event']==4 and sql(row)==b'COMMIT')]
    variants['changed-step']=[dict(row,code=101) if row['event']==3 and row['phase']==1
        and sql(row)==b'COMMIT' else dict(row) for row in rows]
    variants['claimed-close-error']=[dict(row,code=9) if row['event']==6 and row['phase']==1
        else dict(row) for row in rows]
    results={}
    for name,changed in variants.items():
        raw=bytearray()
        for index,row in enumerate(changed):
            row['sequence']=index+1;text=bytes.fromhex(row['sql_hex'])
            raw.extend(HEADER.pack(b'SQLQ0002',*(row[key] for key in FIELDS)));raw.extend(text)
        path=output/(name+'.rejection-only.raw');path.write_bytes(raw)
        error=None
        try:audit_events(path,'commit-interrupt','native')
        except ValueError as caught:error=repr(caught)
        need(error is not None,'Changed SQLite evidence was admitted: '+name)
        results[name]={'status':'REJECTED','reason':error,'artifact':identity(path),
                       'actual_execution_evidence':False}
    return results

def qualify(production,output,original,reference):
    from .sqlite_source import capture as capture_source_proof,original_package_events
    output=pathlib.Path(output).absolute();production=pathlib.Path(production).absolute()
    original=pathlib.Path(original).absolute();reference=pathlib.Path(reference).absolute()
    need(output.resolve()==output and not output.exists() and ROOT not in output.parents,
         'Fresh external SQLite qualification directory required')
    output.mkdir(mode=0o700);builder=None;failure=None;source_error=None;cases={};commands=[]
    source_before={};source_after={};source_proof=None;rejections={};started=time.monotonic_ns()
    def write(name,value):(output/name).write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')
    def command(name,argv,timeout):
        argv=list(map(str,argv));entry={'name':name,'argv':argv,'cwd':str(ROOT),'timeout_seconds':timeout}
        commands.append(entry);begin=time.monotonic_ns()
        try:
            actual=subprocess.run(argv,cwd=ROOT,capture_output=True,timeout=timeout)
            (output/(name+'.stdout.raw')).write_bytes(actual.stdout)
            (output/(name+'.stderr.raw')).write_bytes(actual.stderr)
            entry.update(completed=True,exit_code=actual.returncode,elapsed_ns=time.monotonic_ns()-begin)
            actual.check_returncode();return actual
        except subprocess.TimeoutExpired as error:
            (output/(name+'.stdout.raw')).write_bytes(error.stdout or b'')
            (output/(name+'.stderr.raw')).write_bytes(error.stderr or b'')
            entry.update(completed=False,timed_out=True,error=repr(error));raise
        except BaseException as error:
            for suffix in ('stdout','stderr'):
                path=output/(name+'.'+suffix+'.raw')
                if not path.exists():path.write_bytes(b'')
            entry.update(error=repr(error));raise
        finally:write('commands.json',commands)
    try:
        environment_fence(os.environ)
        builder=SqliteObserverBuild(production,output/'observer-build');builder.run()
        source_proof=capture_source_proof(production,reference,output)
        receipt,_,cargo_log=original_package_events(reference)
        need(identity(original)==receipt['original']['snapshot_executable'],'Original executable changed')
        selected=[row for row in receipt['commands'] if pathlib.Path(row['argv'][0]).name=='rustc'
                  and str(ROOT/'hia/tests/rust_state_import_snapshot_shadow_reference.rs') in row['argv']]
        need(len(selected)==1 and selected[0]['completed'] and selected[0]['exit_code']==0,
             'One actual unchanged original adapter compile command required')
        source_before.update(builder.report['source_before'])
        source_before.update(source_proof['source_before'])
        source_before.update({str(builder.output/name):value for name,value in builder.report['artifacts'].items()})
        source_before.update({str(path):identity(path) for path in
            (original,reference,cargo_log,builder.output/'build.json',pathlib.Path(__file__).resolve())})
        argv=list(selected[0]['argv']);observed_original=output/'observed-original'
        argv[argv.index('-o')+1]=str(observed_original)
        argv+=['-C','link-arg='+str(builder.output/'sqlite-observer.o')]
        for name in WRAPPED:argv+=['-C','link-arg=-Wl,--wrap='+name]
        for arg in argv:
            path=pathlib.Path(arg)
            if path.is_absolute() and path.is_file():source_before[str(path)]=identity(path)
            if arg.startswith('trnm_state_import='):
                path=pathlib.Path(arg.split('=',1)[1]);source_before[str(path)]=identity(path)
            if arg.startswith(('dependency=','native=')):
                directory=pathlib.Path(arg.split('=',1)[1])
                for path in directory.iterdir():
                    if path.is_file() and path.suffix in ('.rlib','.so','.a'):
                        source_before[str(path)]=identity(path)
        write('source-before-link.json',source_before)
        command('link-observed-original',argv,60)
        need(read_after(source_before)==source_before,'Original source/dependency changed during observation link')
        source_before[str(observed_original)]=identity(observed_original)
        database=output/'fixture.db'
        seed=command('original-seed',[original,'seed-stream',database],90)
        need(not seed.stdout and not seed.stderr,'Unchanged original fixture initialization failed')
        exported=command('original-export',[original,'export',database],90)
        digest=command('original-digest',[original,'read-digest',database],90)
        export_path=output/'original-export.stdout.raw'
        expected,rows=snapshot(exported.stdout)
        need(not exported.stderr and not digest.stderr and expected==digest.stdout and len(rows)==6
             and max(len(fields[2]) for fields,_ in rows)==16777216,
             'Complete original six-row/16MiB SQLite fixture required')
        source_before.update({str(path):identity(path) for path in (database,export_path)})
        write('source-before.json',source_before)
        for lane in ('original','native'):
            for mode in MODES:
                key=lane+'-'+mode;case=output/key;case.mkdir(mode=0o700)
                argv=[sys.executable,'-B','-m',
                    'hia.platform.state_import_snapshot.qualification.sqlite_qualification',
                    '--worker','--lane',lane,'--mode',mode,'--build',str(builder.output),
                    '--output',str(case/'worker'),'--original',str(original),'--reference',str(reference),
                    '--observed-original',str(observed_original),'--exported',str(export_path),'--database',str(database)]
                (case/'invocation.json').write_text(json.dumps({'argv':argv,'cwd':str(ROOT),
                    'timeout_seconds':240,'cleanup_seconds':3,'owned_new_process_group':True,
                    'ordinary_documented_sqlite_apis_only':True,'provider_return_replacement':False,
                    'illegal_memory_probe':False},indent=2,sort_keys=True)+'\n')
                process=run_owned_worker(argv,case)
                path=case/'worker/report.json'
                observed=json.loads(path.read_text()) if path.is_file() else None
                cases[key]={'process':process,'worker':observed}
                write('cases.json',cases)
                after=command('cold-export-after-'+key,[original,'export',database],90)
                need(not after.stderr and after.stdout==exported.stdout,
                     'Actual case changed the unchanged original cold snapshot: '+key)
                cases[key]['original_cold_export_after']={
                    'bytes':len(after.stdout),'sha256':hashlib.sha256(after.stdout).hexdigest()}
                write('cases.json',cases)
        for key,item in cases.items():
            process=item['process'];observed=item['worker']
            need(process['failure'] is None and not process['timed_out'] and process['leader_exit_code']==0
                 and process['owned_group_absent'] and process['stderr']['bytes']==0
                 and observed is not None and observed['status']=='ACTUAL_CASE_PASS'
                 and observed['failure'] is None and observed['source_equal'],
                 'Actual late SQLite case failed: '+key)
            start=observed['sqlite']['start']
            need(start['code']==source_proof['sqlite_version_number']
                 and start['sql_utf8']==source_proof['sqlite_source_id'],
                 'Actual runtime SQLite version/source differs from reviewed compiled source')
            need(observed['production_library']==builder.report['original_snapshot_library']
                 and observed['production_provider']==builder.report['original_provider_library']
                 and observed['exact_snapshot_objects']==builder.report['exact_snapshot_objects']
                 and observed['exact_provider_objects']==builder.report['exact_provider_objects'],
                 'Actual case used different captured production objects')
            need(not observed['strict_control_admitted']
                 and not observed['sqlite']['audit']['independent_close_failure_observed'],
                 'Partial SQLite evidence claimed strict or independent CLOSE failure')
        passive=cases['native-passive']['worker']
        for mode in MODES:
            actual=cases['native-'+mode]['worker']
            need(actual['complete_original_rows']==6 and not actual['observer_errors']
                 and actual['actual_private_seal']['reply']==passive['actual_private_seal']['reply']
                 and actual['actual_private_info']['reply']==passive['actual_private_info']['reply']
                 and actual['checked_candidate_before_sql'][0]['heap']==passive['checked_candidate_before_sql'][0]['heap'],
                 'Late failure did not retain the exact original-checked complete hidden candidate')
        rejections=reject_changed_evidence(output/'native-commit-interrupt/worker/sqlite.raw',
                                          output/'negative-evidence-reader')
    except BaseException as error:
        failure=repr(error);(output/'failure.txt').write_text(traceback.format_exc())
    finally:
        if builder is not None:
            try:builder.fence()
            except BaseException as error:source_error=repr(error)
        source_after=read_after(source_before)
        if source_after!=source_before:source_error=(source_error+'; ' if source_error else '')+'SQLite source/artifact changed'
        expected_cases={lane+'-'+mode for lane in ('original','native') for mode in MODES}
        passed=failure is None and source_error is None and set(cases)==expected_cases
        result={'schema':'trnm.hia.snapshot-sqlite-qualification.v1',
            'status':'SCOPED_RETURN_CHAINS_PASS' if passed else 'FAIL',
            'scope':'Actual post-seal COMMIT authorization/interruption, propagated FINALIZE error and real CLOSE cleanup',
            'cases':cases,'close_source_proof':source_proof,'negative_evidence_reader':rejections,
            'source_before':source_before,'source_after':source_after,'source_equal':source_before==source_after,
            'failure':failure,'source_error':source_error,'elapsed_ns':time.monotonic_ns()-started,
            'required_cases':sorted(expected_cases),'complete_original_rows':6,
            'independent_close_failure_observed':False,
            'unobserved_boundaries':['independent-CLOSE-error','independent-post-scan-SELECT-FINALIZE-error'],
            'strict_control_admitted':False,'strict_requirement_unchanged':True,
            'provider_return_replacement':False,'sqlite_return_replacement':False,
            'original_rust_sources_modified':False,'production_objects_modified':False,
            'full_snapshot_qualification':False,'full_qualification_passed':False,'physical_qualified':False,
            'production_node_qualified':False,'rust_retirement_authorized':False,'original_stream_full_gate_replaced':False}
        write('report.json',result)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',action='store_true');parser.add_argument('--lane',choices=('original','native'))
    parser.add_argument('--mode',choices=MODES);parser.add_argument('--build',required=True,type=pathlib.Path)
    parser.add_argument('--output',required=True,type=pathlib.Path)
    parser.add_argument('--original',required=True,type=pathlib.Path)
    parser.add_argument('--reference',required=True,type=pathlib.Path)
    parser.add_argument('--observed-original',type=pathlib.Path);parser.add_argument('--exported',type=pathlib.Path)
    parser.add_argument('--database',type=pathlib.Path);args=parser.parse_args()
    if args.worker:
        report=worker(args.build,args.output,args.original,args.reference,args.observed_original,
                      args.exported,args.database,args.lane,args.mode)
        return 0 if report['status']=='ACTUAL_CASE_PASS' else 1
    report=qualify(args.build,args.output,args.original,args.reference)
    print(json.dumps({key:report[key] for key in ('status','strict_control_admitted','failure')},sort_keys=True))
    return 0 if report['status']=='SCOPED_RETURN_CHAINS_PASS' else 1

if __name__=='__main__':raise SystemExit(main())
