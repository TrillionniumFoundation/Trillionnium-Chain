"""Physical source/tool observations for this versioned consumer only.

Atime is deliberately excluded; content, inode, link count, owner, permissions,
mtime, ctime and xattrs are rechecked. This is execution provenance, not a native
business qualification or a claim to observe every kernel event.
"""
import hashlib
import os
from pathlib import Path
import stat

FIELDS = ("st_dev","st_ino","st_mode","st_uid","st_gid","st_nlink",
          "st_size","st_mtime_ns","st_ctime_ns")


def physical(value):
    return {name:getattr(value,name) for name in FIELDS}


def pin(path, *, maximum=256 << 20):
    path = Path(path).absolute()
    if ".." in path.parts or any(p.is_symlink() for p in (path,*path.parents)):
        raise ValueError("Linked or traversing consumer input: "+str(path))
    descriptor = os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= maximum:
            raise ValueError("Bounded single regular consumer input required: "+str(path))
        attrs = {name:os.getxattr(descriptor,name).hex() for name in sorted(os.listxattr(descriptor))}
        pieces = []
        remaining = before.st_size
        while remaining:
            part = os.read(descriptor,min(remaining,1 << 20))
            if not part:
                raise ValueError("Short consumer source read")
            pieces.append(part)
            remaining -= len(part)
        if os.read(descriptor,1):
            raise ValueError("Consumer source grew during read")
        raw = b"".join(pieces)
        after = os.fstat(descriptor)
        current = os.stat(path,follow_symlinks=False)
        now_attrs = {name:os.getxattr(descriptor,name).hex() for name in sorted(os.listxattr(descriptor))}
        if physical(before) != physical(after) or physical(after) != physical(current) or attrs != now_attrs:
            raise ValueError("Consumer input changed during physical capture: "+str(path))
        return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                "mode":stat.S_IMODE(before.st_mode),"state":physical(before),"xattrs":attrs}
    finally:
        os.close(descriptor)


def capture(paths):
    return {str(Path(path).absolute()):pin(path) for path in sorted(set(paths),key=str)}


def verify(expected):
    actual = capture(expected)
    if actual != expected:
        changed = [name for name in expected if actual.get(name) != expected[name]]
        raise ValueError("Consumer physical input interval changed: "+repr(changed))
    return actual

