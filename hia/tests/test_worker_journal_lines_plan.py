"""Actual HIA line plans against the exact Rust lines/trim operations."""
from pathlib import Path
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
SOURCE=ROOT/'hia/src/worker_agent/journal_lines_plan.hepta'
ORACLE=ROOT/'hia/platform/worker_journal_lines_plan/reference.rs'
FILL=b'\xa7'
LIMIT=64 << 20
WHITE=[*range(9,14),32,0x85,0xa0,0x1680,*range(0x2000,0x200b),0x2028,0x2029,0x202f,0x205f,0x3000]


def sha(raw):return hashlib.sha256(raw).hexdigest()
def identity(path):
    raw=Path(path).read_bytes();return {'bytes':len(raw),'sha256':sha(raw)}
def save(path,row):Path(path).write_text(json.dumps(row,sort_keys=True,indent=2)+'\n')
def sources():
    names=['hia/src/worker_agent/journal_lines_plan.hepta','hia/src/worker_agent/journal_lines_plan.md',
           'hia/tools/generate_worker_journal_lines_plan.py','hia/tests/test_worker_journal_lines_plan.py',
           'hia/platform/worker_journal_lines_plan/reference.rs','hia/components.json','hia/toolchain.lock.json',
           'hia/tools/toolchain.py','hia/tests/native_support.py','hia/src/codec/json_number.hepta',
           'hia/src/crypto/sha256_stream.hepta','rust-toolchain.toml',
           'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs']
    return {name:identity(ROOT/name) for name in names}

def fixture(kind):
    if kind=='exact-bytes':return b' '*(LIMIT-1)+b'\n'
    if kind=='over-bytes':return b' '*LIMIT+b'\n'
    if kind=='exact-count':return b'x\n'*100000
    if kind=='over-count':return b'x\n'*100001
    if kind=='long-line':return b'\xe9\x9b\xaa'*(700000)+b'\r\n'
    raise ValueError(kind)

def observe_original(executable,raw,directory):
    completed=subprocess.run([str(executable)],input=raw,capture_output=True,timeout=30)
    if completed.returncode or completed.stderr or len(completed.stdout)<8:
        raise AssertionError('Original Rust lines/trim observer failed')
    (directory/'original.stdout.raw').write_bytes(completed.stdout)
    (directory/'original.stderr.raw').write_bytes(completed.stderr)
    save(directory/'original.command.json',{'argv':[str(executable)],'exit_code':completed.returncode,
        'timeout_seconds':30,'stdin_sha256':sha(raw),'stdout_sha256':sha(completed.stdout),
        'artifact':identity(executable)})
    return struct.unpack_from('<Q',completed.stdout)[0],completed.stdout[8:]

def large_worker():
    import resource
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_AS,(768 << 20,768 << 20))
    resource.setrlimit(resource.RLIMIT_CPU,(90,90))
    row=json.load(sys.stdin);directory=Path(row['directory']);directory.mkdir()
    raw=fixture(row['kind']);(directory/'input.raw').write_bytes(raw)
    original=Path(row['original']);library=Path(row['library'])
    if identity(original)!=row['original_identity'] or identity(library)!=row['library_identity']:
        raise AssertionError('Pinned actual product changed')
    wanted,plan=observe_original(original,raw,directory)
    expected_cap=len(plan)+17 if wanted==0 else 97
    source=ctypes.create_string_buffer(raw,len(raw));output=ctypes.create_string_buffer(FILL*expected_cap,expected_cap)
    work=ctypes.create_string_buffer(FILL*81,81)
    owner=ctypes.CDLL(str(library));f=owner.f0
    f.argtypes=(ctypes.c_void_p,ctypes.c_uint64)*3;f.restype=ctypes.c_uint64
    started=time.monotonic();status=f(source,len(raw),output,expected_cap,work,81);seconds=time.monotonic()-started
    if status!=wanted or source.raw!=raw or work.raw[64:]!=FILL*17:
        raise AssertionError('Full-size HIA plan status/input/workspace differs')
    expected=plan+FILL*17 if status==0 else FILL*expected_cap
    if output.raw!=expected:raise AssertionError('Full-size original and HIA line plans differ')
    if status in (0xfffffffd,0xfffffffc) and work.raw!=FILL*81:
        raise AssertionError('Admission refusal changed workspace')
    (directory/'output.raw').write_bytes(output.raw);(directory/'workspace.raw').write_bytes(work.raw)
    result={'kind':row['kind'],'status':status,'seconds':seconds,'input_bytes':len(raw),'input_sha256':sha(raw),
            'plan_bytes':len(plan),'output_sha256':sha(output.raw),'original_native_equal':True,
            'input_unchanged':True,'owned_canaries_unchanged':True}
    save(directory/'result.json',result);print(json.dumps(result),flush=True)


class WorkerJournalLinesPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hia.tests.native_support import NativeModule
        retained=os.environ.get('HIA_WORKER_JOURNAL_LINES_PLAN_EVIDENCE')
        if retained:
            cls.directory=Path(retained);cls.directory.mkdir(parents=True,exist_ok=False)
        else:
            cls.temporary=tempfile.TemporaryDirectory(prefix='trnm-lines-plan-');cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory=Path(cls.temporary.name)
        cls.before=sources();save(cls.directory/'source-before.json',cls.before)
        for name in cls.before:
            p=cls.directory/'source'/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,p)
        rustc=Path(shutil.which('rustc')).resolve(strict=True);version=subprocess.check_output([rustc,'--version','--verbose'])
        if not version.startswith(b'rustc 1.95.0 ') or b'host: x86_64-unknown-linux-gnu\n' not in version:
            raise AssertionError('Pinned original Rust1.95 GNU toolchain required')
        cls.original=cls.directory/'original.elf';before=identity(rustc)
        argv=[str(rustc),'--edition=2021','-O','-Dwarnings',str(ORACLE),'-o',str(cls.original)]
        completed=subprocess.run(argv,capture_output=True,timeout=60)
        (cls.directory/'original-build.stdout.raw').write_bytes(completed.stdout)
        (cls.directory/'original-build.stderr.raw').write_bytes(completed.stderr)
        if completed.returncode or completed.stdout or completed.stderr or identity(rustc)!=before:
            raise AssertionError('Original standard-library observer construction failed')
        (cls.directory/'rustc-version.raw').write_bytes(version)
        save(cls.directory/'original-build.json',{'argv':argv,'exit_code':completed.returncode,'compiler':before,'artifact':identity(cls.original),
            'reference':'exact Rust str::lines and str::trim expressions from original decode; byte-span observer only',
            'whole_original_journal_recompiled':False})
        cls.stack=ExitStack();cls.addClassCleanup(cls.stack.close);cls.modules={};cls.observations=[];cls.counter=0
        for backend in ('direct','selfhost'):
            module=cls.stack.enter_context(NativeModule(SOURCE,backend=backend,byte_exports=('f0',)))
            cls.modules[backend]=module
            shutil.copy2(module.library,cls.directory/(backend+'.so'));save(cls.directory/(backend+'-build.json'),module.receipt)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls,'observations'):
            after=sources();save(cls.directory/'source-after.json',after);save(cls.directory/'observations.json',cls.observations)
            if after!=cls.before:raise AssertionError('Source changed during actual line-plan qualification')
            save(cls.directory/'summary.json',{'status':'OBSERVATIONS_COMPLETE','observations':len(cls.observations),
                'source_inputs':len(after),'source_unchanged':True,'standalone_utf8_admission':False,
                'whole_worker_native':False,'rust_retired':False,'production_activation':False})

    def pair(self,label,raw):
        number=type(self).counter;type(self).counter+=1
        directory=self.directory/'cases'/f'{number:04d}-{label}';directory.mkdir(parents=True)
        (directory/'input.raw').write_bytes(raw)
        wanted,plan=observe_original(self.original,raw,directory)
        for backend,module in self.modules.items():
            output=FILL*(len(plan)+17 if wanted==0 else 97);work=FILL*81
            observed=module.call('f0',[raw,output,work],timeout=30).require_returned()
            self.assertEqual(observed.value,wanted)
            self.assertEqual(observed.arguments[0],raw)
            self.assertEqual(observed.arguments[1],plan+FILL*17 if wanted==0 else output)
            self.assertEqual(observed.arguments[2][64:],work[64:])
            if wanted in (0xfffffffd,0xfffffffc):self.assertEqual(observed.arguments[2],work)
            (directory/(backend+'.output.raw')).write_bytes(observed.arguments[1])
            (directory/(backend+'.workspace.raw')).write_bytes(observed.arguments[2])
            self.observations.append({'test':self._testMethodName,'label':label,'backend':backend,'status':wanted,
                'input_bytes':len(raw),'input_sha256':sha(raw),'plan_bytes':len(plan),'original_native_equal':True})
        return plan

    def test_all_rust_whitespace_and_exact_spans(self):
        self.pair('empty',b'')
        for index,codepoint in enumerate(WHITE):
            white=chr(codepoint).encode()
            for j,raw in enumerate((white+b'\n',white*3+b'\r\n',b'first\n'+white+b'\n  last \r\n',white+b'x'+white+b'\n')):
                self.pair(f'white-{index}-{j}',raw)
        for index,codepoint in enumerate((0,1,8,14,28,29,30,31,0x180e,0x200b,0x2060,0xfeff,0x41,0x96ea,0x1f642)):
            raw=chr(codepoint).encode();self.pair(f'nonwhite-{index}',raw+b'\n'+b' '+raw+b' \r\n')
        for index,raw in enumerate((b'\n',b'\r\n',b'\n\n',b'\r\r\n',b'x\r\r\n',b'\r{x}\r\n',b'\t{} \t\n',
                                    b'not JSON\n{broken}\n',b'{"text":"\\n"}\n',b'\r',b'x',b'x\n ')):
            self.pair(f'line-form-{index}',raw)

    def test_deterministic_mixed_multiline_inputs(self):
        rng=random.Random(0x70609a5)
        atoms=['','  ','\t','\u3000','\u00a0\u2009','null','[]','{}','not JSON','\r','\r\r','雪🙂',
               ' {"a":1} ','{"a":"\\r\\n"}','[1,2]','\x1c','x\ry']
        for index in range(96):
            raw=''.join(rng.choice(atoms)+rng.choice(['\n','\r\n']) for _ in range(rng.randrange(1,60))).encode()
            self.pair(f'mixed-{index}',raw)

    def test_owned_capacity_and_measurement(self):
        raw=b'a\n\xe3\x80\x80\r\n b \r\n';expected_bytes=112
        for backend,module in self.modules.items():
            for capacity in (0,1,63,64,111):
                output=FILL*capacity;work=FILL*81
                observed=module.call('f0',[raw,output,work]).require_returned()
                self.assertEqual(observed.value,0xfffffffe);self.assertEqual(observed.arguments[:2],[raw,output])
                self.assertEqual(struct.unpack_from('<5Q',observed.arguments[2]),(2,3,3,0,expected_bytes))
                self.assertEqual(observed.arguments[2][64:],FILL*17)
                self.observations.append({'test':self._testMethodName,'backend':backend,'case':'short-plan','capacity':capacity,'measured_bytes':expected_bytes})
            for capacity in (0,1,31,63):
                args=[raw,FILL*128,FILL*capacity];observed=module.call('f0',args).require_returned()
                self.assertEqual(observed.value,0xfffffffb);self.assertEqual(observed.arguments,args)
                self.observations.append({'test':self._testMethodName,'backend':backend,'case':'short-work','capacity':capacity})

    def test_full_reader_capacity_with_actual_selfhost_calls(self):
        for kind in ('exact-bytes','over-bytes','exact-count','over-count','long-line'):
            destination=self.directory/'large'/kind;destination.parent.mkdir(exist_ok=True)
            request={'kind':kind,'directory':str(destination),'library':str(self.directory/'selfhost.so'),
                     'library_identity':identity(self.directory/'selfhost.so'),'original':str(self.original),
                     'original_identity':identity(self.original)}
            started=time.monotonic();completed=subprocess.run([sys.executable,'-B',str(Path(__file__)),'--large-worker'],
                input=json.dumps(request).encode(),capture_output=True,timeout=120)
            (destination.parent/(kind+'.stdout.raw')).write_bytes(completed.stdout)
            (destination.parent/(kind+'.stderr.raw')).write_bytes(completed.stderr)
            save(destination.parent/(kind+'.command.json'),{'exit_code':completed.returncode,'timeout_seconds':120,
                'seconds':time.monotonic()-started,'request':request})
            self.assertEqual(completed.returncode,0,completed.stderr.decode(errors='replace'))
            self.observations.append({'test':self._testMethodName,'backend':'selfhost',**json.loads(completed.stdout)})


if __name__=='__main__':
    if sys.argv[1:]==['--large-worker']:large_worker()
    else:unittest.main()
