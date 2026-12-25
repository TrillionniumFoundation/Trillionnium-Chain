# Fixed-buffer generic cwd fallback, v1

## Public boundary

`node_getcwd_fallback::getcwd_fallback(output: &mut [u8]) -> io::Result<usize>`
implements the Linux x86-64 fixed-buffer generic traversal used by glibc 2.39.
Success returns complete raw bytes and a count including the terminating NUL.
Size zero with the non-null Rust span is EINVAL, size one is ERANGE, and any
insufficient fixed capacity is ERANGE. No caller span is grown or allocated.

The caller owns selection of raw getcwd versus this fallback, capacity growth,
and restarting the outer operation. This module does not call raw79, libc
getcwd/realpath, chdir/fchdir, or /proc. It does not modify the store caller.
Ordinary canonicalize as a whole remains subject to independent integration.

## Ownership and algorithm

The generic HIA machine owns every filesystem decision: lstat "." and "/",
parent openat with exactly O_RDONLY, independent parent fstat and fdopendir
fstat, old stream close before fdopendir, directory type and fcntl checks,
buffer-size clamp, inode hint scan, rewind and full second scan, ignored entry
stat failures, exact device/inode/type equality, slash/name prepend, fixed
capacity rejection, final close, and primary-error-preserving cleanup.
Entry stat uses AT_SYMLINK_NOFOLLOW. It adds no nlink, owner, file type, encoding,
or path-length policy beyond the generic algorithm.

Rust owns initialized buffers, the two-descriptor ownership registry, native
action dispatch, bounds/guard checks, final memmove, and io::Error conversion.
Only a successful native open enters the registry. Each close consumes its fd
before the kernel call and is never retried. HIA directs ordinary cleanup;
the registry drop is a final guard on ABI failure or host memory failure.
System-call errors, including EINTR, are not retried. No borrowed caller fd is
accepted or closed.

The private getcwd-entries HIA/transport derives from the existing NDN1 parser.
Its sole record behavior change is to return "." and ".." to outer HIA.
The original directory enumeration sources and objects are untouched.
This distinction is required when rewinddir's ignored lseek error is followed
by a dot record: glibc's next loop clears errno even though it skips that name.
The outer HIA handles both dot filtering and this errno lifetime. Direct EOF
after failed rewind preserves that errno; a later normal EOS maps to ENOENT.

## Internal ABI

The state-machine entry is the established Core-u32 six-argument byte ABI:
read buffer, mutable action buffer, mutable borrowed path buffer, each with
its exact length. State is 24 little-endian u64 words (192 bytes), event is
16 words (128 bytes), stat payload is 144 bytes, and an optional NDN1 frame
follows at byte 464. Magic is NGF1. The action output is exactly 256 bytes,
including the next state and eight action words; the last four are zero.

The read span length equals 464 plus the declared directory-frame length;
the borrowed path length equals the state and event capacities. NDN1 retains
its 64-byte header, 32768..1048576-byte directory buffer, bounded linux_dirent64
parser, six result words, and EOS 0x100000003. Names include arbitrary non-NUL
bytes. Inode zero is not filtered. The stat payload follows the Linux x86-64
kernel stat layout (dev 0, ino 8, mode 24, blksize 56).

Malformed frames return u32::MAX without writing action or path. A valid frame
with action extent less than 256 returns u32::MAX-1 without writes. Validation
runs before publication; all success/prepend stores are bounds-admitted.
The transport functions have fixed syscall numbers, flags, and path literals:
newfstatat 262, openat 257, fstat 5, fcntl 72, lseek 8, close 3.
The private entries transport retains the original parser's exact guards.

## Reference and validation scope

Primary reference: glibc tag glibc-2.39:
- https://github.com/bminor/glibc/blob/glibc-2.39/sysdeps/posix/getcwd.c
- https://github.com/bminor/glibc/blob/glibc-2.39/sysdeps/unix/sysv/linux/getcwd.c
- https://github.com/bminor/glibc/blob/glibc-2.39/sysdeps/unix/sysv/linux/fdopendir.c
- https://github.com/bminor/glibc/blob/glibc-2.39/sysdeps/unix/sysv/linux/opendir.c
- https://github.com/bminor/glibc/blob/glibc-2.39/sysdeps/unix/sysv/linux/readdir64.c

The independent generic oracle compiles the complete, byte-identical upstream
generic source with only its documented non-libc portability macros. Its
original LGPL notice is retained. It does not substitute the kernel fast
path. A public glibc call and a separate kernel syscall establish the actual
long-cwd split. Tests use self-owned fixtures and child-only cwd changes.

Protocol tests cover exact error ordering, two-fd cleanup, inode retry,
ignored entry-stat failures, EOF/rewind errno lifetime including dot records,
fixed capacity and bounded refusal. Actual filesystem tests compare root,
physical symlink entry, arbitrary bytes, rename/replacement, removed cwd,
unreadable parent, and cwd longer than 4096 bytes.

No privileged chroot/mount/unreachable namespace fixture is claimed.
No asynchronous pthread cancellation contract, whole Node qualification,
actual published parent, archive integration, or READY is claimed here.
The separate canonicalize integration is owned by its existing resolver task.
