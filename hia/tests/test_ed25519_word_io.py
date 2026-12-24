"""Exact word transfers and initialization across scalar-constant reuse.

The frozen, independently compiled helpers predate the initialization change.
The native observer uses shared guarded mappings so writes before a trap remain
visible. Both word helpers retain their complete original full-width behavior.
The initializer only reuses identical pure constants in its original block;
all calls and byte stores keep their original order and values.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.pq_auth.qualification import supervision
from hia.tests.native_support import NativeModule
from hia.tests.test_sha256_words import progress

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/crypto/ed25519_group.hepta"
ORIGINAL = ROOT / "hia/tests/oracles/ed25519_word_io_original.json"
ORIGINAL_SHA256 = "27bd68f8952f9b1ca8f89779dfa714a56742e267e7a16bab84d06420152b3ca2"
FUNCTIONS = ("ed_load64", "ed_store64", "ed_init")
ENTRY = '''hia-asm.v1 hepta.hia.program.v8 ed25519_word_io_boundary
fn f0(s:readbuf,o:mutbuf,w:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(s:readbuf,o:mutbuf,w:mutbuf)
  zero:usize = const() {"value":0}
  eight:usize = const() {"value":8}
  sixteen:usize = const() {"value":16}
  twentyfour:usize = const() {"value":24}
  mode:u64 = call(o,zero) {"function":"ed_load64"}
  offset:u64 = call(o,eight) {"function":"ed_load64"}
  value:u64 = call(o,sixteen) {"function":"ed_load64"}
  count:u64 = call(o,twentyfour) {"function":"ed_load64"}
  address:usize = int.cast(offset) {"mode":"wrap"}
  two:u64 = const() {"value":2}
  init:bool = compare.eq(mode,two)
  initial:u64 = const() {"value":0}
  branch init initialize(o,w) loop(o,w,mode,address,value,count,initial)
block initialize(io:mutbuf,iw:mutbuf)
  code:u32 = call(iw) {"function":"ed_init"}
  initialized:u64 = int.cast(code) {"mode":"wrap"}
  jump done(io,initialized)
block loop(lo:mutbuf,lw:mutbuf,lm:u64,lp:usize,lv:u64,ln:u64,last:u64)
  empty:u64 = const() {"value":0}
  more:bool = compare.ne(ln,empty)
  branch more choose(lo,lw,lm,lp,lv,ln) done(lo,last)
block choose(co:mutbuf,cw:mutbuf,cm:u64,cp:usize,cv:u64,cn:u64)
  readmode:u64 = const() {"value":0}
  read:bool = compare.eq(cm,readmode)
  branch read load(co,cw,cm,cp,cv,cn) store(co,cw,cm,cp,cv,cn)
block load(ro:mutbuf,rw:mutbuf,rm:u64,rp:usize,rv:u64,rn:u64)
  loaded:u64 = call(rw,rp) {"function":"ed_load64"}
  jump next(ro,rw,rm,rp,rv,rn,loaded)
block store(so:mutbuf,sw:mutbuf,sm:u64,sp:usize,sv:u64,sn:u64)
  stored:u32 = call(sw,sp,sv) {"function":"ed_store64"}
  stored_word:u64 = int.cast(stored) {"mode":"wrap"}
  jump next(so,sw,sm,sp,sv,sn,stored_word)
block next(no:mutbuf,nw:mutbuf,nm:u64,np:usize,nv:u64,nn:u64,nr:u64)
  one:u64 = const() {"value":1}
  remaining:u64 = int.sub.checked(nn,one)
  jump loop(no,nw,nm,np,nv,remaining,nr)
block done(od:mutbuf,result:u64)
  at:usize = const() {"value":32}
  ignored:u32 = call(od,at,result) {"function":"ed_store64"}
  ok:u32 = const() {"value":0}
  ret(ok)
end
'''

WORKER = r'''
import ctypes,fcntl,hashlib,json,mmap,os,resource,struct,sys,time
request=json.load(sys.stdin)
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
libc=ctypes.CDLL(None,use_errno=True)
libc.prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong]
libc.prctl.restype=ctypes.c_int
assert libc.prctl(4,0,0,0,0)==0 and libc.prctl(3,0,0,0,0)==0
def emit(row):print(json.dumps(row,sort_keys=True),flush=True)
raw=open(request['library'],'rb').read()
assert hashlib.sha256(raw).hexdigest()==request['sha256']
fd=os.memfd_create('trnm-ed-word-io',os.MFD_ALLOW_SEALING)
position=0
while position<len(raw):
 count=os.write(fd,raw[position:]);assert count>0;position+=count
fcntl.fcntl(fd,getattr(fcntl,'F_ADD_SEALS',1033),15)
library=ctypes.CDLL('/proc/self/fd/'+str(fd))
fn=library.f0;fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3;fn.restype=ctypes.c_uint32
emit({'event':'ready','artifact_sha256':request['sha256'],'cases':len(request['cases']),
      'dumpable':libc.prctl(3,0,0,0,0),'child_cpu_limit_seconds':1,'child_wall_limit_seconds':2})
completed=0
try:
 for index,row in enumerate(request['cases']):
  work=bytearray((i*73+19)&255 for i in range(row['extent']))
  if row['mode']==0:
   for i,b in enumerate(struct.pack('<Q',row['value'])):
    at=row['offset']+i
    if at<len(work):work[at]=b
  payloads=[b'',struct.pack('<4Q',row['mode'],row['offset'],row['value'],1)+b'\xa5'*8,bytes(work)]
  mappings=[];views=[];args=[];before=[]
  for payload in payloads:
   memory=mmap.mmap(-1,len(payload)+16);memory[:]=b'\x5c'*8+payload+b'\xc5'*8
   view=(ctypes.c_uint8*len(memory)).from_buffer(memory)
   mappings.append(memory);views.append(view);before.append(bytes(memory))
   args.extend([ctypes.c_void_p(ctypes.addressof(view)+8),len(payload)])
  pid=os.fork()
  if pid==0:
   try:
    for stream in (0,1,2):os.close(stream)
    resource.setrlimit(resource.RLIMIT_CPU,(1,1))
    result=fn(*args)
    os._exit(0 if result==0 else 81)
   except BaseException:os._exit(82)
  started=time.monotonic();deadline=started+2;status=None
  emit({'event':'started','index':index,'pid':pid,'started_monotonic':started,'deadline_monotonic':deadline})
  while status is None:
   if time.monotonic()>=deadline:raise TimeoutError('native word helper exceeded 2 seconds')
   got,value=os.waitpid(pid,os.WNOHANG)
   if got:status=value;break
   time.sleep(min(0.001,max(0,deadline-time.monotonic())))
  after=[bytes(memory) for memory in mappings];work_after=after[2][8:-8]
  outcome=({'status':'trapped','signal':os.WTERMSIG(status)} if os.WIFSIGNALED(status)
           else {'status':'returned','exit_code':os.WEXITSTATUS(status)})
  answer={**row,**outcome,'input_unchanged':after[0]==before[0] and after[1][8:40]==before[1][8:40],
    'guards_unchanged':all(a[:8]==b[:8] and a[-8:]==b[-8:] for a,b in zip(after,before)),
    'work_before_sha256':hashlib.sha256(payloads[2]).hexdigest(),
    'work_after_sha256':hashlib.sha256(work_after).hexdigest(),
    'output_hex':after[1][40:48].hex()}
  emit({'event':'completed','index':index,'pid':pid,'seconds':time.monotonic()-started,'answer':answer})
  completed+=1
  del view;views.clear()
  for memory in mappings:memory.close()
finally:os.close(fd)
emit({'event':'finished','artifact_sha256':request['sha256'],'completed':completed,
      'host_compiler_modules_loaded':[name for name in sys.modules if name.startswith('hepta')]})
'''


def cases():
    rows = []
    def add(mode, offset, extent, value=0, label=""):
        rows.append(dict(label=label or f"{mode}:{offset}:{extent}:{value}",
                         mode=mode, offset=offset, extent=extent, value=value))
    values = [0, 1, 255, 256, 32767, 65535, 65536, (1 << 32)-1,
              1 << 32, (1 << 63)-1, 1 << 63, (1 << 64)-1]
    randomizer = random.Random(0xED6416)
    values += [randomizer.getrandbits(64) for _ in range(24)]
    values += [1 << i for i in range(16, 64)]
    for mode in (0, 1):
        for i, value in enumerate(values):
            offset = (0, 1, 7, 9)[i % 4]
            add(mode, offset, offset+8, value)
        for offset in (0, 1, 9):
            for available in range(8):
                for value in (0, 65535, 65536, (1 << 64)-1):
                    add(mode, offset, offset+available, value)
        for offset in ((1 << 64)-8, (1 << 64)-2, (1 << 64)-1):
            add(mode, offset, 16, (1 << 64)-1)
    for n in (0, 133120, 133121, 133122, 133127, 133128, 133255,
              133760, 133888, 134017, 134144, 140543, 140544, 140800, 140803):
        add(2, 0, n, label=f"initializer-extent-{n}")
    return rows


def before_work(row):
    work = bytearray((i*73+19) & 255 for i in range(row['extent']))
    if row['mode'] == 0:
        for i, b in enumerate(struct.pack('<Q', row['value'])):
            if row['offset']+i < len(work):
                work[row['offset']+i] = b
    return work


class Ed25519WordIoTests(unittest.TestCase):
    def test_full_width_memory_and_partial_traps_match_frozen_helpers(self):
        from hia.tools import qualify, toolchain

        source_inputs = qualify.sources()
        frozen = json.loads(ORIGINAL.read_bytes())
        self.assertEqual(set(frozen), {"schema", "source"})
        self.assertEqual(frozen["schema"], "trnm.hia.ed25519-word-io-frozen-helpers.v1")
        original = frozen["source"].encode()
        self.assertEqual(hashlib.sha256(original).hexdigest(), ORIGINAL_SHA256)
        current = SOURCE.read_bytes()
        rows = cases()
        for backend in ("direct", "selfhost"):
            observed_versions = []
            with tempfile.TemporaryDirectory(prefix="trnm-ed-word-io-") as temporary:
                root = Path(temporary)
                (root / "src").mkdir()
                (root / "src/crypto").mkdir()
                for label in ("frozen", "current"):
                    entry = root / "src" / (label + ".hepta")
                    if label == "frozen":
                        entry.write_bytes(ENTRY.encode()+original)
                        includes = {}
                    else:
                        dependency = root / "src/crypto/ed25519_group.hepta"
                        dependency.write_bytes(current)
                        entry.write_text(ENTRY)
                        includes = {"src/current.hepta": [{"source": "src/crypto/ed25519_group.hepta",
                                                         "functions": list(FUNCTIONS)}]}
                    (root / "components.json").write_text(json.dumps({
                        "schema": "trnm.hia.component-includes.v1", "includes": includes}))
                    with patch.object(toolchain, "HIA_ROOT", root):
                        native = NativeModule(entry, byte_exports=("f0",),
                                              backend=backend, fixture_owner=Path(__file__))
                    with native:
                        # Exercise the same provenance capture as the complete
                        # CI qualifier, including the real canonical dependency.
                        build = qualify.native_build_record(native, source_inputs)
                        self.assertEqual(build["generated_fixture"]["owner"],
                                         "hia/tests/test_ed25519_word_io.py")
                        request = {"library": str(native.library), "sha256": native.artifact_sha256,
                                   "cases": rows}
                        completed = supervision.run([sys.executable, "-I", "-S", "-B", "-c", WORKER],
                            cwd=root, data=json.dumps(request).encode(), execution_seconds=60)
                        observed = progress(completed["stdout"], rows)
                        receipt = completed["receipt"]
                        self.assertEqual(receipt["outcome"], "success", completed["stderr"].decode(errors="replace"))
                        self.assertEqual(receipt["exit_code"], 0)
                        self.assertEqual(completed["stderr"], b"")
                        self.assertTrue(receipt["cleanup_complete"])
                        self.assertEqual(observed["parse_errors"], [])
                        self.assertEqual(observed["ready"]["artifact_sha256"], native.artifact_sha256)
                        self.assertEqual(observed["finished"]["artifact_sha256"], native.artifact_sha256)
                        self.assertEqual(observed["finished"]["completed"], len(rows))
                        self.assertEqual(observed["finished"]["host_compiler_modules_loaded"], [])
                        self.assertEqual(len(observed["cases"]), len(rows))
                        observed_versions.append(observed["cases"])
            self.assertEqual(observed_versions[0], observed_versions[1])
            for row, answer in zip(rows, observed_versions[1], strict=True):
                with self.subTest(backend=backend, case=row['label']):
                    self.assertTrue(answer['input_unchanged'])
                    self.assertTrue(answer['guards_unchanged'])
                    if row['mode'] == 2:
                        continue
                    work = before_work(row)
                    available = max(0, min(8, len(work)-row['offset']))
                    if row['mode'] == 1:
                        for i in range(available):
                            work[row['offset']+i] = (row['value'] >> (8*i)) & 255
                    self.assertEqual(answer['work_after_sha256'], hashlib.sha256(work).hexdigest())
                    self.assertEqual(answer['status'], 'returned' if available == 8 else 'trapped')
                    if available < 8:
                        # Direct Core traps call abort; pinned selfhost traps
                        # execute UD2. The frozen/current pair must agree too.
                        self.assertEqual(answer['signal'], 6 if backend == 'direct' else 4)
                        self.assertEqual(answer['output_hex'], 'a5'*8)
                    else:
                        self.assertEqual(answer['exit_code'], 0)
                        expected = row['value'] if row['mode'] == 0 else 0
                        self.assertEqual(answer['output_hex'], struct.pack('<Q', expected).hex())
        self.assertEqual(SOURCE.read_bytes(), current)
        print(json.dumps({'schema': 'trnm.hia.ed25519-word-io-boundary.v1',
                          'cases_per_backend': len(rows), 'native_calls': 4*len(rows),
                          'frozen_helpers_sha256': ORIGINAL_SHA256,
                          'production_sha256': hashlib.sha256(current).hexdigest()}, sort_keys=True), flush=True)


if __name__ == '__main__':
    unittest.main()
