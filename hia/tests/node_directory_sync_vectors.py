"""Independent plans for Rust 1.95 File::open(path)?.sync_all() and File drop."""
import struct
INVALID = 0xffffffff
CAPACITY = 0xfffffffe
NUL = 0x100000002
MASK = (1 << 64) - 1
MAX_FD = (1 << 31) - 1
def words(*values):
    return struct.pack("<" + "Q" * len(values), *(v & MASK for v in values))
def frame(path=b"private"):
    return b"NDS1\0\0\0\0" + words(0, len(path)) + b"\0" + path + b"\0"
def opened():
    return words(1, 0, 257, 2, -100, 25, 0x80000, 0o666), words(2, 0, 0, 0)
def syncing(fd):
    return words(1, 0, 74, 0, fd, 0, 0, 0), words(3, 0, fd, 0)
def closing(fd, error):
    return words(1, 0, 3, 0, fd, 0, 0, 0), words(4, 0, fd, error)
def done(error):
    return words(0, error, 0, 0, 0, 0, 0, 0), words(5, 0, 0, error)
def vectors():
    rows = []
    def add(name, state=words(0,0,0,0), expected=None, status=0, request=None,
            output_size=79, state_suffix=b"\xce"*17):
        request = frame() if request is None else request
        original = state + state_suffix
        output = b"\xa5" * output_size
        if status == 0:
            assert expected is not None and output_size >= 64 and len(state) == 32
            after = [request, expected[0] + output[64:], expected[1] + state_suffix]
        else:
            assert expected is None
            after = [request, output, original]
        rows.append({"name":name, "arguments":[request,output,original],
                     "status":status, "expected_arguments":after})
    add("initial-opens-without-unlink", expected=opened())
    for fd in (0,1,7,MAX_FD):
        add(f"open-fd-{fd}", words(2,fd,0,0), syncing(fd))
        add(f"sync-fd-{fd}", words(3,0,fd,0), closing(fd,0))
    for error in range(1,4096):
        add(f"open-errno-{error}", words(2,-error,0,0), opened() if error==4 else done(error))
        add(f"sync-errno-{error}", words(3,-error,7,0), syncing(7) if error==4 else closing(7,error))
    for saved in (0,1,4,5,4095):
        for raw in (0,-1,-4,-9,-4095,1,MAX_FD,1<<63,MASK):
            add(f"close-ignored-{saved}-{raw}", words(4,raw,7,saved), done(saved))
    for saved in (0,1,4,4095,NUL):
        add(f"terminal-idempotent-{saved}", words(5,0,0,saved), done(saved))
    for path in (b"",b"\xff\x80\n/...",b"file-or-symlink",b".././directory"):
        add("raw-path-"+path.hex(), expected=opened(), request=frame(path))
    for path in (b"\0",b"a\0b",b"late\0",b"\xff\0tail"):
        add("nul-path-"+path.hex(), expected=done(NUL), request=frame(path))
    wide=b"x"*((1<<20)+257)
    add("wide-path-no-cap", expected=opened(), request=frame(wide))
    add("wide-path-late-nul", expected=done(NUL), request=frame(wide+b"\0"))
    original=frame()
    malformed=[(f"short-frame-{n}",original[:n]) for n in range(26)]
    for at in range(16):
        changed=bytearray(original); changed[at]^=1
        malformed.append((f"header-byte-{at}",bytes(changed)))
    for length in (0,6,8,MASK):
        malformed.append((f"length-{length}", original[:16]+words(length)+original[24:]))
    for at in (24,len(original)-1):
        changed=bytearray(original); changed[at]=1
        malformed.append((f"terminator-{at}",bytes(changed)))
    malformed += [("extra-byte",original+b"\0"),("missing-terminator",original[:-1])]
    for name,request in malformed:
        add(name,state=b"",status=INVALID,request=request,output_size=0,state_suffix=b"")
    for n in range(32):
        add(f"short-state-{n}",state=b"\0"*n,status=CAPACITY,output_size=0,state_suffix=b"")
    invalid=[
        (0,1,0,0),(0,0,1,0),(0,0,0,1),(1,0,0,0),(1,-4,0,0),
        (2,MAX_FD+1,0,0),(2,1<<63,0,0),(2,-4096,0,0),(2,0,1,0),(2,0,0,1),
        (3,1,7,0),(3,-4096,7,0),(3,0,MAX_FD+1,0),(3,0,7,1),
        (4,0,MAX_FD+1,0),(4,0,7,4096),(4,0,7,NUL),
        (5,1,0,0),(5,0,1,0),(5,0,0,4096),(5,0,0,NUL+1),(6,0,0,0),(MASK,0,0,0)]
    for state in invalid:
        add("invalid-state-"+"-".join(map(str,state)),words(*state),status=INVALID,output_size=0)
    for n in range(64):
        add(f"short-output-{n}",status=CAPACITY,output_size=n)
    for size in (64,65,96):
        for tail in (b"",b"\xce",b"\xce"*64):
            add(f"exact-capacity-{size}-{len(tail)}",expected=opened(),output_size=size,state_suffix=tail)
    for i in range(257):
        add(f"open-eintr-repeat-{i}",words(2,-4,0,0),opened())
        add(f"sync-eintr-repeat-{i}",words(3,-4,7,0),syncing(7))
    assert len({row["name"] for row in rows})==len(rows)
    return rows
