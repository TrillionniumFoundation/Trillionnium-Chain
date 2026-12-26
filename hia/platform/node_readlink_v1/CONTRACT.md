# Single readlink observation, native Linux x86-64

This leaf supplies one missing kernel observation for a future HIA path resolver.
It is not canonicalize or realpath and is not yet called by ordinary Node.
The existing ordinary `path.canonicalize()?` statement is unchanged.

## Ownership and semantics

`node_readlink::read_link_once(&Path, &mut [u8]) -> io::Result<usize>` takes
raw Unix path bytes and exactly one caller-owned output span. HIA validates
the path, requests Linux syscall 89 once and interprets its signed result.
The transport performs no open, close, duplicate, seek, retry, buffer growth,
lexical normalization or target resolution. Kernel path lookup resolves
intermediate symlinks and reads the final symlink itself. A dangling or
self-referential final symlink can therefore be observed successfully.

Success returns the copied raw byte count without a terminal NUL. A count
equal to capacity does not prove completeness: Linux truncates to capacity.
An empty output span preserves the kernel EINVAL result. An empty path is
submitted unchanged. Embedded NUL is rejected before a syscall with
InvalidInput, no raw errno and the fixed display string
`file name contained an unexpected NUL byte`. Every Linux error 1..4095,
including EINTR, completes as that error without retry. No file type,
link count or permissions policy is added.

The input is immutable and count is written only on success. The output
span is passed directly to the kernel, so no stronger error atomicity
promise for its bytes is made than the syscall supplies. Rust keeps
allocation ownership and validates status, count and its adjacent guards.

## HIA protocol

Selfhost Core-u32 ABI:
`f0(readbuf, mutbuf, mutbuf) -> u32`. Scratch is unused.
A 32-byte little-endian header contains magic NRL1 at 0 (u32), phase at 4
(u32), capacity at 8 (u64), raw signed syscall bits at 16 (u64), and
reserved zero at 24 (u64). Phase 0 has raw=0 and is followed by raw path
bytes plus exactly one terminating NUL. Its minimum length is 33.
An interior NUL produces the explicit path error. Phase 1 is exactly
32 bytes and carries the actual syscall return.

A successful step writes exactly eight u64 words (64 bytes):
kind, syscall, status, count, capacity, next_phase, zero, zero.
The request is [1,89,0,0,capacity,1,0,0]. A completed result is
[0,0,status,count,capacity,0,0,0], with count zero on error. For successful
raw returns the full value must be nonnegative and no greater than
capacity. The negative errno interval is precisely -4095..-1.
Other frames return u32::MAX without writes; valid frames with less
than 64 output bytes return u32::MAX-1 without writes. Validation has
priority over output capacity. HIA path scanning and little-endian
word access helpers are exact namespace derivatives of the reviewed
database metadata leaf.

## Public transport ABI

`trnm_node_readlink_hia_v1(input*, input_len, output*, capacity, count*)`
returns u64. All spans must be valid for their declared lengths, disjoint,
and live for the call; count is one aligned usize. Capacity in the input
must equal the actual argument. Success=0, raw errno=1..4095,
contract failure=0x100000001, path NUL=0x100000002.
The private step is hidden; the public transport remains a global symbol.

## Qualification boundary

The isolated tests compile the actual HIA with the pinned selfhost
compiler, assemble the transport, and link those objects into Rust tests.
They check frame refusal atomicity, 64-bit count/capacity, all errno,
raw target bytes, truncation, empty paths, symlink traversal and final
no-follow, common kernel errors, and guarded public ABI refusal.
There is no libc realpath wrapper in this leaf. The complete glibc 2.39
resolver, getcwd, effective-directory access, dynamic buffer policy and
ordinary Node integration remain outside this leaf's claim.
