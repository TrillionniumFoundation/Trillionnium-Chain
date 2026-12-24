"""Both-stock structure-only ABR1 qualification."""
from pathlib import Path
from hia.tests.native_support import NativeModule

SOURCE = Path(__file__).resolve().parents[1] / "src/node/sqlite_auth_borrowed_rows_structure.hepta"
import struct

NONE = 0xFFFFFFFF
U64_MAX = (1 << 64) - 1

def row(key, before, after):
    return struct.pack("<4sIIII", b"ABR1", 1, len(key),
                       NONE if before is None else len(before),
                       NONE if after is None else len(after)) + key + (before or b"") + (after or b"")

def done(count, reserved=0):
    return struct.pack("<4sIQI", b"ABR1", 2, count, reserved)

def cases():
    good = ((row(b"a",None,b""),(1,1,NONE,0)),
            (row(b"a",b"",None),(1,1,0,NONE)),
            (row(b"",None,None),(1,0,NONE,NONE)),
            (row(b"k"*160,b"x"*4096,b"y"*4096),(1,160,4096,4096)),
            (done(0),(2,0,0,0)),
            (done(257),(2,257,0,0)),
            (done(U64_MAX),(2,U64_MAX,0,0)))
    bad = (b"", done(1)[:19], b"AAAA"+done(1)[4:],
           done(1)[:-1]+b"\x01", done(1)+b"\x00", done(1,1),
           struct.pack("<4sIQI",b"ABR1",0,1,0),
           struct.pack("<4sIQI",b"ABR1",0x101,1,0),
           row(b"k"*161,None,None), row(b"k",b"x"*4097,None),
           row(b"k",None,b"x"*4097), row(b"k",None,b"x")[:-1],
           row(b"k",None,None)+b"x",
           struct.pack("<4sIIII",b"ABR1",1,NONE,0,0),
           struct.pack("<4sIIII",b"ABR1",1,0,NONE-1,0))
    for raw,tup in good:
        yield raw,b"\xa5"*36,0,struct.pack("<QQQQ",*tup)+b"\xa5"*4
    for raw in bad:
        yield raw,b"\xa5"*36,1,b"\xa5"*36
    yield good[0][0],b"\xa5"*31,2,b"\xa5"*31
    yield b"",b"\xa5"*31,1,b"\xa5"*31

def verify(test):
    scratch = b"\x7d"*4
    corpus = list(cases())
    for backend in ("direct","selfhost"):
        with NativeModule(SOURCE,backend=backend,byte_exports=("f0",)) as native:
            test.assertEqual(native.exports,frozenset(("f0",)))
            actual = native.call_many([("f0",(i,o,scratch)) for i,o,_,_ in corpus])
            for observed,(raw,out,status,want) in zip(actual,corpus,strict=True):
                observed.require_returned()
                test.assertEqual((observed.value,*observed.arguments),(status,raw,want,scratch))

            print(f"ABR1 structure {backend}: {len(corpus)} exact cases; image={native.artifact_sha256}",flush=True)
