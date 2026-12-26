# Native marker descriptor metadata with statx

This module implements the mode and link-count observation needed by marker validation on Linux x86-64. HIA owns the decision sequence, errno selection and field extraction. The assembly transport executes the requested system calls on a borrowed descriptor. Rust keeps the File alive and validates the public result.

Selected Node initialization marker validation observes the same borrowed File through this native boundary. Its finite source and native results are tracked separately from complete Node and Worker qualifications.

## Availability ownership and compatibility

The Rust bridge owns one AtomicU8 shared by calls through this native module: Unknown = 0, Present = 1, Unavailable = 2. Native x86-64 byte loads and stores provide relaxed atomic operations. The transport also accepts an explicit caller-owned AtomicU8 pointer for independent finite tests.

The transition algorithm follows the statx path in Rust 1.95.0 std, including its second availability read after a failed statx and its null-pointer availability probe. The reference is [Rust 1.95.0 unix.rs](https://github.com/rust-lang/rust/blob/1.95.0/library/std/src/sys/fs/unix.rs), Git blob 7db474544f04abc75e2d66ec007ebe4799a491d3.

This cache is separate from std's private cache. The implementation does not claim shared cache history with other std filesystem calls, compatibility with libc interposition, or equivalence of all process-wide failure histories. Consumer migrations must retain those distinctions. The ABI exposes only the two fields actually needed by marker validation.

1. An initial Unavailable observation requests fstat directly.
2. Otherwise statx uses the borrowed fd, an empty string, AT_EMPTY_PATH | AT_STATX_SYNC_AS_STAT (4096), and STATX_BASIC_STATS | STATX_BTIME (4095).
3. Successful statx publishes stx_mode and stx_nlink. An initially Unknown cache is stored as Present.
4. After failed statx, a current Present observation returns the original errno immediately.
5. Otherwise a second statx call uses fd 0, null pathname and output pointers, zero flags and the same mask. EFAULT establishes Present and returns the first error. Every other valid syscall result establishes Unavailable and requests fstat.
6. fstat publishes its complete mode and link count on success, or propagates its errno. There is no EINTR retry loop.

Concurrent cache stores follow the same relaxed load/store algorithm. The bridge never resets the process cache.

## Pure HIA frame

The input is exactly 288 bytes, all integer fields little endian:

| Offset | Width | Meaning |
| --- | --- | --- |
| 0 | 4 | NST1 magic |
| 4 | 4 | Phase: 0 initial, 1 statx returned, 2 probe returned, 3 fstat returned |
| 8 | 4 | Initial availability observation |
| 12 | 4 | Availability observed after the first statx |
| 16 | 8 | Raw Linux syscall result |
| 24 | 8 | First statx errno retained while probing/falling back |
| 32 | 256 | Kernel output buffer |

Raw syscall results are zero or the complete negative-errno range -1 through -4095. Invalid cache values, phases, frame geometry, raw statuses and impossible error-routing fields are rejected before output capacity is considered.

The 64-byte result consists of eight u64 words: action, cache store, syscall number, status, mode, links, next phase, reserved zero. Actions 0/1/2/3 mean completed/statx/probe/fstat. Cache store 0 means no store; 1 and 2 store Present and Unavailable. A requested probe carries the first errno in status. Only a successful completed action publishes metadata fields.

Statx reads nlink at buffer offset 16 as u32 and mode at offset 28 as u16. fstat reads nlink at offset 16 as u64 and mode at offset 24 as u32. No statx fields are synthesized from an assumed presence mask: the kernel compatibility fields are used as in the reference conversion.

The private Core ABI returns u32: zero for a valid action, u32::MAX for an invalid frame and u32::MAX - 1 for insufficient output. Invalid input takes precedence over short output. Failure preserves all output and scratch bytes. Success changes only the first 64 output bytes; input and scratch remain unchanged. Input, output and scratch spans must be live and pairwise disjoint.

## Public transport

The public SysV ABI is trnm_node_marker_metadata_statx_hia_v1(fd: i32, cache: *mut u8, output: *mut u64) -> u64. The cache points to a live AtomicU8. The output points to exactly two live, aligned u64 words. The descriptor is borrowed for the complete call. Native never opens, closes, seeks or retains it.

The public status is zero, an errno from 1 through 4095, or the full-width contract status 0x100000001. Output words change only on success. The Rust decoder checks output guards, status width, cache range and mode width without a Rust metadata fallback.

## Finite verification scope

The pure HIA harness checks all errno values, availability transitions, original-error retention, statx/fstat field widths, ignored output bytes and atomic refusal. The filesystem harness checks files, links, rename/unlink, offset preservation, directories, sockets, FIFO, O_PATH symlinks, raw invalid descriptors and invalid cache bytes.

The real filesystem cases require the tested host's statx support and explicitly exercise Unknown, Present and Unavailable input caches. Unsupported/probe-error routes are independently covered by the pure phase harness. A separate deliberate-defect fixture exercises only the Rust decoder.

Two C variants witness the glibc and kernel statx layout and syscall constants. These finite checks alone do not establish Node integration, whole-project completion, cross-target support, workload qualification or legacy retirement.
