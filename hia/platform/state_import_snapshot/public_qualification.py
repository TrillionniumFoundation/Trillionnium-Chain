"""Scoped non-traced snapshot qualification against real original Rust/SQLite.

This qualification client sees only four opaque public entries. It never provides a
provider reply, row ticket, digest decision, SQL continuation or private span.
"""
from __future__ import annotations
import argparse, ctypes, hashlib, json, os, shutil, sqlite3, struct, subprocess, sys, time, traceback
from pathlib import Path

EXPECTED=b'0A'*32+b'0B'*32

def identity(path):
    raw=Path(path).read_bytes(); return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def need(value,message):
    if not value: raise AssertionError(message)
def small(raw,op,status):
    need(len(raw)>=32 and raw[:8]==b'SNPR0001',('small frame',len(raw),raw[:40].hex()))
    actual,code,n=struct.unpack_from('<3Q',raw,8)
    need((actual,code,n)==(op,status,len(raw)-32),('small fields',actual,code,n,op,status))
    return raw[32:]
def query(op,arg=0):return b'SNPQ0001'+struct.pack('<2Q',op,arg)
def snapshot(raw):
    need(len(raw)>=272,'Original full snapshot')
    rows=[];at=272
    while at<len(raw):
        n,k,v=struct.unpack_from('<3I',raw,at);digest=raw[at+12:at+44];at+=44
        need(at+n+k+v<=len(raw),'Original row extent')
        fields=(raw[at:at+n],raw[at+n:at+n+k],raw[at+n+k:at+n+k+v]);at+=n+k+v
        rows.append((fields,digest))
    need(at==len(raw) and int.from_bytes(raw[192:200],'big')==len(rows),'Original count')
    return raw[:240],rows

class Client:
    def __init__(self,build,out):
        self.build,self.out=build,out;self.calls=[];self.results={};self.owners=set()
        self.report=json.loads((build/'build.json').read_text());need(self.report['status']=='PASS','Native build not PASS')
        for name,expected in self.report['artifacts'].items():need(identity(build/name)==expected,('Artifact changed',name))
        self.library=ctypes.CDLL(str(build/'state-import-snapshot.so'))
        prefix='trnm_state_import_snapshot_v1_'
        self.new=getattr(self.library,prefix+'new');self.new.argtypes=[];self.new.restype=ctypes.c_void_p
        self.invoke=getattr(self.library,prefix+'invoke');self.invoke.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_uint64,ctypes.POINTER(ctypes.c_void_p),ctypes.POINTER(ctypes.c_uint64)];self.invoke.restype=ctypes.c_uint64
        self.drop=getattr(self.library,prefix+'free');self.drop.argtypes=[ctypes.c_void_p];self.drop.restype=None
        self.release=getattr(self.library,prefix+'result_free');self.release.argtypes=[ctypes.c_void_p];self.release.restype=None
        for name in ('f0','trnm_snapshot_coordinator_step','trnm_snapshot_rows_step','trnm_snapshot_driver_invoke'):
            try:getattr(self.library,name)
            except AttributeError:pass
            else:raise AssertionError(('Private export escaped',name))
    def make(self):
        value=self.new();need(value,'Native owner allocation');self.owners.add(value);return value
    def free(self,owner):
        need(owner in self.owners,'Exactly owned context');self.drop(owner);self.owners.remove(owner)
    def ask(self,owner,raw,*,expected_driver=0,retain=False):
        need(owner in self.owners,'Live owned context')
        index=len(self.calls);p=self.out/f'call-{index:04d}'
        p.with_suffix('.input.raw').write_bytes(raw)
        source=ctypes.create_string_buffer(raw+bytes([0xA5])*16)
        result=ctypes.c_void_p();size=ctypes.c_uint64()
        row={'index':index,'input':identity(p.with_suffix('.input.raw')),'expected_driver':expected_driver}
        self.calls.append(row)
        (self.out/'calls.json').write_text(json.dumps(self.calls,indent=2)+'\n')
        code=self.invoke(owner,source,len(raw),ctypes.byref(result),ctypes.byref(size))
        need(source.raw[:len(raw)+16]==raw+bytes([0xA5])*16,'Readonly public request changed')
        row.update(driver=code,result_bytes=size.value)
        need(code==expected_driver,('Native driver',index,code,expected_driver))
        if code:
            need(not result.value and not size.value,'Refusal published result');return None
        need(result.value and size.value<=16843000,'Published result extent')
        answer=ctypes.string_at(result.value,size.value)
        p.with_suffix('.output.raw').write_bytes(answer);row['output']=identity(p.with_suffix('.output.raw'))
        (self.out/'calls.json').write_text(json.dumps(self.calls,indent=2)+'\n')
        if retain:
            self.results[result.value]=(size.value,answer);return answer,result.value
        self.release(result.value);return answer
    def release_result(self,pointer):
        n,expected=self.results.pop(pointer)
        need(ctypes.string_at(pointer,n)==expected,'Independent result changed across owner lifetime')
        self.release(pointer)
    def finish(self):
        for owner in tuple(self.owners):self.free(owner)
        for result in tuple(self.results):self.release_result(result)

def run(build, output, original_path, original_report_path, repository):
    from types import SimpleNamespace
    args=SimpleNamespace(build=Path(build),output=Path(output))
    ORIGINAL,ORIGINAL_REPORT,REPO=Path(original_path),Path(original_report_path),Path(repository)
    out=args.output.absolute();out.mkdir(mode=0o700)
    code=Path(__file__).absolute();source_before={str(code):identity(code),str(ORIGINAL):identity(ORIGINAL),str(ORIGINAL_REPORT):identity(ORIGINAL_REPORT)}
    original=json.loads(ORIGINAL_REPORT.read_text());need(source_before[str(ORIGINAL)]==original['original']['snapshot_executable'],'Original executable identity differs')
    for name in ('trillionnium/crates/trnm-state-import/src/lib.rs','hia/tests/rust_state_import_snapshot_shadow_reference.rs','trillionnium/Cargo.lock','rust-toolchain.toml'):
        value=identity(REPO/name);need(value==original['build']['source_inputs'][name],('Original source changed',name));source_before[str(REPO/name)]=value
    (out/'diagnostic-source.py').write_bytes(code.read_bytes())
    native=None;controls=[];oracles=[];failure=None;started=time.monotonic_ns()
    artifact_before={};artifact_after={};artifact_errors=[]
    def passed(name,**facts):
        controls.append({'name':name,'status':'PASS',**facts});print(json.dumps(controls[-1]),flush=True)
    def rust(name,*arguments,okay=True):
        argv=[str(ORIGINAL),*map(str,arguments)]
        try:p=subprocess.run(argv,capture_output=True,timeout=90)
        except subprocess.TimeoutExpired as error:
            (out/(name+'.rust.stdout')).write_bytes(error.stdout or b'')
            (out/(name+'.rust.stderr')).write_bytes(error.stderr or b'')
            oracles.append({'name':name,'argv':argv,'exit_code':None,'timed_out':True,
                'stdout':identity(out/(name+'.rust.stdout')),'stderr':identity(out/(name+'.rust.stderr'))})
            raise
        (out/(name+'.rust.stdout')).write_bytes(p.stdout);(out/(name+'.rust.stderr')).write_bytes(p.stderr)
        row={'name':name,'argv':[str(ORIGINAL),*map(str,arguments)],'exit_code':p.returncode,'stdout':identity(out/(name+'.rust.stdout')),'stderr':identity(out/(name+'.rust.stderr'))};oracles.append(row)
        need((p.returncode==0)==okay,('Original acceptance',name,p.returncode,p.stderr[-800:]))
        if okay:need(not p.stderr,('Original stderr',name,p.stderr))
        return p.stdout
    def opened(db):
        owner=native.make();raw=native.ask(owner,EXPECTED+os.fsencode(db));meta=small(raw,1,0);need(len(meta)==240,'Complete metadata');return owner,meta
    def rejected(db,name,*,binding=EXPECTED):
        rust(name+'-refused','read-digest',db,okay=False)
        owner=native.make();raw=native.ask(owner,binding+os.fsencode(db));released=small(raw,0,100);need(len(released)==8,'Actual cleanup count')
        small(native.ask(owner,query(1)),0,65);small(native.ask(owner,b''),3,0);native.free(owner)
        return int.from_bytes(released,'little')
    def exact_row(raw,index,row):
        fields,digest=row
        need(len(raw)>=64 and raw[:8]==b'SVPR0001','Actual row reply')
        op,seq,status,result,length,owners,allocated=struct.unpack_from('<7Q',raw,8)
        need(op==6 and seq>0 and status==0 and result==index and length==len(raw)-64,'Actual row header')
        need(raw[64:]==struct.pack('<3Q',*map(len,fields))+b''.join(fields)+digest,('Whole original row',index))
    try:
        build_record=json.loads((args.build/'build.json').read_text())
        need(build_record['status']=='PASS','Native build not PASS')
        artifact_before={str(args.build/name):identity(args.build/name) for name in build_record['artifacts']}
        need(artifact_before=={str(args.build/name):expected for name,expected in build_record['artifacts'].items()},
             'Native artifacts differ before public execution')
        native=Client(args.build.absolute(),out)
        for name,command,count in (('empty','seed',0),('ordinary','seed',17),('rich','seed-rich',None),('stream','seed-stream',None)):
            db=out/(name+'.db');rust('seed-'+name,command,db,*(() if count is None else (count,)))
            expected,rows=snapshot(rust('export-'+name,'export',db));need(rust('digest-'+name,'read-digest',db)==expected,'Original API metadata agreement')
            owner,observed=opened(db);need(observed==expected,('Native metadata',name))
            for index,row in enumerate(rows):exact_row(native.ask(owner,query(2,index)),index,row)
            for missing in (len(rows),18446744073709551615):
                raw=native.ask(owner,query(2,missing));need(len(raw)==64 and raw[:8]==b'SVPR0001' and struct.unpack_from('<Q',raw,24)[0]==86,'Actual missing row refusal')
            for bad in (b'x',b'SVPR0001'+bytes(16),query(99),query(1,1),query(3,1),EXPECTED+os.fsencode(db)):
                raw=native.ask(owner,bad);need(raw[:8]==b'SNPR0001' and struct.unpack_from('<Q',raw,16)[0]==64,'Strict public request refusal')
            native.ask(owner,b'x'*641,expected_driver=104)
            need(small(native.ask(owner,query(1)),1,0)==expected,'Refused request changed immutable metadata')
            raw,retained=native.ask(owner,query(2,len(rows)-1) if rows else query(1),retain=True)
            if rows:exact_row(raw,len(rows)-1,rows[-1])
            else:need(small(raw,1,0)==expected,'Retained empty metadata')
            need(small(native.ask(owner,b''),3,0)==bytes(8),'Actual normal provider reset count')
            small(native.ask(owner,query(1)),0,65);need(small(native.ask(owner,b''),3,0)==b'','Repeated close did not claim reset')
            native.free(owner);native.release_result(retained)
            passed('opaque-'+name+'-original-metadata-full-rows-lifetime',rows=len(rows),largest_value=max((len(r[0][2]) for r in rows),default=0))
        a,ma=opened(out/'empty.db');b,mb=opened(out/'rich.db')
        native.free(a);need(small(native.ask(b,query(1)),1,0)==mb,'Independent owner destroyed');native.free(b)
        passed('independent-owner-private-custody')
        base=out/'ordinary.db'
        for name,sql in (
            ('row-substitution',"UPDATE migration_delta_rows_v0 SET value=x'00'"),
            ('wrong-digest',"UPDATE migration_delta_meta_v0 SET rows_digest=zeroblob(32)"),
            ('zero-context',"UPDATE migration_delta_meta_v0 SET target_context_digest=zeroblob(32)"),
            ('extra-schema','CREATE TABLE not_in_original_schema (x INTEGER)'),
        ):
            db=out/(name+'.db');shutil.copyfile(base,db)
            connection=sqlite3.connect(db);connection.execute(sql);connection.commit();connection.close()
            released=rejected(db,name);passed('actual-persisted-'+name+'-refusal',actual_cleanup_resources=released)
        linked=out/'linked.db';linked.symlink_to(base)
        need(rejected(linked,'symlink')==0,'Path refusal opened a provider resource')
        passed('original-path-symlink-refusal-before-open')
        db=out/'retained-after-physical-change.db';shutil.copyfile(base,db)
        expected,rows=snapshot(rust('retained-before','export',db));owner,meta=opened(db)
        connection=sqlite3.connect(db);connection.execute("UPDATE migration_delta_rows_v0 SET value=x'ff'");connection.commit();connection.close()
        need(small(native.ask(owner,query(1)),1,0)==expected,'Retained metadata followed disk mutation')
        for index,row in enumerate(rows):exact_row(native.ask(owner,query(2,index)),index,row)
        native.free(owner);rejected(db,'mutated-new-open')
        passed('complete-private-snapshot-survives-physical-database-change')
        # Exact read_snapshot scope: a persisted application root is retained,
        # not silently recomputed by this owner or by the host diagnostic.
        db=out/'unrecomputed-root.db';shutil.copyfile(base,db)
        connection=sqlite3.connect(db);connection.execute('UPDATE migration_delta_meta_v0 SET state_root=?',(bytes([91])*32,));connection.commit();connection.close()
        expected=rust('root-readback','read-digest',db);owner,observed=opened(db)
        need(observed==expected and observed[160:192]==bytes([91])*32,'Read-snapshot scope changed');native.free(owner)
        rust('root-export-integrity','export',db,okay=False)
        passed('original-read-snapshot-scope-does-not-claim-root-recomputation')
        native.finish()
    except BaseException as error:
        failure=repr(error);(out/'failure.txt').write_text(traceback.format_exc())
    finally:
        if native is not None:
            try:native.finish()
            except BaseException as error:failure=repr(error) if failure is None else failure+'; cleanup '+repr(error)
        after={}
        for path in source_before:
            try:after[path]=identity(path)
            except BaseException as error:after[path]={'read_failure':repr(error)}
        source_ok=after==source_before
        for path in artifact_before:
            try:artifact_after[path]=identity(path)
            except BaseException as error:artifact_after[path]={'read_failure':repr(error)}
        if not artifact_before or artifact_after!=artifact_before:artifact_errors.append('Actual native/provider artifacts changed')
        report={'schema':'trnm.snapshot-private-custody-semantics.v1','status':'SEMANTIC_PASS' if failure is None and source_ok and not artifact_errors else 'FAIL',
            'source_location':'canonical' if Path(__file__).parent==REPO/'hia/platform/state_import_snapshot' else 'staging','full_qualification_passed':False,'physical_status':'NOT_EXECUTED_BY_THIS_SCOPED_QUALIFIER',
            'held_wal_interleave':'NOT_EXECUTED_SOURCE_DESIGN_ONLY','source_before':source_before,'source_after':after,'source_equal':source_ok,
            'native_build':str(args.build.absolute()/'build.json'),'native_artifacts':None if native is None else native.report['artifacts'],
            'artifact_fence':{'status':'PASS' if not artifact_errors else 'FAIL','before':artifact_before,'after':artifact_after,'errors':artifact_errors},
            'actual_invocation':{'python':sys.executable,'argv':sys.argv,'cwd':str(Path.cwd())},'controls':controls,'original_calls':oracles,
            'native_public_calls':0 if native is None else len(native.calls),'elapsed_ns':time.monotonic_ns()-started,'failure':failure,
            'source_finality_verified':False,'application_root_recomputed':False,'full_100m_capacity_executed':False}
        (out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
        print(json.dumps({k:report[k] for k in ('status','native_public_calls','failure','physical_status','held_wal_interleave')}),flush=True)
    return report
