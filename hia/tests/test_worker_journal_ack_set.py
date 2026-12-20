"""Actual native Ack projection/membership against unchanged original functions."""
from pathlib import Path
import ast
import ctypes
import hashlib
import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import ExitStack

ROOT=Path(__file__).resolve().parents[2]
MAIN=ROOT/'trillionnium/crates/trnm-worker-agent/src/main.rs'
MAIN_SHA='479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d'
FILL=b'\xa7';U64=(1<<64)-1
BAD,SHORT,WORKSPACE=0xffffffff,0xfffffffe,0xfffffffb
FIELDS=('ts_unix_ms','task_id','status','commit_tx_hash','reveal_tx_hash','reason_code','run_id')

def sha(raw):return hashlib.sha256(raw).hexdigest()
def identity(path):
    raw=Path(path).read_bytes();return {'bytes':len(raw),'sha256':sha(raw)}
def save(path,value):Path(path).write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')

def sources():
    from hia.platform.worker_journal_ack_decode import qualify
    paths=set(qualify.source_paths())
    paths.update(ROOT/name for name in (
        'hia/src/worker_agent/journal_ack_set.hepta','hia/src/worker_agent/journal_ack_contains.hepta',
        'hia/src/worker_agent/journal_ack_set.md','hia/tools/generate_worker_journal_ack_set.py',
        'hia/tests/test_worker_journal_ack_set.py','hia/platform/worker_journal_ack_set/reference.rs'))
    todo=[p for p in paths if p.suffix=='.py'];checked=set()
    def add(parts):
        if not parts or parts[0]!='hia':return
        names=[ROOT.joinpath(*parts).with_suffix('.py')]
        names += [ROOT.joinpath(*parts[:i],'__init__.py') for i in range(1,len(parts)+1)]
        for p in names:
            if p.is_file() and p not in paths:paths.add(p);todo.append(p)
    while todo:
        p=todo.pop()
        if p in checked:continue
        checked.add(p);package=list(p.relative_to(ROOT).with_suffix('').parts[:-1])
        for node in ast.walk(ast.parse(p.read_text(),filename=str(p))):
            if isinstance(node,ast.Import):
                for n in node.names:add(n.name.split('.'))
            elif isinstance(node,ast.ImportFrom):
                prefix=package[:len(package)-node.level+1] if node.level else []
                target=prefix+(node.module.split('.') if node.module else [])
                add(target)
                for n in node.names:
                    if n.name!='*':add(target+n.name.split('.'))
    return {p.relative_to(ROOT).as_posix():identity(p) for p in sorted(paths)}

def original_source():
    from hia.tests.worker_retry_main_original import read_original_main
    main=read_original_main(MAIN)
    if sha(main)!=MAIN_SHA:raise AssertionError('Exact original main source changed')
    driver=(ROOT/'hia/platform/worker_journal_ack_set/reference.rs').read_bytes();declarations={}
    for name in ('load_acked','is_task_acked'):
        pattern=rb'(?ms)^pub\(crate\) fn '+name.encode()+rb'\(.*?^\}\n'
        matches=re.findall(pattern,main);marker=b'// ORIGINAL_'+name.upper().encode()
        if len(matches)!=1 or driver.count(marker)!=1:raise AssertionError('Ambiguous original declaration: '+name)
        declarations[name]=matches[0];driver=driver.replace(marker,matches[0])
    return driver,declarations

def compile_original(directory):
    from hia.tests.worker_retry_main_original import original_main_binding
    main_binding=original_main_binding(ROOT)
    driver,declarations=original_source();path=directory/'original.rs';path.write_bytes(driver)
    for name,raw in declarations.items():(directory/('original-'+name+'.rs')).write_bytes(raw)
    rustc=Path(shutil.which('rustc')).resolve(strict=True);before=identity(rustc)
    version=subprocess.check_output([rustc,'--version','--verbose'],timeout=15)
    if not version.startswith(b'rustc 1.95.0 ') or b'host: x86_64-unknown-linux-gnu\n' not in version:
        raise AssertionError('Pinned original standard-library toolchain required')
    (directory/'original-rustc-version.raw').write_bytes(version)
    artifact=directory/'original.elf';argv=[str(rustc),'--edition=2021','-O','-Dwarnings',str(path),'-o',str(artifact)]
    p=subprocess.run(argv,capture_output=True,timeout=60)
    (directory/'original-build.stdout.raw').write_bytes(p.stdout);(directory/'original-build.stderr.raw').write_bytes(p.stderr)
    if p.returncode or p.stdout or p.stderr or identity(rustc)!=before or original_source()!=(driver,declarations) or original_main_binding(ROOT)!=main_binding:
        raise AssertionError('Fresh exact original projection/membership build failed: '+p.stderr.decode(errors='replace'))
    save(directory/'original-build.json',{'argv':argv,'exit_code':p.returncode,'compiler':before,'artifact':identity(artifact),
        'original_main_binding':main_binding,'main_sha256':MAIN_SHA,'declarations':{n:{'bytes':len(r),'sha256':sha(r)} for n,r in declarations.items()},
        'original_functions_unchanged':True,'preceding_read_boundary':'typed fixture',
        'whole_original_journal_recompiled':False,'original_hashset_iteration_order_claimed':False})
    return artifact

def libraries(request):
    result={}
    for name,row in request['libraries'].items():
        if identity(row['path'])!=row['identity']:raise AssertionError('Actual native artifact changed')
        library=ctypes.CDLL(row['path']);function=library.f0
        function.argtypes=(ctypes.c_void_p,ctypes.c_uint64)*3;function.restype=ctypes.c_uint64
        result[name]=(library,function)
    return result

def invoke(function,raw,capacity,workspace):
    source=ctypes.create_string_buffer(raw,max(1,len(raw)))
    out=ctypes.create_string_buffer(FILL*capacity,max(1,capacity));work=ctypes.create_string_buffer(FILL*workspace,max(1,workspace))
    status=function(source,len(raw),out,capacity,work,workspace)
    if source.raw[:len(raw)]!=raw:raise AssertionError('Owned native input changed')
    return status,out.raw[:capacity],work.raw[:workspace]

def contains(function,values,query,capacity=25):
    source=ctypes.create_string_buffer(values,max(1,len(values)))
    key=ctypes.create_string_buffer(query,max(1,len(query)))
    out=ctypes.create_string_buffer(FILL*capacity,max(1,capacity))
    status=function(source,len(values),key,len(query),out,capacity)
    if source.raw[:len(values)]!=values or key.raw[:len(query)]!=query:raise AssertionError('Membership changed an owned input')
    return status,out.raw[:capacity]

def row(task,status='accepted',optional=False):
    return {'ts_unix_ms':(1<<128)-1 if optional else 0,'task_id':task,'status':status,
        'commit_tx_hash':'先行🙂' if optional else None,'reveal_tx_hash':'' if optional else None,
        'reason_code':'\0\n' if optional else None,'run_id':'run' if optional else None}

def typed_view(function,records,sequence,directory):
    raw_journal=bytearray(b'\n');entries=[];oracle=bytearray(b'WJAKOR01'+struct.pack('<Q',len(records)))
    started=time.monotonic()
    for index,record in enumerate(records):
        value=[record[n] for n in FIELDS] if sequence else dict(reversed(list(record.items())))
        raw=b' \t'+json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()+b' '
        offset=len(raw_journal);raw_journal.extend(raw+b'\n')
        status,out,work=invoke(function,raw,len(raw)+1024+17,len(raw)+17)
        if status!=0:raise AssertionError('Actual Ack decoder refused a typed success fixture')
        words=struct.unpack_from('<32Q',out)
        if out[:8]!=b'WJACKR01' or words[1]>len(raw)+1024 or words[4:6]!=(0,0):
            raise AssertionError('Actual Ack decoder success envelope differs')
        if out[len(raw)+1024:]!=FILL*17 or work[len(raw):]!=FILL*17:
            raise AssertionError('Ack decoder changed owned suffix')
        entries.append((index+2,offset,len(raw),out[:words[1]]))
        status_bytes=record['status'].encode();oracle.extend(struct.pack('<2Q',record['task_id'],len(status_bytes))+status_bytes)
    n=len(entries);blob=bytearray(160+40*n)
    for index,(physical,offset,length,record) in enumerate(entries):
        blob.extend(b'\0'*((-len(blob))%8));at=len(blob)
        struct.pack_into('<5Q',blob,160+40*index,physical,offset,length,at,len(record));blob.extend(record)
    size=len(blob);raw_bytes=len(raw_journal)
    header=[int.from_bytes(b'WJTRD01\0','little'),size,1,n,raw_bytes,n+1,160,40,160+40*n,256,
            64<<20,100000,1,(size+4095)&~4095,1,raw_bytes,0,0,0,0]
    struct.pack_into('<20Q',blob,0,*header)
    (directory/'raw-journal.raw').write_bytes(raw_journal);(directory/'typed-view.raw').write_bytes(blob)
    (directory/'oracle-input.raw').write_bytes(oracle)
    return bytes(blob),{'actual_decoder_calls':len(records),'raw_bytes':raw_bytes,'typed_view_bytes':len(blob),
                       'decoder_and_framing_seconds':time.monotonic()-started}

def oracle(request,directory,queries):
    original=Path(request['original']['path'])
    if identity(original)!=request['original']['identity']:raise AssertionError('Original observer changed')
    query_bytes=struct.pack('<Q',len(queries))+b''.join(struct.pack('<Q',n) for n in queries)
    (directory/'queries.raw').write_bytes(query_bytes)
    argv=[str(original),str(directory/'oracle-input.raw')]
    p=subprocess.run(argv,input=query_bytes,capture_output=True,timeout=90)
    (directory/'original.stdout.raw').write_bytes(p.stdout);(directory/'original.stderr.raw').write_bytes(p.stderr)
    save(directory/'original.command.json',{'argv':argv,'exit_code':p.returncode,'stdin_sha256':sha(query_bytes),
        'stdout_sha256':sha(p.stdout),'stderr_sha256':sha(p.stderr),'artifact':identity(original)})
    if p.returncode or p.stderr or len(p.stdout)<16:raise AssertionError('Original set/membership observer failed')
    count,number=struct.unpack_from('<2Q',p.stdout)
    if number!=len(queries) or len(p.stdout)!=16+8*count+number:raise AssertionError('Original observer framing differs')
    values=b'WJACKS01'+struct.pack('<Q',count)+p.stdout[16:16+8*count]
    return values,p.stdout[16+8*count:]

def composition(request,products,case,directory):
    directory.mkdir();records=case['records'];queries=case['queries']
    blob,proof=typed_view(products['decode'][1],records,case.get('sequence',False),directory)
    expected,members=oracle(request,directory,queries);needed_work=64+8*len(records)
    started=time.monotonic()
    status,out,work=invoke(products['set'][1],blob,len(expected)+17,needed_work+17)
    seconds=time.monotonic()-started
    if status!=len(expected) or out!=expected+FILL*17 or work[needed_work:]!=FILL*17:
        raise AssertionError('Native accepted task set differs from unchanged original HashSet projection')
    words=struct.unpack_from('<8Q',work);unique=struct.unpack_from('<Q',expected,8)[0]
    if words!=(len(expected),len(records),sum(r['status']=='accepted' for r in records),unique,needed_work,1,0,0):
        raise AssertionError('Native set measurement differs')
    if work[64:64+8*unique]!=expected[16:]:raise AssertionError('Native unique scratch set differs')
    for query,wanted in zip(queries,members,strict=True):
        code,result=contains(products['contains'][1],out[:status],struct.pack('<Q',query))
        if code or result!=struct.pack('<Q',wanted)+FILL*17:
            raise AssertionError('Native membership differs from unchanged original contains')
    (directory/'native-set.raw').write_bytes(out[:status]);(directory/'native-workspace.raw').write_bytes(work)
    result={'name':case['name'],**proof,'records':len(records),'unique_ids':unique,'queries':len(queries),
            'projection_seconds':seconds,'original_native_equal':True,'set_sha256':sha(expected)}
    save(directory/'result.json',result)
    return blob,expected,result

def capacity_observe(request,products,directory):
    case={'name':'capacity-base','records':[row(0),row(U64,'accepted',True),row(0,'rejected')],'queries':[0,1,U64]}
    blob,values,baseline=composition(request,products,case,directory/'baseline')
    need=len(values);work_need=64+8*3;rows=[]
    for capacity in (0,1,15,need-1,need,need+17):
        code,out,work=invoke(products['set'][1],blob,capacity,work_need+17)
        if code!=(SHORT if capacity<need else need) or work[work_need:]!=FILL*17:
            raise AssertionError('Native set output capacity admission differs')
        if capacity<need and out!=FILL*capacity:raise AssertionError('Short set output was partly published')
        if struct.unpack_from('<Q',work)[0]!=need:raise AssertionError('Complete set size was not measured')
        rows.append({'kind':'set-output','capacity':capacity,'status':code})
    for capacity in (0,1,63,64,work_need-1):
        code,out,work=invoke(products['set'][1],blob,need+17,capacity)
        if code!=WORKSPACE or out!=FILL*(need+17) or work!=FILL*capacity:raise AssertionError('Short set workspace was modified')
        rows.append({'kind':'set-work','capacity':capacity,'status':code})
    wrong=bytearray(blob);struct.pack_into('<Q',wrong,16,2)
    for label,value in (('empty',b''),('wrong-kind',bytes(wrong)),('incomplete',blob[:-1])):
        code,out,work=invoke(products['set'][1],value,need+17,work_need+17)
        if code!=BAD or out!=FILL*(need+17) or work!=FILL*(work_need+17):raise AssertionError('Invalid private set source was published')
        rows.append({'kind':label,'status':code})
    for capacity in (0,1,7):
        code,out=contains(products['contains'][1],values,struct.pack('<Q',0),capacity)
        if code!=SHORT or out!=FILL*capacity:raise AssertionError('Short membership result changed')
        rows.append({'kind':'contains-output','capacity':capacity,'status':code})
    for query in (b'',b'\0'*7,b'\0'*9):
        code,out=contains(products['contains'][1],values,query)
        if code!=BAD or out!=FILL*25:raise AssertionError('Malformed scalar query changed result')
        rows.append({'kind':'query-length','capacity':len(query),'status':code})
    save(directory/'capacity.json',rows)
    return {'kind':'capacity','calls':len(rows),'all_atomic':True,**baseline}

def native_worker():
    import resource
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_AS,(1024<<20,1024<<20))
    resource.setrlimit(resource.RLIMIT_CPU,(150,150))
    request=json.load(sys.stdin);directory=Path(request['directory']);directory.mkdir();products=libraries(request)
    if request['kind']=='capacity':result=capacity_observe(request,products,directory)
    else:
        if request['kind']=='large':
            records=[row(((i%50000)*0x9e3779b97f4a7c15)&U64,'rejected' if i%3==1 else 'accepted') for i in range(100000)]
            cases=[{'name':'actual-100000-decodes','records':records,'queries':[0,U64,0x9e3779b97f4a7c15],'sequence':True}]
        else:cases=request['cases']
        rows=[]
        for i,case in enumerate(cases):
            _,_,result=composition(request,products,case,directory/f'{i:04d}');rows.append(result)
        save(directory/'observations.json',rows)
        result={'kind':request['kind'],'cases':len(rows),'actual_decoder_calls':sum(r['actual_decoder_calls'] for r in rows),
            'queries':sum(r['queries'] for r in rows),'unique_ids':sum(r['unique_ids'] for r in rows),'zero_differences':True}
    for n,info in request['libraries'].items():
        if identity(info['path'])!=info['identity']:raise AssertionError('Product changed after native calls')
    if any(n.startswith('hia') or n.startswith('hepta') for n in sys.modules):raise AssertionError('Compiler loaded in native-only observer')
    print(json.dumps(result,sort_keys=True),flush=True)

class WorkerJournalAckSet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hia.tests.native_support import NativeModule
        from hia.platform.worker_journal_ack_decode import build
        retained=os.environ.get('HIA_WORKER_JOURNAL_ACK_SET_EVIDENCE')
        if retained:
            cls.directory=Path(retained);cls.directory.mkdir(parents=True,exist_ok=False)
        else:
            cls.temporary=tempfile.TemporaryDirectory(prefix='trnm-journal-ack-set-');cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory=Path(cls.temporary.name)
        cls.before=sources();save(cls.directory/'source-before.json',cls.before)
        for name in cls.before:
            p=cls.directory/'source'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,p)
        cls.original=compile_original(cls.directory)
        cls.stack=ExitStack();cls.addClassCleanup(cls.stack.close);cls.products={};cls.observations=[]
        for backend in ('direct','selfhost'):
            destination=cls.directory/backend;destination.mkdir();products={}
            library,proof=build.build(destination/'decode',backend)
            products['decode']={'path':str(library),'identity':identity(library)}
            for name,stem in (('set','journal_ack_set'),('contains','journal_ack_contains')):
                module=cls.stack.enter_context(NativeModule(ROOT/('hia/src/worker_agent/'+stem+'.hepta'),backend=backend,byte_exports=('f0',)))
                path=destination/(name+'.so');shutil.copy2(module.library,path)
                save(destination/(name+'-build.json'),module.receipt)
                products[name]={'path':str(path),'identity':identity(path)}
            cls.products[backend]=products

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls,'observations'):
            after=sources();save(cls.directory/'source-after.json',after);save(cls.directory/'observations.json',cls.observations)
            if after!=cls.before:raise AssertionError('Projection source changed during native qualification')
            save(cls.directory/'summary.json',{'status':'OBSERVATIONS_COMPLETE','source_inputs':len(after),'source_unchanged':True,
                'observations':len(cls.observations),'whole_read_owner_exercised':False,'whole_worker_native':False,
                'rust_retired':False,'production_activation':False})

    def observe(self,backend,kind,**extra):
        name=self._testMethodName+'-'+backend;destination=self.directory/name
        request={'kind':kind,'directory':str(destination),'libraries':self.products[backend],
            'original':{'path':str(self.original),'identity':identity(self.original)},**extra}
        save(self.directory/(name+'.request.json'),request)
        started=time.monotonic();argv=[sys.executable,'-I','-S','-B',str(Path(__file__)),'--native-worker']
        p=subprocess.run(argv,input=json.dumps(request).encode(),capture_output=True,timeout=180)
        (self.directory/(name+'.stdout.raw')).write_bytes(p.stdout);(self.directory/(name+'.stderr.raw')).write_bytes(p.stderr)
        save(self.directory/(name+'.command.json'),{'argv':argv,'exit_code':p.returncode,'seconds':time.monotonic()-started,
            'timeout_seconds':180,'stdout_sha256':sha(p.stdout),'stderr_sha256':sha(p.stderr)})
        self.assertEqual(p.returncode,0,p.stderr.decode(errors='replace'));self.assertFalse(p.stderr)
        result={'test':self._testMethodName,'backend':backend,**json.loads(p.stdout)};self.observations.append(result)
        return result

    def test_exact_status_unsigned_ids_and_duplicate_semantics(self):
        statuses=['accepted','Accepted','ACCEPTED','accepted ',' accepted','accepted\0','accepted🙂','accepted\n',
                  'accept','acceptedaccepted','rejected','pending','','雪','\0','aсcepted']
        cases=[{'name':'empty','records':[],'queries':[0,U64]}]
        ids=[0,1,2,1<<31,1<<32,(1<<63)-1,1<<63,U64-1,U64]
        for index,status in enumerate(statuses):
            records=[row(n,status,optional=index%2==0) for n in reversed(ids)]
            cases.append({'name':'status-'+str(index),'records':records,'queries':ids+[3], 'sequence':index%2==1})
        for index,records in enumerate(([row(7),row(7,'rejected')],[row(7,'rejected'),row(7)],
                [row(0),row(U64),row(0),row(U64,'rejected')],[row(1,'rejected')]*8,[row(U64)]*8)):
            cases.append({'name':'duplicates-'+str(index),'records':records,'queries':[0,1,7,U64],'sequence':bool(index%2)})
        for backend in self.products:self.observe(backend,'ordinary',cases=cases)

    def test_seeded_projection_order_and_membership(self):
        rng=random.Random(0xacc70609);cases=[]
        for index in range(32):
            ids=[rng.getrandbits(64) for _ in range(17)]+[0,U64,1<<63]
            records=[row(rng.choice(ids),rng.choice(['accepted','accepted','rejected','accepted\0']),rng.randrange(2)==1)
                     for _ in range(rng.randrange(1,180))]
            cases.append({'name':'seeded-'+str(index),'records':records,'queries':ids[:6]+[0,U64,rng.getrandbits(64)],'sequence':index%2==1})
        for backend in self.products:self.observe(backend,'ordinary',cases=cases)

    def test_owned_spans_and_complete_measurement(self):
        for backend in self.products:
            result=self.observe(backend,'capacity');self.assertEqual(result['calls'],20)

    def test_100000_actual_decodes_then_native_set_and_membership(self):
        result=self.observe('selfhost','large')
        self.assertEqual(result['actual_decoder_calls'],100000);self.assertEqual(result['unique_ids'],50000)

if __name__=='__main__':
    if sys.argv[1:]==['--native-worker']:native_worker()
    else:unittest.main()
