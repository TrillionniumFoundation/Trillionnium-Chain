"""Source-backed expected plans for Rust 1.95 unlink/open/fsync/drop sequencing.

This oracle supplies syscall results; it never performs filesystem I/O. The
production HIA source is not imported or evaluated to compute expectations.
"""
import struct

INVALID = 0xffffffff
CAPACITY = 0xfffffffe
NUL = 0x100000002
MASK = (1 << 64) - 1
MAX_FD = (1 << 31) - 1
MARKER = b"private/initializing.json"
DIRECTORY = b"private"


def words(*values):
    return struct.pack("<" + "Q" * len(values), *(value & MASK for value in values))


def frame(marker=MARKER, directory=DIRECTORY):
    return b"NCL1\0\0\0\0" + words(len(marker), len(directory)) + marker + b"\0" + directory + b"\0"


def done(code):
    return words(0, code, 0, 0, 0, 0, 0, 0), words(5, 0, 0, code)


def unlink():
    return words(1, 0, 87, 1, 24, 0, 0, 0), words(1, 0, 0, 0)


def opened(marker=MARKER):
    return words(1, 0, 257, 2, -100, 25 + len(marker), 0x80000, 0o666), words(2, 0, 0, 0)


def syncing(fd):
    return words(1, 0, 74, 0, fd, 0, 0, 0), words(3, 0, fd, 0)


def closing(fd, code):
    return words(1, 0, 3, 0, fd, 0, 0, 0), words(4, 0, fd, code)


def vectors():
    rows = []
    def add(name, state=words(0, 0, 0, 0), expected=None, status=0, request=None,
            output_size=79, state_suffix=b"\xce"*17):
        if request is None:
            request = frame()
        original_state = state + state_suffix
        out = b"\xa5" * output_size
        if status == 0:
            assert expected is not None and output_size >= 64 and len(state) == 32
            after = [request, expected[0] + out[64:], expected[1] + state_suffix]
        else:
            assert expected is None
            after = [request, out, original_state]
        rows.append({"name": name, "arguments": [request, out, original_state],
                     "status": status, "expected_arguments": after})
    add("initial-unlink", expected=unlink())
    add("unlink-success-open", words(1, 0, 0, 0), opened())
    for fd in [0, 1, 7, MAX_FD]:
        add(f"opened-fd-{fd}", words(2, fd, 0, 0), syncing(fd))
        add(f"fsync-success-close-{fd}", words(3, 0, fd, 0), closing(fd, 0))
    errors = [1, 2, 4, 5, 9, 11, 13, 22, 28, 4094, 4095]
    for error in errors:
        add(f"unlink-errno-{error}-no-retry", words(1, -error, 0, 0), done(error))
        add(f"open-errno-{error}", words(2, -error, 0, 0),
            opened() if error == 4 else done(error))
        add(f"fsync-errno-{error}", words(3, -error, 7, 0),
            syncing(7) if error == 4 else closing(7, error))
    # Close's result is ignored even when it is not a conventional kernel value.
    # Most critically, EINTR does not cause a second close and cannot erase EIO.
    for saved in [0, 1, 4, 5, 4095]:
        for raw in [0, -1, -4, -9, -4095, 1, MAX_FD, 1 << 63, MASK]:
            add(f"close-ignored-{saved}-{raw}", words(4, raw, 7, saved), done(saved))
    for status in [0, 4, 5, 4095, NUL]:
        add(f"terminal-idempotent-{status}", words(5, 0, 0, status), done(status))
    for marker, directory, label in [
        (b"", b"", "empty"),
        (b"\xff\x80\n/...", b"\xfe\tpath", "nonutf8-controls"),
        (b"./m", b"file-or-symlink", "opaque-directory"),
    ]:
        add(f"raw-path-{label}", expected=unlink(), request=frame(marker, directory))
        add(f"raw-directory-{label}", words(1, 0, 0, 0), opened(marker),
            request=frame(marker, directory))
    for marker in [b"\0", b"a\0b", b"late\0", b"\xff\0tail"]:
        add(f"marker-nul-{marker.hex()}", expected=done(NUL), request=frame(marker, b"d"))
    for directory in [b"\0", b"a\0b", b"late\0", b"\xff\0tail"]:
        request = frame(MARKER, directory)
        add(f"directory-nul-does-not-block-unlink-{directory.hex()}", expected=unlink(), request=request)
        add(f"directory-nul-after-unlink-{directory.hex()}", words(1, 0, 0, 0), done(NUL), request=request)
        add(f"unlink-error-precedes-directory-nul-{directory.hex()}", words(1, -5, 0, 0), done(5), request=request)
    # Arbitrarily long raw bytes are still scanned for the std NUL error.
    wide = b"x" * (1024 * 1024 + 257)
    add("wide-marker-no-host-cap", expected=unlink(), request=frame(wide, b"d"))
    add("wide-marker-late-nul", expected=done(NUL), request=frame(wide + b"\0", b"d"))
    add("wide-directory-late-nul", words(1, 0, 0, 0), done(NUL), request=frame(b"m", wide + b"\0"))

    good = frame()
    malformed = [(f"short-{n}", good[:n]) for n in range(26)]
    for at in range(8):
        changed = bytearray(good);changed[at] ^= 1
        malformed.append((f"header-byte-{at}", bytes(changed)))
    for m, d in [(MASK, 0), (0, MASK), (MASK, MASK), (len(MARKER)+1, len(DIRECTORY)),
                 (len(MARKER), len(DIRECTORY)+1), (len(MARKER)-1, len(DIRECTORY))]:
        malformed.append((f"length-{m}-{d}", good[:8] + words(m, d) + good[24:]))
    for at in [24+len(MARKER), len(good)-1]:
        changed=bytearray(good);changed[at]=1
        malformed.append((f"terminator-{at}", bytes(changed)))
    malformed += [("extra-byte", good+b"\0"), ("missing-last-byte", good[:-1])]
    for label, request in malformed:
        # Malformed framing wins before either short state or short output.
        add(label, state=b"", status=INVALID, request=request, output_size=0, state_suffix=b"")
    for n in range(32):
        add(f"state-short-{n}", state=b"\0"*n, status=CAPACITY, output_size=0, state_suffix=b"")
    invalid_states = [
        (0,1,0,0),(0,0,1,0),(0,0,0,1),(1,1,0,0),(1,-4096,0,0),
        (1,0,1,0),(1,0,0,1),(2,MAX_FD+1,0,0),(2,1<<63,0,0),
        (2,0,1,0),(2,0,0,1),(3,1,7,0),(3,-4096,7,0),(3,0,MAX_FD+1,0),
        (3,0,7,1),(4,0,MAX_FD+1,0),(4,0,7,4096),(4,0,7,NUL),
        (5,1,0,0),(5,0,1,0),(5,0,0,4096),(5,0,0,NUL+1),(6,0,0,0),(MASK,0,0,0),
    ]
    for state in invalid_states:
        add("invalid-state-"+"-".join(map(str,state)), words(*state), status=INVALID, output_size=0)
    for n in range(64):
        add(f"output-short-{n}", status=CAPACITY, output_size=n)
    for size in [64, 65, 96]:
        for tail in [b"", b"\xce", b"\xce"*64]:
            add(f"exact-capacity-{size}-{len(tail)}", expected=unlink(),
                output_size=size, state_suffix=tail)
    # More than the historical fixture's fixed-eight EINTR budget, with no
    # native or host retry limit. These remain pure requested-plan observations.
    for i in range(257):
        add(f"open-eintr-repetition-{i}", words(2, -4, 0, 0), opened())
        add(f"sync-eintr-repetition-{i}", words(3, -4, 7, 0), syncing(7))
    assert len({row["name"] for row in rows}) == len(rows)
    return rows
