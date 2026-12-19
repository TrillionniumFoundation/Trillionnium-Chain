"""Native Settlement point recovery agrees with the existing decoder.

The fast path has the two private, disjoint Settlement layouts and the
initialized Ed25519 constants supplied by st_public_key/sb_verify_cached.
RFC 8032 section 5.1.3 combines division and square-root recovery in one
exponentiation: x = u*v^3*(u*v^7)^((p-5)/8). The independent integer oracle
below deliberately uses inversion followed by square-root recovery instead.

Both native decoders retain canonical-y, nonsquare and negative-zero refusals.
Their successful complete extended points must agree. Private temporary fields
may differ. Unexpected layouts and incomplete arenas use the existing native
decoder; shared mappings compare every byte, including writes before a trap.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import random
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.pq_auth.qualification import supervision
from hia.tests.native_support import NativeModule
from hia.tests.test_sha256_words import progress

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/service_settlement/trust.hepta"
GROUP = ROOT / "hia/src/crypto/ed25519_group.hepta"
ORIGINAL_DECODE_SHA256 = "e7a13db1f00802fbffb3ace4b2504ded5fe974d1734609b9aab8997d401c30cc"
P = (1 << 255) - 19
D = -121665 * pow(121666, P - 2, P) % P
SQRT_MINUS_ONE = pow(2, (P - 1) // 4, P)
ENTRY = '''hia-asm.v1 hepta.hia.program.v8 settlement_point_decode_test
fn f0(s:readbuf,o:mutbuf,w:mutbuf) -> (u32) effects(read,write,trap) entry(b0)
block b0(s:readbuf,o:mutbuf,w:mutbuf)
  zero:usize = const() {"value":0}
  eight:usize = const() {"value":8}
  sixteen:usize = const() {"value":16}
  mode:u64 = call(o,zero) {"function":"ed_load64"}
  out:u64 = call(o,eight) {"function":"ed_load64"}
  encoded:u64 = call(o,sixteen) {"function":"ed_load64"}
  none:u64 = const() {"value":0}
  old:bool = compare.eq(mode,none)
  branch old baseline(w,out,encoded) changed(w,out,encoded)
block baseline(bw:mutbuf,bo:u64,be:u64)
  ob:usize = int.cast(bo) {"mode":"wrap"}
  eb:usize = int.cast(be) {"mode":"wrap"}
  baseline_code:u32 = call(bw,ob,eb) {"function":"ed_point_decode"}
  ret(baseline_code)
block changed(cw:mutbuf,co:u64,ce:u64)
  changed_code:u64 = call(cw,co,ce) {"function":"st_point_decode"}
  code:u32 = int.cast(changed_code) {"mode":"wrap"}
  ret(code)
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
p=(1<<255)-19;d=-121665*pow(121666,p-2,p)%p;sqrt_minus_one=pow(2,(p-1)//4,p)
def emit(row):print(json.dumps(row,sort_keys=True),flush=True)
def initial(row):
 memory=bytearray(b'\xa5'*row['extent'])
 for offset,value in ((133120,0),(133248,1),(133376,d),(133504,2*d%p),(133632,sqrt_minus_one),(133760,p)):
  for i in range(16):
   at=offset+8*i
   if at<=len(memory) and 8<=len(memory)-at:memory[at:at+8]=struct.pack('<Q',(value>>(16*i))&65535)
 at=row['encoded'];raw=bytes.fromhex(row['bytes'])
 if at<=len(memory):
  count=min(len(raw),len(memory)-at);memory[at:at+count]=raw[:count]
 return bytes(memory)
raw=open(request['library'],'rb').read()
assert hashlib.sha256(raw).hexdigest()==request['sha256']
fd=os.memfd_create('trnm-settlement-point',os.MFD_ALLOW_SEALING)
position=0
while position<len(raw):
 count=os.write(fd,raw[position:]);assert count>0;position+=count
fcntl.fcntl(fd,getattr(fcntl,'F_ADD_SEALS',1033),15)
library=ctypes.CDLL('/proc/self/fd/'+str(fd))
fn=library.f0;fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3;fn.restype=ctypes.c_uint64
emit({'event':'ready','artifact_sha256':request['sha256'],'cases':len(request['cases']),
      'dumpable':libc.prctl(3,0,0,0,0),'child_cpu_limit_seconds':1,'child_wall_limit_seconds':2})
completed=0
try:
 for index,row in enumerate(request['cases']):
  payloads=[b'',struct.pack('<3Q',row['mode'],row['out'],row['encoded']),initial(row)]
  mappings=[];views=[];args=[];before=[]
  for payload in payloads:
   memory=mmap.mmap(-1,len(payload)+16);memory[:]=b'\x5c'*8+payload+b'\xc5'*8
   view=(ctypes.c_uint8*len(memory)).from_buffer(memory)
   mappings.append(memory);views.append(view);before.append(bytes(memory))
   args.extend([ctypes.c_void_p(ctypes.addressof(view)+8),len(payload)])
  elapsed=mmap.mmap(-1,8);elapsed[:]=bytes(8)
  pid=os.fork()
  if pid==0:
   try:
    for stream in (0,1,2):os.close(stream)
    resource.setrlimit(resource.RLIMIT_CPU,(1,1))
    start=time.monotonic_ns();result=fn(*args);elapsed[:]=struct.pack('<Q',time.monotonic_ns()-start)
    os._exit(result if result in (0,1,2) else 81)
   except BaseException:os._exit(82)
  started=time.monotonic();deadline=started+2;status=None
  emit({'event':'started','index':index,'pid':pid,'started_monotonic':started,'deadline_monotonic':deadline})
  while status is None:
   if time.monotonic()>=deadline:
    emit({'event':'child-timeout','index':index,'pid':pid,'seconds':time.monotonic()-started})
    raise TimeoutError('native point decoding exceeded 2 seconds')
   got,value=os.waitpid(pid,os.WNOHANG)
   if got:status=value;break
   time.sleep(min(0.001,max(0,deadline-time.monotonic())))
  after=[bytes(memory) for memory in mappings];work=after[2][8:-8]
  outcome=({'status':'trapped','signal':os.WTERMSIG(status)} if os.WIFSIGNALED(status)
           else {'status':'returned','exit_code':os.WEXITSTATUS(status)})
  ignored=bytearray(payloads[2]);observed=bytearray(work)
  for start,end in ((row['out'],row['out']+512),(138752,139776)):
   if start<=len(ignored):
    end=min(end,len(ignored));ignored[start:end]=bytes(end-start);observed[start:end]=bytes(end-start)
  answer={**row,**outcome,'input_unchanged':after[:2]==before[:2],
    'guards_unchanged':all(a[:8]==b[:8] and a[-8:]==b[-8:] for a,b in zip(after,before)),
    'outside_fields_unchanged':ignored==observed,
    'work_before_sha256':hashlib.sha256(payloads[2]).hexdigest(),
    'work_after_sha256':hashlib.sha256(work).hexdigest(),
    'output_hex':work[row['out']:row['out']+512].hex(),
    'native_elapsed_ns':struct.unpack('<Q',elapsed[:])[0]}
  emit({'event':'completed','index':index,'pid':pid,'seconds':time.monotonic()-started,'answer':answer})
  completed+=1
  elapsed.close();del view;views.clear()
  for memory in mappings:memory.close()
finally:os.close(fd)
emit({'event':'finished','artifact_sha256':request['sha256'],'completed':completed,
      'host_compiler_modules_loaded':[name for name in sys.modules if name.startswith('hepta')]})
'''


def integer_decode(encoded):
    assert len(encoded) == 32
    value = int.from_bytes(encoded, "little")
    sign, y = value >> 255, value & ((1 << 255) - 1)
    if y >= P:
        return 1, None
    numerator = (y * y - 1) % P
    denominator = (D * y * y + 1) % P
    assert denominator != 0
    square = numerator * pow(denominator, P - 2, P) % P
    x = pow(square, (P + 3) // 8, P)
    if x * x % P != square:
        x = x * SQRT_MINUS_ONE % P
    if x * x % P != square:
        return 2, None
    if x == 0 and sign:
        return 1, None
    if x & 1 != sign:
        x = P - x
    coordinates = (x, y, 1, x * y % P)
    point = b"".join(((coordinate >> (16 * limb)) & 65535).to_bytes(8, "little")
                     for coordinate in coordinates for limb in range(16))
    return 0, point


def cases():
    rows = []
    ys = [0, 1, 2, 3, 4, 5, 19, P - 2, P - 1, *range(P, 1 << 255)]
    rng = random.Random(803225519)
    ys += [rng.randrange(P) for _ in range(32)]
    for out, encoded in ((134400, 140544), (134912, 140288)):
        for y in ys:
            for sign in (0, 1):
                rows.append({"label": f"point-{out}-{y}-{sign}", "out": out, "encoded": encoded,
                             "extent": 140800, "bytes": (y | sign << 255).to_bytes(32, "little").hex(),
                             "fast": True})
        # RFC 8032 section 7.1 public keys and signature R components.
        for raw in ("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
                    "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
                    "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025",
                    "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155",
                    "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"):
            rows.append({"label": f"rfc-{out}-{raw}", "out": out, "encoded": encoded,
                         "extent": 140800, "bytes": raw, "fast": True})
    base = (4 * pow(5, P - 2, P) % P).to_bytes(32, "little").hex()
    for extent in (0, 1, 127, 133000, 134399, 139775, 139776, 140287, 140319, 140575, 140799):
        for out, encoded in ((134400, 140544), (134912, 140288)):
            rows.append({"label": f"short-{extent}-{out}", "out": out, "encoded": encoded,
                         "extent": extent, "bytes": base, "fast": False})
    for out, encoded in ((128, 140544), (134400, 140543), (134401, 140544),
                         (134912, 140544), (134400, 140288), (134400, 134400),
                         (140672, 140544), ((1 << 64) - 128, 140544),
                         ((1 << 64) - 1, 140544), (134400, (1 << 64) - 1)):
        rows.append({"label": f"layout-{out}-{encoded}", "out": out, "encoded": encoded,
                     "extent": 140800, "bytes": base, "fast": False})
    return rows


def fixture(root):
    """Retain exact production dependencies and their independent admission."""
    manifest = json.loads((ROOT / "hia/components.json").read_bytes())
    entries = {}
    sources = {}

    def capture(name):
        if name in sources:
            return
        raw = (ROOT / "hia" / name).read_bytes()
        sources[name] = raw
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        dependencies = manifest["includes"].get(name, [])
        if dependencies:
            entries[name] = dependencies
        for dependency in dependencies:
            capture(dependency["source"])

    capture("src/service_settlement/trust.hepta")
    group = sources["src/crypto/ed25519_group.hepta"]
    owned = {m[1].decode(): m[0] for m in re.finditer(
        rb"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end\n", group)}
    needed = {"ed_point_decode"}
    while True:
        expanded = needed | {callee.decode() for name in needed
                             for callee in re.findall(rb'"function":"([^"]+)"', owned[name])}
        if expanded == needed:
            break
        needed = expanded
    entry = root / "src/point.hepta"
    entry.write_text(ENTRY)
    entries["src/point.hepta"] = [
        {"source": "src/crypto/ed25519_group.hepta", "functions": sorted(needed)},
        {"source": "src/service_settlement/trust.hepta", "functions": ["st_point_decode"]},
    ]
    (root / "components.json").write_text(json.dumps({"schema": manifest["schema"], "includes": entries}))
    return entry, {"hia/" + name: hashlib.sha256(raw).hexdigest() for name, raw in sources.items()}


class SettlementPointDecodeTests(unittest.TestCase):
    def test_original_and_integer_oracles_cover_complete_points_refusals_and_traps(self):
        from hia.tools import toolchain
        from hia.tools.qualify import build_provenance

        original = re.search(rb"(?ms)^fn ed_point_decode\([^\n]*\n.*?^end\n", GROUP.read_bytes()).group()
        self.assertEqual(hashlib.sha256(original).hexdigest(), ORIGINAL_DECODE_SHA256)
        source_before = SOURCE.read_bytes()
        samples = cases()
        rows = [dict(row, mode=mode) for mode in (0, 1) for row in samples]
        artifacts = os.environ.get("TRNM_HIA_SETTLEMENT_POINT_ARTIFACT_DIR")
        timings = {}
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory(prefix="trnm-settlement-point-") as tmp:
                root = Path(tmp)
                entry, source_inputs = fixture(root)
                source_inputs["hia/tests/test_settlement_point_decode.py"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
                with patch.object(toolchain, "HIA_ROOT", root):
                    native = NativeModule(entry, byte_exports=("f0",), backend=backend, fixture_owner=Path(__file__))
                with native:
                    provenance = build_provenance(native, source_inputs)
                    request = {"library": str(native.library), "sha256": native.artifact_sha256, "cases": rows}
                    completed = supervision.run([sys.executable, "-I", "-S", "-B", "-c", WORKER],
                        cwd=root, data=json.dumps(request).encode(), execution_seconds=60)
                    observed = progress(completed["stdout"], rows)
                    receipt = completed["receipt"]
                    if artifacts:
                        destination = Path(artifacts).absolute() / backend
                        if ROOT == destination or ROOT in destination.parents:
                            raise ValueError("Point-decoder evidence must be outside the checkout")
                        destination.mkdir(parents=True)
                        files = {"fixture.hepta": entry.read_bytes(), "test.py": Path(__file__).read_bytes(),
                            "components.json": (root / "components.json").read_bytes(),
                            "provenance.json": json.dumps(provenance, indent=2).encode(),
                            "module.so": native.library.read_bytes(), "worker.py": WORKER.encode(),
                            "stdout.raw": completed["stdout"], "stderr.raw": completed["stderr"],
                            "request.json": json.dumps(request, indent=2).encode(),
                            "build.json": json.dumps(native.receipt, indent=2).encode(),
                            "supervision.json": json.dumps(receipt, indent=2).encode()}
                        for name, raw in files.items():
                            (destination / name).write_bytes(raw)
                        for name in source_inputs:
                            if name.startswith("hia/src/"):
                                target = destination / "sources" / name
                                target.parent.mkdir(parents=True, exist_ok=True)
                                target.write_bytes((ROOT / name).read_bytes())
                        (destination / "manifest.json").write_text(json.dumps({name: {
                            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                            for name, raw in files.items()}, indent=2) + "\n")
                    self.assertEqual(receipt["outcome"], "success", completed["stderr"].decode(errors="replace"))
                    self.assertEqual(receipt["exit_code"], 0)
                    self.assertEqual(completed["stderr"], b"")
                    self.assertTrue(receipt["cleanup_complete"])
                    self.assertEqual(receipt["killpg_attempts"], [])
                    self.assertEqual(observed["parse_errors"], [])
                    self.assertEqual(observed["ready"]["artifact_sha256"], native.artifact_sha256)
                    self.assertEqual(observed["finished"]["artifact_sha256"], native.artifact_sha256)
                    self.assertEqual(observed["finished"]["completed"], len(rows))
                    self.assertEqual(observed["finished"]["host_compiler_modules_loaded"], [])
                    self.assertEqual(len(observed["cases"]), len(rows))
                halves = (observed["cases"][:len(samples)], observed["cases"][len(samples):])
                counts = {"valid": 0, "noncanonical": 0, "nonsquare": 0, "fallback": 0, "trapped": 0}
                timings[backend] = {"original_ns": 0, "sqrt_ratio_ns": 0}
                for row, old, new in zip(samples, *halves, strict=True):
                    with self.subTest(backend=backend, case=row["label"]):
                        self.assertTrue(new["input_unchanged"])
                        self.assertTrue(new["guards_unchanged"])
                        self.assertEqual(new["status"], old["status"])
                        if not row["fast"]:
                            counts["fallback"] += 1
                            for key in ("exit_code", "signal", "work_after_sha256", "output_hex"):
                                self.assertEqual(new.get(key), old.get(key))
                            if new["status"] == "trapped":
                                counts["trapped"] += 1
                                self.assertEqual(new["signal"], 4 if backend == "selfhost" else 6)
                            continue
                        self.assertEqual(new["status"], "returned")
                        self.assertTrue(new["outside_fields_unchanged"])
                        code, point = integer_decode(bytes.fromhex(row["bytes"]))
                        self.assertEqual(old["exit_code"], code)
                        self.assertEqual(new["exit_code"], code)
                        counts[("valid", "noncanonical", "nonsquare")[code]] += 1
                        if code == 0:
                            self.assertEqual(bytes.fromhex(new["output_hex"]), point)
                            self.assertEqual(old["output_hex"], new["output_hex"])
                            timings[backend]["original_ns"] += old["native_elapsed_ns"]
                            timings[backend]["sqrt_ratio_ns"] += new["native_elapsed_ns"]
                self.assertGreater(counts["valid"], 0)
                self.assertGreater(counts["noncanonical"], 0)
                self.assertGreater(counts["nonsquare"], 0)
                self.assertGreater(counts["trapped"], 0)
                timings[backend]["cases"] = counts
        self.assertEqual(SOURCE.read_bytes(), source_before)
        print(json.dumps({"schema": "trnm.hia.settlement-point-decode.v1",
            "cases_per_decoder_per_backend": len(samples), "native_calls": 4 * len(samples),
            "baseline_function_sha256": ORIGINAL_DECODE_SHA256,
            "production_sha256": hashlib.sha256(source_before).hexdigest(), "timings": timings}, sort_keys=True), flush=True)


if __name__ == "__main__":
    unittest.main()
