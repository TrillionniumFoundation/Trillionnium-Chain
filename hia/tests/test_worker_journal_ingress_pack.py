"""Actual native parse/plan/pack/encode composition over owned typed records."""
from pathlib import Path
import ast
import base64
import copy
import ctypes
import hashlib
import json
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import ExitStack

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'hia/src/worker_agent/journal_ingress_pack.hepta'
FILL=b'\xa7'
LIMIT=64 << 20
BAD,SHORT,WORKSPACE=0xffffffff,0xfffffffe,0xfffffffb

def sha(raw):return hashlib.sha256(raw).hexdigest()
def identity(path):
    raw=Path(path).read_bytes();return {'bytes':len(raw),'sha256':sha(raw)}
def save(path,row):Path(path).write_text(json.dumps(row,sort_keys=True,indent=2)+'\n')

def sources():
    from hia.platform.worker_journal_ingress_decode import qualify
    paths=set(qualify.source_paths())
    paths.update(ROOT/name for name in (
        'hia/src/worker_agent/journal_ingress_pack.hepta','hia/src/worker_agent/journal_ingress_pack.md',
        'hia/tools/generate_worker_journal_ingress_pack.py','hia/tests/test_worker_journal_ingress_pack.py',
        'hia/src/worker_agent/journal_ingress_encode.hepta','hia/src/worker_agent/journal_ingress_encode.md',
        'hia/tools/generate_worker_journal_ingress_encode.py','hia/tests/test_worker_journal_ingress_encode.py',
        'hia/src/worker_agent/journal_lines_plan.hepta','hia/src/worker_agent/journal_lines_plan.md',
        'hia/src/bench/text.hepta','trillionnium/crates/trnm-worker-agent/src/worker_journal.rs'))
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

def load_libraries(request):
    result={}
    for name,row in request['libraries'].items():
        path=Path(row['path'])
        if identity(path)!=row['identity']:raise AssertionError('Actual native artifact changed: '+name)
        library=ctypes.CDLL(str(path));function=library.f0
        function.argtypes=(ctypes.c_void_p,ctypes.c_uint64)*3;function.restype=ctypes.c_uint64
        result[name]=(library,function)
    return result

def invoke(function,raw,capacity,workspace):
    source=ctypes.create_string_buffer(raw,max(1,len(raw)))
    output=ctypes.create_string_buffer(FILL*capacity,max(1,capacity))
    work=ctypes.create_string_buffer(FILL*workspace,max(1,workspace))
    value=function(source,len(raw),output,capacity,work,workspace)
    if source.raw[:len(raw)]!=raw:raise AssertionError('Owned native input changed')
    return value,output.raw[:capacity],work.raw[:workspace]

def view(raw_bytes,physical,entries,*,missing=0):
    """Only ownership/index framing; every record payload is an actual decoder result."""
    count=len(entries);payload=160+40*count
    blob=bytearray(payload)
    for i,(line,offset,length,record) in enumerate(entries):
        blob.extend(b'\0'*((-len(blob))%8));at=len(blob)
        struct.pack_into('<5Q',blob,160+40*i,line,offset,length,at,len(record));blob.extend(record)
    size=len(blob)
    header=[int.from_bytes(b'WJTRD01\0','little'),size,2,count,raw_bytes,physical,160,40,payload,256,
            LIMIT,100000,1,(size+4095)&~4095,1,raw_bytes,missing,0,0,0]
    struct.pack_into('<20Q',blob,0,*header)
    return bytes(blob)

def decode(function,raw,directory):
    minimum=len(raw)+2048
    value,out,work=invoke(function,raw,minimum+17,minimum+17)
    if value!=0:raise AssertionError('Successful typed fixture failed genuine decode: '+str(value))
    words=struct.unpack_from('<32Q',out)
    if out[:8]!=b'WJINGD01' or words[1]>minimum or words[4:6]!=(0,0) or words[12]!=256 or words[13]!=words[1]-256:
        raise AssertionError('Successful decoder result header differs')
    if out[minimum:]!=FILL*17 or work[minimum:]!=FILL*17:
        raise AssertionError('Decoder owned suffix changed')
    result=out[:words[1]]
    if directory is not None:
        directory.mkdir();(directory/'input.raw').write_bytes(raw);(directory/'record.raw').write_bytes(result)
    return result

def original_encode(request,wire,directory):
    original=Path(request['original']['path'])
    if identity(original)!=request['original']['identity']:raise AssertionError('Original observer changed')
    stdin=directory/'original.stdin.raw';stdout=directory/'original.stdout.raw';stderr=directory/'original.stderr.raw'
    with stdin.open('wb') as stream:stream.write(struct.pack('<2Q',1,len(wire)));stream.write(wire)
    started=time.monotonic()
    with stdin.open('rb') as inp,stdout.open('wb') as out,stderr.open('wb') as err:
        completed=subprocess.run([str(original)],stdin=inp,stdout=out,stderr=err,timeout=90)
    observed=stdout.read_bytes()
    save(directory/'original.command.json',{'argv':[str(original)],'exit_code':completed.returncode,
        'seconds':time.monotonic()-started,'timeout_seconds':90,'stdin':identity(stdin),
        'stdout':identity(stdout),'stderr':identity(stderr),'artifact':identity(original)})
    if completed.returncode or stderr.stat().st_size or len(observed)<16:raise AssertionError('Exact original encode observer failed')
    status,size=struct.unpack_from('<2Q',observed)
    if len(observed)!=16+size:raise AssertionError('Original encode framing differs')
    return status,observed[16:]

def compose(request,libraries,case,directory):
    directory.mkdir();raw=base64.b64decode(case['raw_base64']);expected=base64.b64decode(case['wire_base64'])
    (directory/'raw-journal.raw').write_bytes(raw)
    planner=libraries['plan'][1];decoder=libraries['decode'][1];packer=libraries['pack'][1];encoder=libraries['encode'][1]
    plan_status,plan,work=invoke(planner,raw,64+24*case['records']+17,81)
    if plan_status!=0 or work[64:]!=FILL*17:raise AssertionError('Actual HIA line plan failed')
    header=struct.unpack_from('<8Q',plan);count=header[1]
    if count!=case['records'] or header[3]!=len(raw) or plan[header[5]:]!=FILL*17:raise AssertionError('Native line plan shape differs')
    (directory/'line-plan.raw').write_bytes(plan[:header[5]])
    entries=[]
    for i in range(count):
        offset,length,physical=struct.unpack_from('<3Q',plan,64+24*i)
        record=decode(decoder,raw[offset:offset+length],directory/('decode-'+str(i)))
        entries.append((physical,offset,length,record))
    blob=view(len(raw),header[4],entries);(directory/'typed-view.raw').write_bytes(blob)
    status,packed,work=invoke(packer,blob,len(expected)+17,81)
    if status!=len(expected) or packed!=expected+FILL*17 or work[64:]!=FILL*17:
        raise AssertionError('Actual typed plan/decode/pack composition differs')
    if struct.unpack_from('<8Q',work)!=(len(expected),count,len(raw),len(blob),1,0,0,0):
        raise AssertionError('Complete HIA pack measurement differs')
    (directory/'wire.raw').write_bytes(packed[:status]);(directory/'pack-workspace.raw').write_bytes(work)
    wanted,jsonl=original_encode(request,expected,directory)
    actual,output,scratch=invoke(encoder,packed[:status],len(jsonl)+17,145)
    if wanted!=0 or actual!=len(jsonl) or output!=jsonl+FILL*17 or scratch[128:]!=FILL*17:
        raise AssertionError('Native plan/decode/pack/encode differs from unchanged original encode')
    (directory/'native-jsonl.raw').write_bytes(output[:actual])
    return blob,{'name':case['name'],'records':count,'raw_bytes':len(raw),'wire_bytes':status,
                 'jsonl_bytes':actual,'original_native_equal':True,'wire_sha256':sha(expected)}

def composition_worker(request):
    directory=Path(request['directory']);directory.mkdir();libraries=load_libraries(request)
    rows=[]
    for i,case in enumerate(request['cases']):
        _,row=compose(request,libraries,case,directory/f'{i:04d}');rows.append(row)
    for name,row in request['libraries'].items():
        if identity(row['path'])!=row['identity']:raise AssertionError('Artifact changed after native observations')
    if any(n.startswith('hepta') or n.startswith('hia') for n in sys.modules):
        raise AssertionError('Native-only observer imported a compiler or business oracle')
    save(directory/'observations.json',rows)
    return {'kind':'composition','cases':len(rows),'records':sum(r['records'] for r in rows),'zero_differences':True}

def capacity_worker(request):
    directory=Path(request['directory']);directory.mkdir();libraries=load_libraries(request)
    blob,row=compose(request,libraries,request['case'],directory/'baseline')
    needed=row['wire_bytes'];packer=libraries['pack'][1];rows=[]
    for capacity in (0,1,15,needed-1,needed,needed+17):
        status,output,work=invoke(packer,blob,capacity,81)
        wanted=SHORT if capacity<needed else needed
        if status!=wanted or work[64:]!=FILL*17:raise AssertionError('Owned capacity status/suffix differs')
        if capacity<needed and output!=FILL*capacity:raise AssertionError('Short output was partly published')
        if struct.unpack_from('<Q',work)[0]!=needed:raise AssertionError('Short output did not report complete measurement')
        if capacity>=needed and output[needed:]!=FILL*(capacity-needed):raise AssertionError('Output suffix changed')
        rows.append({'kind':'output','capacity':capacity,'status':status})
    for capacity in (0,1,63):
        status,out,work=invoke(packer,blob,needed+17,capacity)
        if status!=WORKSPACE or out!=FILL*(needed+17) or work!=FILL*capacity:raise AssertionError('Short work changed owned buffers')
        rows.append({'kind':'work','capacity':capacity,'status':status})
    # Ordinary data-schema refusals; no modified code, forged process or foreign pointer.
    wrong_kind=bytearray(blob);struct.pack_into('<Q',wrong_kind,16,1)
    for label,raw in (('empty',b''),('wrong-record-kind',bytes(wrong_kind)),('incomplete-view',blob[:-1])):
        status,out,work=invoke(packer,raw,needed+17,81)
        if status!=BAD or out!=FILL*(needed+17) or work!=FILL*81:raise AssertionError('Invalid container changed writable spans')
        rows.append({'kind':label,'status':status})
    save(directory/'observations.json',rows)
    return {'kind':'capacity','calls':len(rows),'all_atomic':True}

def large_worker(request):
    directory=Path(request['directory']);directory.mkdir();libraries=load_libraries(request)
    decoder=libraries['decode'][1];packer=libraries['pack'][1];encoder=libraries['encode'][1]
    fields=request['fields'];base=request['base_record'];count=100000
    small=json.dumps([base[name] for name in fields],ensure_ascii=False,separators=(',',':')).encode()
    large=copy.deepcopy(base)
    empty_size=len(small)
    text_size=LIMIT-count*(empty_size+1)
    if text_size<=0:raise AssertionError('Actual full-count fixture has no large text')
    large['text']='x'*text_size
    raw=json.dumps([large[name] for name in fields],ensure_ascii=False,separators=(',',':')).encode()
    if len(raw)+1+(count-1)*(len(small)+1)!=LIMIT:raise AssertionError('Full-size raw journal is not exact limit')
    small_record=decode(decoder,small,directory/'small-decode')
    large_record=decode(decoder,raw,directory/'large-decode')
    entries=[(1,0,len(raw),large_record)]
    start=len(raw)+1
    entries.extend((i+2,start+i*(len(small)+1),len(small),small_record) for i in range(count-1))
    blob=view(LIMIT,count,entries);(directory/'typed-view.raw').write_bytes(blob)
    expected_size=16+(len(large_record)-272)+(count-1)*(len(small_record)-272)
    if expected_size<=LIMIT:raise AssertionError('Fixture does not exercise typed wire over 64 MiB')
    expected_hash=hashlib.sha256();expected_hash.update(b'WJINGE01'+struct.pack('<Q',count))
    expected_hash.update(large_record[272:])
    for _ in range(count-1):expected_hash.update(small_record[272:])
    started=time.monotonic();status,packed,work=invoke(packer,blob,expected_size+17,81);seconds=time.monotonic()-started
    if status!=expected_size or sha(packed[:status])!=expected_hash.hexdigest() or packed[status:]!=FILL*17 or work[64:]!=FILL*17:
        raise AssertionError('Actual full-count native packing differs or imposes a premature byte cap')
    wire=packed[:status];(directory/'wire.raw').write_bytes(wire);(directory/'pack-workspace.raw').write_bytes(work)
    wanted,encoded=original_encode(request,wire,directory)
    actual,out,scratch=invoke(encoder,wire,97,145)
    if wanted!=0xfffffffc or encoded or actual!=wanted or out!=FILL*97 or scratch[128:]!=FILL*17:
        raise AssertionError('Final original/HIA JSON byte admission order differs')
    result={'kind':'full-count-over-byte-wire','records':count,'raw_bytes':LIMIT,'wire_bytes':status,
        'typed_view_bytes':len(blob),'pack_seconds':seconds,'wire_sha256':sha(wire),
        'reused_actual_small_decoder_result':True,'small_decoder_calls':1,'large_decoder_calls':1,
        'native_packer_succeeded_over_64m':True,'unchanged_original_encode_status':wanted,
        'native_encode_status':actual,'filesystem_operation_attempted':False}
    save(directory/'result.json',result);return result

def native_worker():
    import resource
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_AS,(1536 << 20,1536 << 20))
    resource.setrlimit(resource.RLIMIT_CPU,(150,150))
    request=json.load(sys.stdin)
    workers={'composition':composition_worker,'capacity':capacity_worker,'large':large_worker}
    print(json.dumps(workers[request['kind']](request),sort_keys=True),flush=True)

class WorkerJournalIngressPack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hia.tests.native_support import NativeModule
        from hia.tests import test_worker_journal_ingress_encode as encode
        from hia.platform.worker_journal_ingress_decode import build as decoder
        cls.encode=encode
        retained=os.environ.get('HIA_WORKER_JOURNAL_INGRESS_PACK_EVIDENCE')
        if retained:
            cls.directory=Path(retained);cls.directory.mkdir(parents=True,exist_ok=False)
        else:
            cls.temporary=tempfile.TemporaryDirectory(prefix='trnm-ingress-pack-');cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory=Path(cls.temporary.name)
        cls.before=sources();save(cls.directory/'source-before.json',cls.before)
        for name in cls.before:
            p=cls.directory/'source'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,p)
        cls.original=encode.compile_original(cls.directory)
        cls.stack=ExitStack();cls.addClassCleanup(cls.stack.close);cls.libraries={};cls.observations=[]
        for backend in ('direct','selfhost'):
            destination=cls.directory/backend;destination.mkdir();libraries={}
            path,proof=decoder.build(destination/'decode',backend)
            libraries['decode']={'path':str(path),'identity':identity(path)}
            for name,source in (('pack',SOURCE),('plan',ROOT/'hia/src/worker_agent/journal_lines_plan.hepta'),
                                ('encode',ROOT/'hia/src/worker_agent/journal_ingress_encode.hepta')):
                module=cls.stack.enter_context(NativeModule(source,backend=backend,byte_exports=('f0',)))
                path=destination/(name+'.so');shutil.copy2(module.library,path)
                save(destination/(name+'-build.json'),module.receipt)
                libraries[name]={'path':str(path),'identity':identity(path)}
            cls.libraries[backend]=libraries

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls,'observations'):
            after=sources();save(cls.directory/'source-after.json',after);save(cls.directory/'observations.json',cls.observations)
            if after!=cls.before:raise AssertionError('Pack composition source changed during qualification')
            save(cls.directory/'summary.json',{'status':'OBSERVATIONS_COMPLETE','source_inputs':len(after),
                'source_unchanged':True,'observations':len(cls.observations),'whole_read_owner_exercised':False,
                'whole_worker_native':False,'rust_retired':False,'production_activation':False})

    def case(self,name,rows,*,sequence=False,blank=False):
        chunks=[]
        if blank:chunks.append(b'\n\xe3\x80\x80\n')
        for i,row in enumerate(rows):
            value=[row[n] for n,_ in self.encode.FIELDS] if sequence else dict(reversed(list(row.items())))
            raw=json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()
            chunks.append((b' \t' if blank else b'')+raw+(b' \r\n' if blank and i%2 else b'\n'))
            if blank:chunks.append(b'\t\xc2\xa0\r\n')
        raw=b''.join(chunks)
        return {'name':name,'records':len(rows),'raw_base64':base64.b64encode(raw).decode(),
                'wire_base64':base64.b64encode(self.encode.wire(rows)).decode()}

    def observe(self,backend,kind,**extra):
        name=self._testMethodName+'-'+backend;destination=self.directory/name
        request={'kind':kind,'directory':str(destination),'libraries':self.libraries[backend],
                 'original':{'path':str(self.original),'identity':identity(self.original)},**extra}
        save(self.directory/(name+'.request.json'),request)
        started=time.monotonic()
        result=subprocess.run([sys.executable,'-I','-S','-B',str(Path(__file__)),'--native-worker'],
            input=json.dumps(request).encode(),capture_output=True,timeout=180)
        (self.directory/(name+'.stdout.raw')).write_bytes(result.stdout)
        (self.directory/(name+'.stderr.raw')).write_bytes(result.stderr)
        save(self.directory/(name+'.command.json'),{'argv':[sys.executable,'-I','-S','-B',str(Path(__file__)),'--native-worker'],
            'exit_code':result.returncode,'seconds':time.monotonic()-started,'timeout_seconds':180,
            'stdout_sha256':sha(result.stdout),'stderr_sha256':sha(result.stderr)})
        self.assertEqual(result.returncode,0,result.stderr.decode(errors='replace'))
        self.assertFalse(result.stderr)
        row={'test':self._testMethodName,'backend':backend,**json.loads(result.stdout)}
        self.observations.append(row);return row

    def test_complete_fields_through_actual_native_composition(self):
        base=self.encode.base_record();rows=[base]
        for index in range(24):
            row=copy.deepcopy(base)
            for offset,(name,kind) in enumerate(self.encode.FIELDS):
                if kind=='string':row[name]=['','雪🙂','\0\b\f\n\r\t"\\','field-'+str(index)+'-'+name][(index+offset)%4]
                elif kind=='u64':row[name]=[0,1,(1<<53)+1,(1<<64)-1][index%4]
                elif kind=='u128':row[name]=[0,1,(1<<64)+1,(1<<128)-1][index%4]
                elif (index+offset)%3:
                    if kind=='option_string':row[name]=['','\n雪\\"'][index%2]
                    elif kind=='option_u128':row[name]=[0,(1<<128)-1][index%2]
                    elif kind=='option_i32':row[name]=[-(1<<31),(1<<31)-1][index%2]
                    else:row[name]={n:(None if (j+index)%3==0 else '' if index%2 else '雪🙂') for j,n in enumerate(self.encode.PROVENANCE_FIELDS)}
            rows.append(row)
        cases=[self.case(f'{i}-{shape}',[row],sequence=shape=='sequence') for i,row in enumerate(rows) for shape in ('map','sequence')]
        for backend in self.libraries:self.observe(backend,'composition',cases=cases)

    def test_multiline_order_and_empty_collections(self):
        rows=[]
        for i in range(13):
            row=self.encode.base_record();row.update(request_id='request-'+str(i),task_id=i,text='x'*i,status='pending')
            rows.append(row)
        cases=[self.case('empty',[]),self.case('blank-only',[],blank=True),
               self.case('forward',rows,blank=True),self.case('reverse',list(reversed(rows)),sequence=True,blank=True)]
        for backend in self.libraries:self.observe(backend,'composition',cases=cases)

    def test_owned_capacities_and_complete_container_admission(self):
        case=self.case('one',[self.encode.base_record()],blank=True)
        for backend in self.libraries:self.observe(backend,'capacity',case=case)

    def test_actual_full_count_and_over_64m_typed_wire(self):
        row=self.observe('selfhost','large',fields=[n for n,_ in self.encode.FIELDS],base_record=self.encode.base_record())
        self.assertEqual(row['records'],100000);self.assertGreater(row['wire_bytes'],LIMIT)
        self.assertTrue(row['native_packer_succeeded_over_64m'])

if __name__=='__main__':
    if sys.argv[1:]==['--native-worker']:native_worker()
    else:unittest.main()
