# Ordinary initialization directory metadata

This leaf replaces the single directory snapshot acquired by
`fs::symlink_metadata(path)` immediately before
`initialization_directory(...)` in ordinary Node initialization. It implements
Linux x86-64 no-follow pathname metadata, including the complete device and inode
identity later stored in `directory_id`.

HIA owns request validation, the statx availability decision, fallback selection,
errno selection, field extraction, device-number construction, and directory or
symbolic-link classification. The assembly transport executes those requests.
Rust owns the request allocation, typed field decoding and error wrapping. The
selected route has no Rust or libc metadata fallback.

## Source stage and parent boundary

The current stage defines source and a fixed finite roster. Core admission,
native emission, layouts executed as C witnesses, finite test execution,
production archives, and complete Node/Worker qualification each require their
own actual result. No result from another metadata leaf establishes this leaf's
functional pass.

`actual_published_parent` remains null. The source-only consumer illustration is
derived explicitly from the prepared PathExists21 store/library plus the narrow
permissions and recursive-mkdir deltas. Those are prepared inputs, not a
published Git parent. A later integration must independently bind the actual
published parent, preserve its five selected PathExists expressions, its
permissions and mkdir calls, its journal and Worker sources, and apply only this
leaf's two store edits and single library insertion. It must not copy a complete
prepared store over a later actual source.

The source inverse records complete parent/current bytes, exact edit positions,
and round-trip equality for each consumer. Its first inverse recovers that
prepared composition. The composition separately reverses mkdir and permissions
to the exact prepared PathExists21 files. This does not authenticate a Git
commit, capture, qualification receipt, or production archive.

The routing condition remains the existing native feature plus
`ordinary_initialization_precheck`:
not observation-only, not existing-owner-only, and Legacy or AuthenticatedV1.
Default and nonordinary routes call the original `fs::symlink_metadata(path)`
once and retain its `io::Error`. The selected route obtains one native snapshot.

The new private Rust snapshot stores only the four facts consumed at this site:
directory, symlink, device and inode. The public native bridge additionally
exposes the observed mode and link count. The original
`initialization_directory` policy is unchanged. Its call remains before
canonicalize, pathname checks, owner acquisition and existing-owner validation.
All later device/inode uses retain the same value from this snapshot. This leaf
does not reopen a path, pin an inode, authorize a descriptor or eliminate a
filesystem race. Existing-owner checks remain on their original path.

## Locked Rust and platform oracle

The primary Rust oracle is the installed 1.95.0 source:

- `library/std/src/sys/fs/unix.rs`, 88655 bytes,
  SHA256 `77c6419ee048c348d9ed4bef226ce6ceb735d6077d0eb9f6bcac0ef46fa7b86d`.
- `try_statx` reads and updates its availability cache, requests
  `STATX_BASIC_STATS | STATX_BTIME`, and constructs `st_dev` with
  `libc::makedev(stx_dev_major, stx_dev_minor)`.
- It copies `stx_ino`, `stx_nlink`, and `stx_mode` into the corresponding
  stat64 fields. It does not require the returned mask bits before copying
  these compatibility fields.
- `lstat` passes AT_FDCWD and AT_SYMLINK_NOFOLLOW | AT_STATX_SYNC_AS_STAT.
  The installed Linux x86-64 fallback is newfstatat with no-follow.
  These metadata calls use cvt, not an EINTR retry loop.

The layout and device-number definitions are also bound to the installed
`bits/struct_stat.h` (6190 bytes,
`00b3b33c165454470de0f21b324867ec6e9b43e34f5d503121adf021cad8202e`),
`linux/stat.h` (7006 bytes,
`c20889137b96f2a0a3ff3a250842fe226426cb67dce84a2354b50cab2ab348e2`),
and `bits/sysmacros.h` (2953 bytes,
`ce4b410a5c1bb6b412025a9e7ef1da880c8ef802530660d7b43638ab7f36ac8a`).
The same new C source is defined for two separate kernel/glibc layout builds.
It checks every consumed offset/width, syscall and flag, and 5041 full-u32
major/minor pairs against actual sysmacros `makedev`, `major` and `minor`.
Reading headers is source evidence; it is not a claim that those C builds ran.

Libc interposition, other ABIs, allocator implementation, and arbitrary
whole-process cache history are outside this raw Linux syscall boundary.

## Private HIA frame

The Selfhost entry is `f0(readbuf, mutbuf, mutbuf) -> u32`. The native private
symbol is `trnm_node_directory_metadata_statx_step_hia_v1`. Multi-byte integers
are little-endian. The valid live input/output/scratch spans must be disjoint;
this is a raw-ABI precondition, not a dynamically checked overlap guarantee.

| Offset | Width | Meaning |
| --- | --- | --- |
| 0 | 4 | NDM1 magic, decimal 827147342 |
| 4 | 4 | Phase: initial 0, statx 1, availability probe 2, newfstatat 3 |
| 8 | 4 | Initial availability: Unknown 0, Present 1, Unavailable 2 |
| 12 | 4 | Availability sampled after the ordinary statx result |
| 16 | 8 | Full raw syscall return, zero or negative errno in u64 encoding |
| 24 | 8 | Saved positive errno from the ordinary statx failure |
| 32 | variable | Initial path and final NUL, or 256 metadata bytes |

Phase 0 has at least 33 bytes. Initial and current cache values must agree;
raw and saved results must be zero. Returned phases have exactly 288 bytes.
The initial path must end in NUL. Every prior interior NUL is reported as
PATH_NUL. Empty paths reach the kernel. Relative paths, redundant separators,
dot components and non-UTF8 bytes are passed unchanged.

Returned raw values must encode zero or errno 1..4095. Statx is reachable only
from initial Unknown/Present and has no saved error. Probe is reachable only
after an attempted statx whose second cache sample was not Present, with saved
errno 1..4095. Fallback is reachable from initial/current Unavailable with no
saved error, or from that probe route. The exact phase/cache relationships are
validated before output capacity.

A pure frame is a function of its supplied state and bytes. It has no global
anti-replay property and does not prove that a caller actually issued the
reported syscall. The real transport owns the internal returned frames and
fills them from actual syscalls.

## Private action and availability

The action is 80 bytes: ten u64 words.

| Word | Meaning |
| --- | --- |
| 0 | Action: complete 0, statx 1, probe 2, newfstatat 3 |
| 1 | Cache update: preserve 0, store Present 1, store Unavailable 2 |
| 2 | Requested syscall number, or zero when complete |
| 3 | Complete status or saved errno for a probe request |
| 4 | Observed mode |
| 5 | Observed link count |
| 6 | Device |
| 7 | Inode |
| 8 | Next phase, exactly equal to action |
| 9 | HIA kind: Other 0, Directory 1, Symlink 2 |

Every request has zero metadata fields and zero kind. Statx requests syscall332,
AT_FDCWD(-100), the original path, flags256, mask4095 and a 256-byte zeroed buffer.
The probe requests syscall332 with fd0, null path/output, flags0 and mask4095.
Fallback requests syscall262, AT_FDCWD, the same path, flags256 and a zeroed
144-byte stat region inside the 256-byte workspace.

Initial Unavailable skips statx and uses the fallback. A successful statx
records Present if the initial sample was Unknown. A failed statx samples
availability again: Present returns the original errno; otherwise HIA requests
the probe. Probe EFAULT records Present and returns the saved original error.
Every other raw probe outcome, including a hypothetical zero return, records
Unavailable and requests fallback. Fallback returns its own error. EINTR is
an ordinary error in each phase; no metadata syscall is retried.

The bridge owns an independent AtomicU8 cache. It is separate from std's private
cache and from every other leaf's cache. A concurrent valid cache update can
change which supported path is used. Matching the original algorithm does not
equate their unrelated process-wide cache histories.

## Full-width field extraction

All offsets in this table are relative to the metadata structure, hence the
HIA input offsets add the 32-byte header.

| Field | statx offset/width | newfstatat stat offset/width |
| --- | --- | --- |
| mode | 28 / 2 | 24 / 4 |
| nlink | 16 / 4 | 16 / 8 |
| inode | 32 / 8 | 8 / 8 |
| device | major136 / 4 and minor140 / 4 | 0 / 8 |

Statx mode and nlink are zero-extended. The fallback preserves all 32 mode bits
and all 64 nlink/device/inode bits. No signed, pointer-sized or 32-bit
intermediate truncates device or inode.

For u32 major M and u32 minor m, HIA computes the Linux GNU dev_t encoding:

```text
(m % 256) + (M % 4096) * 256
+ (m / 256) * 2^20 + (M / 4096) * 2^44
```

These four terms occupy disjoint bits, including high32-bit major/minor input.
Their maximum sum is u64::MAX. Division constants are nonzero. The C and Rust
oracles use the independent mask/shift form and actual sysmacros. Inode and
fallback nlink may themselves be u64::MAX; that value is not an invalid field.

HIA derives the type from `mode & 0170000`: 0040000 is Directory and
0120000 is Symlink; all other kinds are Other. Unconsumed metadata bytes,
including statx mask, timestamps, ownership and padding, do not change these
facts. This matches the fields consumed by the original caller.

Malformed input returns u32::MAX. Valid input with output capacity below80
returns u32::MAX-1. Both preserve all input, output and scratch bytes. On
success only the first80 output bytes are written; scratch, input and output
suffix remain unchanged. Validation is completed before any output write.

## Public transport and checked bridge

The public symbol is `trnm_node_directory_metadata_statx_hia_v1`.
Arguments are immutable input pointer/length, a live atomic byte cache, and an
aligned writable five-u64 output span. It returns full-width u64 status.
The caller supplies disjoint valid spans and backing memory; arbitrary bad
pointers are outside this ABI.

Zero publishes mode, nlink, device, inode and kind in that order, exactly40
bytes. Positive errno1..4095 is returned intact. 0x100000001 means an internal
contract refusal; 0x100000002 means PATH_NUL. Every nonzero status leaves the
public five-word output unchanged. This is single-call publication, not an
inter-thread atomic40-byte store.

The transport has one private HIA call site, three syscall sites and a 368-byte
stack allocation after five saved registers. It retains the original path in
a saved register, uses a separate local288-byte returned frame, and restores
all callee-saved registers. It opens, closes or seeks no descriptor.

It validates the complete returned action shape before applying that action's
cache update or publishing fields: next/action equality, kind and cache range,
request syscall/status/zero metadata, done syscall and positive-status shape,
and u32 mode extent. A later refusal does not roll back a valid earlier shared
cache update; concurrent cache accesses remain possible. Public output still
remains untouched on a nonzero result.

Rust derives the const input pointer from owned mutable provenance. It checks
the original header/path/NUL, all adjacent and unused input bytes, output
guards, cache range, full status, u32 mode and kind. Error output writes are
rejected. It does not recompute mode classification or device arithmetic.
The five result fields expose `mode`, `nlink`, `dev`, `ino`, `is_dir`
and `is_symlink` accessors without deciding the namespace verdict.

PATH_NUL becomes InvalidInput, no raw errno, with the original display
"file name contained an unexpected NUL byte". Kernel errno is wrapped with
`io::Error::from_raw_os_error`. Private ABI failures are InvalidData.
The path shorter-than384 case uses a bounded stack buffer; larger input uses
checked extent arithmetic and owned allocation.

## Defined finite roster

Exactly ten Rust methods are defined across four independent harnesses:

1. `directory_metadata_availability_preserves_errno_and_no_follow_fallback`
2. `directory_metadata_statx_full_device_inode_and_kind_match_oracle`
3. `directory_metadata_newfstatat_preserves_all_u64_fields`
4. `directory_metadata_geometry_nul_and_refusal_are_atomic`
5. `directory_metadata_links_rename_and_descriptor_state_match_std`
6. `directory_metadata_no_follow_directory_and_special_files_match_std`
7. `directory_metadata_raw_paths_nul_and_cache_match_std`
8. `directory_metadata_bridge_checks_full_width_and_every_span`
9. `directory_metadata_transport_rejects_noncanonical_actions_atomically`
10. `directory_metadata_transport_keeps_request_and_returned_layouts_exact`

The pure step cases cover all errno1..4095, availability transitions, high
major/minor bits, u64::MAX and single-bit/complement field values, all type
nibbles, ignored bytes, path lengths/NUL, malformed-state precedence and every
short output extent. Real filesystem comparisons use only explicit fresh owned
test roots and compare mode/nlink/dev/ino/type and original error information
with std. They include directories, regular/hard-linked files, symbolic links,
dangling and trailing-slash links, FIFO, socket, relative and non-UTF8 paths,
long paths, rename/unlink and an existing descriptor's offset/liveness.

Bridge mocks deliberately corrupt only live owned allocations and validate
full-width status and rejection of input/guard/error-output damage. Transport
mocks link the real assembly to a fake private step, never to a production HIA
step. Their raw-layout test executes statx/newfstatat on its fresh directory and
an explicit null EFAULT probe. The preceding EACCES and the requested action
sequence are mocked. Pure error replay and mock actions are not actual kernel
EINTR, EACCES or statx-unavailability injection.

The kernel and glibc C builds independently verify layouts and dev_t encoding.
The eventual finite controller must bind original object, renamed private
object, transport object, exact symbols, unique PLT32 call/addend-4, complete
loaded executable text and caller input/tool intervals. Any actual finite
failure is retained; a source definition or reference archive is not a
production qualification. Complete Node44/6ELF/8CLI/5-tests-per-profile and
Worker product gates remain separate and unchanged.
