# Database pathname metadata on Linux x86-64

This leaf implements the pathname observation used by ordinary database initialization.
Its Rust interface is `observe(&Path) -> io::Result<DatabaseMetadata>` in
`trnm-sqlite-io-boundary::node_db_metadata_statx`. The caller uses `dev()` and
`ino()`, both complete `u64` values. The snapshot also exposes mode, link count,
directory status and symlink status for direct filesystem comparison.

## Path and syscall semantics

The final symbolic link is followed, matching `std::fs::metadata` in the pinned
Rust 1.95.0 Linux implementation. The statx request uses syscall 332 with
AT_FDCWD (-100), flags 0, and mask 4095. The fallback uses newfstatat syscall 262
with AT_FDCWD and flags 0. Both receive the original complete Unix pathname bytes.
The transport does not open the file, canonicalize the path, test existence first,
retry EINTR, or change descriptor state. Empty paths reach the kernel.

The database observation imposes no file-kind or link-count policy. In particular,
following a directory, hard link, FIFO or socket returns its facts without adding
an is_file or single-link requirement. Missing and looping links return the kernel
error. An interior NUL returns InvalidInput with no raw errno and the message
"file name contained an unexpected NUL byte".

## Ownership and ABI

The private HIA export is
`trnm_node_db_metadata_statx_step_hia_v1(readbuf, mutbuf, mutbuf) -> u32`.
It uses the existing NDM1 frame and action protocol: a 32-byte header followed by
a terminated pathname in phase 0, or a 256-byte kernel-result area in later phases.
The output is exactly ten little-endian u64 words (80 bytes): action, cache update,
syscall number, status or saved errno, mode, nlink, device, inode, next phase,
and file kind. File kind is 0 for other, 1 for directory and 2 for symlink.
The path/result geometry, errno state machine, GNU device encoding and private
output refusal rules are inherited unchanged from the directory metadata leaf.
Only the HIA program identifier changes; following is selected by the transport.

The public symbol is `trnm_node_db_metadata_statx_hia_v1`. Its arguments are
an immutable input pointer and length, a pointer to an independent atomic cache
byte, and a writable five-u64 output span. Successful output order is mode, nlink,
device, inode, and kind. The call returns 0 on success, 1 through 4095 for the
unchanged kernel errno, 0x100000001 for a contract failure, or 0x100000002 for an
interior NUL. Every nonzero return preserves the caller's output fields.

HIA validates path NULs, controls statx availability and fallback, extracts full
metadata fields, computes the GNU device value from all 32 bits of major and
minor, and classifies file mode. The transport moves frames, performs the requested
syscall, validates actions, and publishes only a complete successful result.
Rust owns guarded buffers, wraps errors, and retains the HIA facts without
recomputing device arithmetic or filesystem policy.

## Availability

The cache is independent of std and the existing no-follow leaf. Values are
0 (unknown), 1 (present) and 2 (unavailable). Cache 2 directly requests newfstatat.
A successful statx call from unknown records present. A failed call with current
cache present returns its original errno. Otherwise HIA requests the existing
null-pointer statx availability probe: EFAULT records present and returns the
original error; every other probe result records unavailable and requests fallback.
The fallback's actual errno is returned unchanged. No error path retries EINTR.

## Validation scope

The four adapted private-step cases exercise all errno values 1 through 4095,
availability transitions, high bits of statx device/inode, full-width fallback
device/inode/link count, request geometry, NUL handling and guard preservation.
The three real-filesystem cases compare with `std::fs::metadata`, including
file and directory symlinks, dangling links, relative and absolute link chains,
self and two-link loops, hard links, rename/unlink, FIFO/socket facts, non-UTF-8
and long paths, and existing descriptor state. Every comparison also calls the
public ABI with initial cache values 0, 1 and 2, so the forced fallback is checked
against the same following oracle.

These are isolated leaf tests. Whole Node qualification and publication require
the caller and build integration to be exercised on their actual parent.
