# One raw getcwd observation, native Linux x86-64

This leaf is one input to a future pathname resolver. It does not replace
libc getcwd, realpath, canonicalize or any existing Node caller.

## Ownership and exact syscall scope

node_getcwd::getcwd_once(&mut [u8]) -> io::Result<usize> borrows the
caller's output and invokes Linux x86-64 syscall 79 exactly once. Success
returns the complete raw byte count INCLUDING the single terminal NUL.
For example, the process root is two bytes: slash followed by NUL.
There is no truncation success. No UTF-8 conversion, first-slash policy,
allocation of output, growth, retry, fd operation or directory traversal
is added. The leaf does not read PWD and does not change process cwd.

The raw kernel result is authoritative. On ordinary reachable paths,
an insufficient capacity, including zero, produces ERANGE. An unlinked
cwd produces ENOENT; a path beyond the kernel's internal PATH_MAX limit
produces ENAMETOOLONG even if the caller provides a larger buffer.
All Linux errno values 1..4095, including EINTR, complete without retry.
Output is passed directly to the kernel: its bytes receive no stronger
failure-atomicity promise than the syscall gives. Count is written only
on success. Rust checks count guards, its bounds and NUL framing.

This is deliberately a different API from glibc 2.39 getcwd. A nonnull
buffer with zero capacity is EINVAL in that wrapper. NULL/zero requests
allocation; the wrapper also invokes its generic parent-directory
algorithm when the syscall returns ENAMETOOLONG or a nonabsolute result.
That algorithm can recover paths beyond the raw kernel limit. A raw
"(unreachable)" prefix is not rejected by this leaf; no namespace/chroot
test is performed and no glibc-equivalence claim covers that case.

Primary semantic references (complete original retrievals are retained
outside the candidate production source map):

- Linux v6.8 fs/d_path.c, SYSCALL_DEFINE2(getcwd):
  https://github.com/torvalds/linux/blob/v6.8/fs/d_path.c
- glibc 2.39 Linux getcwd wrapper:
  https://github.com/bminor/glibc/blob/glibc-2.39/sysdeps/unix/sysv/linux/getcwd.c
- glibc 2.39 generic getcwd algorithm:
  https://github.com/bminor/glibc/blob/glibc-2.39/sysdeps/posix/getcwd.c

## HIA protocol

The pinned Selfhost Core-u32 interface is
f0(readbuf, mutbuf, mutbuf) -> u32; scratch is unused.
Input is EXACTLY 32 little-endian bytes: magic NGC1 at offset 0 (u32),
phase at 4 (u32), capacity at 8 (u64), raw signed syscall bits at 16
(u64), and reserved zero at 24 (u64).
Phase 0 requires raw=0. Phase 1 carries the actual signed return.

A successful step writes exactly eight u64 action words (64 bytes):
kind, syscall, status, count, capacity, next_phase, zero, zero.
The request is [1,79,0,0,capacity,1,0,0].
Completion is [0,0,status,count,capacity,0,0,0]; count is zero on error.
Success requires 2 <= raw <= capacity and raw <= i64::MAX.
Exactly -4095..-1 maps to positive errno. Other negative values,
zero/one success counts, bad magic/reserved/phase/size or initial
nonzero return are contract refusals. Frame validation precedes output
capacity. Refusal u32::MAX and short output u32::MAX-1 write nothing.
The little-endian helpers are exact namespace derivatives of the
already compiled readlink HIA helpers.

## Public transport ABI

trnm_node_getcwd_hia_v1(input*, input_len, output*, capacity, count*)
returns u64. Each span must be valid, live and disjoint for the call;
count is one aligned usize. The frame capacity must match the argument.
Success is zero; raw errno is 1..4095; contract refusal is 0x100000001.
A valid initial request is mandatory before the only syscall instruction.
The private HIA step is hidden; the public transport is global.

## Actual verification boundary

The isolated qualification compiles the actual HIA and assembly and links
both into the Rust bridge and independent test programs. Pure-step tests
cover complete 64-bit capacity/result handling, every errno and atomic
malformed/short-frame refusal. OS comparisons use libc's generic syscall
entry with number 79 as an independent raw oracle, plus direct glibc
getcwd calls to expose the deliberately different wrapper semantics.

All cwd changes and mutations are confined to fresh fixture child
processes. Cases include the root path, raw non-UTF8 names, symlink entry,
exact/short/zero/extra capacities, ignored PWD, rename and replacement
of the current directory name, deletion, and a directory tree exceeding
4096 bytes constructed and removed using child-relative components.
The parent cwd is checked unchanged. Buffers and count are guarded.

The complete long-path fallback, parent enumeration, resolver state,
effective-directory access, ordinary caller, Cargo/archive integration,
actual parent binding and full Node/Worker qualification remain separate.
