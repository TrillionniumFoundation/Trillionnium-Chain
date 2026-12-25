# Native no-follow pathname metadata

This module supplies the regular-file, symbolic-link and link-count observations
used by ordinary initialization pathname validation on Linux x86-64. HIA owns
embedded-NUL validation, statx availability, fallback and errno selection, field
extraction and file-type classification. The transport executes the requested
syscall. Rust retains path bytes and decodes the two-word public result.

## References and availability

The reference is [Rust 1.95.0 unix.rs](https://github.com/rust-lang/rust/blob/1.95.0/library/std/src/sys/fs/unix.rs),
Git blob 7db474544f04abc75e2d66ec007ebe4799a491d3. Its lstat path requests
AT_FDCWD, AT_SYMLINK_NOFOLLOW | AT_STATX_SYNC_AS_STAT, and
STATX_BASIC_STATS | STATX_BTIME.

The fallback follows [glibc lstat64.c](https://github.com/bminor/glibc/blob/glibc-2.39/sysdeps/unix/sysv/linux/lstat64.c),
blob cd09493c3a8d0e69804808fb0aa5d4005034b9fc, and
[glibc fstatat64.c](https://github.com/bminor/glibc/blob/glibc-2.39/sysdeps/unix/sysv/linux/fstatat64.c),
blob da496177c9a2ad1e149b01f54ebf1340440b101d. The x86-64 fallback uses
newfstatat with AT_FDCWD and AT_SYMLINK_NOFOLLOW. Metadata calls do not retry EINTR.

The bridge owns an AtomicU8 availability cache: Unknown 0, Present 1, Unavailable 2.
It samples the initial state into the immutable request. After a failed statx,
the transport samples again before HIA chooses propagation or the availability
probe. This cache is separate from std's private cache and from the descriptor
metadata cache. Their whole-process error histories are not interchangeable.
Libc interposition, allocation implementation and other ABIs are outside this
raw Linux syscall boundary.

## Private HIA ABI

The Selfhost entry is f0(readbuf, mutbuf, mutbuf) -> u32. Input is little-endian.

| Offset | Width | Meaning |
| --- | --- | --- |
| 0 | 4 | NPM1 magic: 827150414 |
| 4 | 4 | Phase: initial 0, statx 1, probe 2, newfstatat 3 |
| 8 | 4 | Initial availability |
| 12 | 4 | Availability after the ordinary statx call |
| 16 | 8 | Full raw syscall result |
| 24 | 8 | Saved positive errno from ordinary statx |
| 32 | Variable | Initial path plus final NUL, or 256 returned metadata bytes |

Phase 0 has at least 33 bytes, equal initial/current availability, and zero raw
and saved results. Returned phases have exactly 288 bytes. All phase, cache,
errno and geometry conditions are checked before output capacity.

The final path byte must be NUL. An interior NUL produces PATH_NUL without a
syscall. The empty path reaches the kernel. Non-UTF-8 bytes remain unchanged.
PATH_NUL becomes InvalidInput with no raw errno and the original display:
file name contained an unexpected NUL byte.

The 64-byte action is eight u64 words: action, cache update, syscall, status or
saved errno, observed mode, link count, next phase, file-type tag. Cache update
zero preserves the current shared state. Action and next phase agree.

| Action | Operation |
| --- | --- |
| 0 | Complete; syscall is zero |
| 1 | statx 332: AT_FDCWD, original path, flags 256, mask 4095 |
| 2 | statx probe: fd 0, null path and output, flags 0, mask 4095 |
| 3 | newfstatat 262: AT_FDCWD, original path, flags 256 |

Unavailable uses newfstatat immediately. Successful statx marks Unknown as
Present. A statx failure propagates when the second cache observation is Present;
otherwise HIA requests the probe. Probe EFAULT records Present and returns the
original error. Every other probe outcome records Unavailable and uses the
fallback. The fallback returns its own errno.

Statx mode is two bytes at structure offset 28; links are four bytes at offset 16.
In the 144-byte x86-64 stat structure, mode is four bytes at offset 24; links
are eight bytes at offset 16. Other metadata bytes do not affect these fields.
HIA derives S_IFMT and returns type tag Other 0, regular 1, or symbolic link 2.

Malformed input returns u32::MAX. Valid input with less than 64 output bytes
returns u32::MAX - 1. Both preserve every output and scratch byte. Success writes
only the first 64 output bytes; input, scratch and unused output remain intact.

## Transport and Rust boundary

The transport accepts only initial requests and checks length before reading
phase. One private call site processes both initial and fixed stack frames.
The original pathname remains live throughout all syscalls. No descriptor is
opened, closed, sought or written.

The public status is u64. Zero publishes two u64 words: links and file-type tag.
Positive errno 1..4095 is preserved; 0x100000001 is a private contract failure;
0x100000002 is PATH_NUL. Every nonzero status preserves the public output.

Rust checks full-width status, immutable input, unused bytes, guards, cache range
and type tag. It maps the tag to metadata accessors without deciding the namespace
verdict. Paths shorter than 384 bytes use a 416-byte input area with extra guards;
longer paths use checked allocation. There is no Rust filesystem fallback.

The existing node_init_path_validation owns the namespace verdict. A later
marker open must still check its actual descriptor; pathname observations do
not authorize a later descriptor.

## Qualification stages

The finite roster must exercise phase/errno transitions, field widths, all file
types, NUL and geometry, refusal atomicity, no-follow links, hard-link counts,
special files, non-UTF-8 names, short/long paths, and public ABI rejection.
C witnesses bind actual stat/statx layouts and syscall constants.

Source definition, Core admission and the finite native cases have separate
retained results. This integration candidate adds the fifteen-member static
builder and the ordinary Node pathname consumer. Its builder freshly emits the
thirteen-member marker-open predecessor before the two pathname objects; the
reference archive composition is not a production build input.

Complete Node/Worker execution, an actual published parent and the complete
caller-source qualification remain separate stages. This source definition
claims none of those stages. Finite checks alone do not close complete Node,
cross-target or package-retirement gates.
