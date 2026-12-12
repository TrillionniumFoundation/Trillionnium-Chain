"""Complete snapshot replacement against fresh unchanged Rust operations."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import stat
import struct
import subprocess
import tempfile
import time
import unittest

from hia.tests.test_worker_journal_ingress_encode import base_record, wire, large_fixture
from hia.platform.worker_journal_replace import contract
from hia.platform.worker_journal_replace.build import build, sources, identity
from hia.platform.worker_journal_replace.original import compile_original, verify_original, dependency_profile

ROOT=Path(__file__).resolve().parents[2]
LIMIT=64 << 20
EMPTY=hashlib.sha256(b'').digest()
SEMANTIC=3 << 32


def save(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')


def frame(path,typed,expected):
    return struct.pack('<4Q',1,len(path),len(typed),0)+path+typed+expected


def tree(root):
    result=[]
    def visit(directory,relative):
        for entry in sorted(os.scandir(directory),key=lambda e:os.fsencode(e.name)):
            name=os.fsencode(entry.name);rel=relative+b'/' + name if relative else name
            info=entry.stat(follow_symlinks=False)
            row={'path_hex':rel.hex(),'mode':stat.S_IMODE(info.st_mode),'links':info.st_nlink}
            if stat.S_ISDIR(info.st_mode):
                row['kind']='directory';result.append(row);visit(entry.path,rel)
            elif stat.S_ISREG(info.st_mode):
                raw=Path(entry.path).read_bytes()
                row.update(kind='file',bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());result.append(row)
            else:
                raise AssertionError('Unexpected owned fixture node type')
    visit(root,b'')
    return result


CONSUMER=r'''#include "worker_journal_replace.h"
#include <stdio.h>
#include <string.h>
static const unsigned char empty_hash[32] = {
0xe3,0xb0,0xc4,0x42,0x98,0xfc,0x1c,0x14,0x9a,0xfb,0xf4,0xc8,0x99,0x6f,0xb9,0x24,
0x27,0xae,0x41,0xe4,0x64,0x9b,0x93,0x4c,0xa4,0x95,0x99,0x1b,0x78,0x52,0xb8,0x55};
static uint64_t word(const unsigned char *p) { uint64_t v; memcpy(&v,p,8); return v; }
int main(void) {
 unsigned char request[16]={'W','J','I','N','G','E','0','1',0,0,0,0,0,0,0,0};
 unsigned char expected[32],result[97];
 const unsigned char path[]="journal";
 memcpy(expected,empty_hash,32);
 for (unsigned call=0;call<5;call++) {
  memset(result,0xa7,sizeof result);
  expected[0]=(unsigned char)(empty_hash[0]^(call==1));
  request[0]=(unsigned char)(call==3?'X':'W');
  uint64_t status=trnm_worker_journal_replace_v1(path,sizeof(path)-1,request,sizeof request,expected,result);
  uint64_t wanted=call==1?(((uint64_t)3<<32)|15):call==3?(((uint64_t)4<<32)|1):0;
  if(status!=wanted || word(result)!=UINT64_C(0x00314c50524a5754)) return 10+(int)call;
  for(unsigned i=80;i<sizeof result;i++) if(result[i]!=0xa7) return 30+(int)call;
  if(call!=3 && (word(result+40)!=(call==1?4u:6u) || memcmp(result+48,empty_hash,32))) return 40+(int)call;
  if(call==3 && word(result+40)!=1) return 50;
 }
 if(puts("5 ordinary owned calls PASS")<0) return 60;
 return 0;
}
'''


class WorkerJournalReplace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        retained=os.environ.get('HIA_WORKER_JOURNAL_REPLACE_EVIDENCE')
        if retained:
            cls.directory=Path(retained);cls.directory.mkdir(parents=True,exist_ok=False)
        else:
            cls.temporary=tempfile.TemporaryDirectory(prefix='trnm-journal-replace-')
            cls.addClassCleanup(cls.temporary.cleanup);cls.directory=Path(cls.temporary.name)
        cls.before=sources();save(cls.directory/'source-before.json',cls.before)
        cls.original,cls.original_proof=compile_original(cls.directory/'original')
        cls.native,cls.build_proof=build(cls.directory/'native')
        cls.observations=[];cls.counter=0
        cls.products={'original':identity(cls.original),'native':identity(cls.native)}
        save(cls.directory/'products.json',cls.products)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls,'observations'):
            save(cls.directory/'observations.json',cls.observations)
            after=sources();save(cls.directory/'source-after.json',after)
            if after!=cls.before:
                raise AssertionError('Source changed during actual replacement qualification')
            save(cls.directory/'summary.json',{'schema':'trnm.worker-journal-replace-qualification.v2',
                'dependency_profile':dependency_profile(),
                'original_input_readback':verify_original(cls.directory/'original'),
                'status':'OBSERVATIONS_COMPLETE','cases':len(cls.observations),
                'source_inputs':len(after),'source_unchanged':True,'whole_worker_native':False,
                'rust_retired':False,'production_activation':False,
                'historical_held_gates_changed':False,'independent_dynamic_loader_gate_closed':False})

    def run_program(self,kind,cwd,request,output_prefix,arguments=()):
        product=self.original if kind=='original' else self.native
        self.assertEqual(identity(product),self.products[kind])
        started=time.monotonic()
        completed=subprocess.run([str(product),*arguments],input=request,cwd=cwd,
                                 capture_output=True,timeout=65)
        output_prefix.with_suffix('.stdin.raw').write_bytes(request)
        output_prefix.with_suffix('.stdout.raw').write_bytes(completed.stdout)
        output_prefix.with_suffix('.stderr.raw').write_bytes(completed.stderr)
        save(output_prefix.with_suffix('.command.json'),{'argv':[str(product),*arguments],'cwd':str(cwd),
            'exit_code':completed.returncode,'seconds':time.monotonic()-started,'timeout_seconds':65,
            'stdin_sha256':hashlib.sha256(request).hexdigest(),
            'stdout_sha256':hashlib.sha256(completed.stdout).hexdigest(),
            'stderr_sha256':hashlib.sha256(completed.stderr).hexdigest(),'product':self.products[kind]})
        return completed

    def pair(self,label,typed,history=None,*,expected=None,path=b'journal',mode=0o600,status=0,stage=None,expected_bytes=None):
        number=type(self).counter;type(self).counter+=1
        directory=self.directory/'cases'/f'{number:04d}-{label}';directory.mkdir(parents=True)
        expected=hashlib.sha256(history or b'').digest() if expected is None else expected
        if history is not None:(directory/'history.before.raw').write_bytes(history)
        outcomes={};request=frame(path,typed,expected)
        for kind in ('original','native'):
            cwd=directory/kind/'fs';cwd.mkdir(parents=True)
            journal=os.path.join(os.fsencode(cwd),path)
            if history is not None:
                os.makedirs(os.path.dirname(journal),exist_ok=True)
                with open(journal,'wb') as stream:stream.write(history)
                os.chmod(journal,mode)
            before=tree(cwd)
            inode_before=os.stat(journal).st_ino if history is not None else None
            completed=self.run_program(kind,cwd,request,directory/kind/'command')
            self.assertEqual(completed.returncode,0,completed.stderr.decode(errors='replace'))
            self.assertEqual(len(completed.stdout),96)
            words=struct.unpack('<12Q',completed.stdout)
            self.assertEqual(words[0],contract.NORMAL_MAGIC)
            self.assertEqual(words[2],contract.MAGIC)
            self.assertEqual(words[1],status,completed.stderr.decode(errors='replace'))
            after=tree(cwd)
            after_exists=b'\0' not in path and os.path.isfile(journal)
            contents=Path(os.fsdecode(journal)).read_bytes() if after_exists else None
            inode_after=os.stat(journal).st_ino if after_exists else None
            if status==0:
                self.assertTrue(after_exists)
                self.assertEqual(stat.S_IMODE(os.stat(journal).st_mode),0o600)
                if inode_before is not None:self.assertNotEqual(inode_after,inode_before)
                if expected_bytes is not None:self.assertEqual(len(contents),expected_bytes)
            elif history is not None:
                self.assertEqual(contents,history)
                self.assertEqual(inode_after,inode_before)
            if kind=='native':
                if stage is not None:self.assertEqual(words[7],stage)
                if words[7]>=4:
                    self.assertEqual(words[4],len(history or b''))
                    self.assertEqual(completed.stdout[64:96],hashlib.sha256(history or b'').digest())
                if status==0:self.assertEqual(words[3],len(contents))
            save(directory/kind/'filesystem-before.json',before)
            save(directory/kind/'filesystem-after.json',after)
            outcomes[kind]={'status':words[1],'utf8':list(words[5:7]),'tree':after,
                            'result_bytes':None if contents is None else len(contents),
                            'result_sha256':None if contents is None else hashlib.sha256(contents).hexdigest()}
        self.assertEqual(outcomes['native'],outcomes['original'])
        self.observations.append({'test':self._testMethodName,'label':label,'path_hex':path.hex(),
            'wire_bytes':len(typed),'wire_sha256':hashlib.sha256(typed).hexdigest(),
            'original_native_equal':True,**outcomes['native']})

    def test_full_records_success_and_stale_snapshot(self):
        for field,value in (('schema','trnm.worker-journal-replace-original.v1'),
                            ('dependency_profile',{}),
                            ('manifest',{'bytes':0,'sha256':'0'*64})):
            with self.subTest(current_reference_field=field),self.assertRaises(ValueError):
                verify_original(self.directory/'original',override={**self.original_proof,field:value})
        boolean_exit=json.loads(json.dumps(self.original_proof))
        boolean_exit['commands'][0]['exit_code']=False
        with self.assertRaises(ValueError):
            verify_original(self.directory/'original',override=boolean_exit)
        row=base_record()
        row.update(request_id='q雪',task_id=(1<<64)-1,channel='chat',user_id='u',session_id='s',
                   text='"\\\n\0🙂',idempotency_key='id',status='pending',created_at_unix_ms=(1<<128)-1,
                   assigned_worker='w',assigned_at_unix_ms=1<<127,model_output='answer',
                   provider_request_id='p',provenance_schema_version='v',
                   llm_provenance={'provider':'p','model':'m','adapter':'a','agent_protocol':'g','compliance_profile':'c'},
                   result_hash='r',verifier_status='ok',resolution_code='c',commit_tx_hash='a',
                   reveal_tx_hash='b',adapter_error='e',reputation_delta=-(1<<31))
        histories=(None,b'',b'{}\n',b'not JSON but valid framing\n',b'\r\n\xe3\x80\x80\r\n  \n',b'{}\n{broken}\n')
        for index,history in enumerate(histories):
            for records in ([],[row],[row,base_record(),row]):
                self.pair(f'complete-{index}-{len(records)}',wire(records),history,stage=6)
            digest=bytearray(hashlib.sha256(history or b'').digest());digest[index]^=1
            self.pair(f'stale-{index}',wire([row]),history,expected=bytes(digest),status=SEMANTIC|15,stage=4)
        for index,path in enumerate((b'nested/deeper/journal',b'./journal',b'raw-\xff-\xfe',b'journal.',b'.journal')):
            self.pair(f'raw-path-{index}',wire([row]),path=path,stage=6)
        self.pair('existing-private-readable',wire([row]),b'old\n',mode=0o640,stage=6)

    def test_raw_read_refusals_and_error_precedence(self):
        for label,history,status in (
            ('incomplete',b'{}',SEMANTIC|9),('trailing-incomplete',b'{}\n ',SEMANTIC|9),
            ('invalid-utf8',b'\xff\n',6<<32),('truncated-utf8',b'\xe9\n',6<<32),
            ('record-over',b'{}\n'*100001,SEMANTIC|10)):
            self.pair(label,wire([base_record()]),history,expected=b'\0'*32,status=status,stage=3)
        self.pair('other-writable',wire([]),b'{}\n',mode=0o622,status=SEMANTIC|2,stage=3)
        for index,path in enumerate((b'',b'.',b'./',b'/')):
            self.pair(f'missing-filename-{index}',wire([]),path=path,status=SEMANTIC|11,stage=2)
        self.pair('nul-path',wire([]),path=b'nested/journal\0tail',status=SEMANTIC|6,stage=2)
        # Invalid typed extents are tested separately; these are actual valid
        # typed slices whose original encode capacity refusal must precede I/O.
        empty_bytes=444
        for label,typed,status in (
            ('encode-record-over',large_fixture({'kind':'count','count':100001}),SEMANTIC|10),
            ('encode-byte-over',large_fixture({'kind':'bytes','target':LIMIT+1,'empty_jsonl_bytes':empty_bytes}),SEMANTIC|8)):
            self.pair(label,typed,path=b'never-created/journal',status=status,stage=1)

    def test_full_capacity_original_and_native_transactions(self):
        self.pair('read-count-exact',wire([]),b'{}\n'*100000,stage=6)
        self.pair('read-byte-exact',wire([base_record()]),b' '*(LIMIT-1)+b'\n',stage=6)
        self.pair('read-byte-over',wire([]),b' ' * LIMIT + b'\n',status=SEMANTIC|8,stage=3)
        self.pair('encode-count-exact',large_fixture({'kind':'count','count':100000}),stage=6,expected_bytes=44400000)
        self.pair('encode-byte-exact',large_fixture({'kind':'bytes','target':LIMIT,'empty_jsonl_bytes':444}),stage=6,expected_bytes=LIMIT)

    def test_persistent_protocol_and_framing(self):
        directory=self.directory/'persistent';directory.mkdir()
        # First write empty, then observe stale, then replace empty again in
        # the same normal process and retained libc/owner image lifetime.
        requests=b''.join(frame(b'journal',wire([]),value) for value in (EMPTY,b'\0'*32,EMPTY))
        states={}
        for kind in ('original','native'):
            cwd=directory/kind/'fs';cwd.mkdir(parents=True)
            observed=self.run_program(kind,cwd,requests,directory/kind/'stream')
            self.assertEqual(observed.returncode,0,observed.stderr)
            self.assertEqual(len(observed.stdout),288)
            rows=[struct.unpack_from('<12Q',observed.stdout,index*96) for index in range(3)]
            self.assertEqual([row[1] for row in rows],[0,SEMANTIC|15,0])
            states[kind]=tree(cwd)
        self.assertEqual(states['original'],states['native'])
        self.observations.append({'test':self._testMethodName,'label':'persistent-three','requests':3,'original_native_equal':True})
        valid=frame(b'journal',wire([]),EMPTY)
        cases=[(b'',(),0),(b'\1',(),64),(struct.pack('<4Q',2,0,0,0),(),64),
               (struct.pack('<4Q',1,0,0,1),(),64),(valid[:-1],(),64),(b'',('extra',),64)]
        for index,(request,arguments,code) in enumerate(cases):
            outputs=[]
            for kind in ('original','native'):
                cwd=directory/f'protocol-{index}-{kind}';cwd.mkdir()
                observed=self.run_program(kind,cwd,request,directory/f'protocol-{index}-{kind}-command',arguments)
                self.assertEqual(observed.returncode,code)
                self.assertEqual(observed.stdout,b'')
                self.assertEqual(tree(cwd),[])
                outputs.append((observed.returncode,observed.stdout))
            self.assertEqual(outputs[0],outputs[1])
            self.observations.append({'test':self._testMethodName,'label':f'framing-{index}','exit_code':code,'original_native_equal':True})

    def test_trusted_c11_and_cpp17_public_consumers(self):
        directory=self.directory/'consumers';directory.mkdir()
        source=directory/'consumer.c';source.write_text(CONSUMER)
        library=self.native.with_name('owner.so');before=identity(library)
        for compiler,standard,language in (('cc','c11','c'),('c++','c++17','c++')):
            for optimization in ('-O0','-O2'):
                label=standard+optimization[1:];cwd=directory/label;cwd.mkdir()
                executable=cwd/'consumer'
                argv=[compiler,'-x',language,'-std='+standard,optimization,'-Wall','-Wextra','-Werror','-pedantic',
                      '-I',str(ROOT/'hia/platform/worker_journal_replace'),str(source),'-x','none',str(library),
                      '-Wl,-z,relro,-z,now,-z,noexecstack','-o',str(executable)]
                completed=subprocess.run(argv,capture_output=True,timeout=30)
                (cwd/'build.stdout.raw').write_bytes(completed.stdout);(cwd/'build.stderr.raw').write_bytes(completed.stderr)
                save(cwd/'build.json',{'argv':argv,'exit_code':completed.returncode})
                self.assertEqual(completed.returncode,0,completed.stderr.decode(errors='replace'))
                self.assertEqual(identity(library),before)
                run=subprocess.run([str(executable)],cwd=cwd,capture_output=True,timeout=15)
                (cwd/'run.stdout.raw').write_bytes(run.stdout);(cwd/'run.stderr.raw').write_bytes(run.stderr)
                save(cwd/'run.json',{'exit_code':run.returncode,'product':identity(executable),'library':before,
                                    'ordinary_valid_owned_allocations_only':True})
                self.assertEqual(run.returncode,0,run.stderr)
                self.assertEqual(run.stdout,b'5 ordinary owned calls PASS\n')
                self.assertEqual((cwd/'journal').read_bytes(),b'')
                self.observations.append({'test':self._testMethodName,'label':label,'calls':5,'process_executed':True,
                                          'historical_held_gates_changed':False})


if __name__=='__main__':
    unittest.main()
