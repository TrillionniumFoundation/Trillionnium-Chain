# Complete directory synchronization in HIA

The native Linux x86-64 owner implements the ordinary operation
`File::open(path)?.sync_all()`, including the owned descriptor's close.
The complete raw Unix pathname is passed without UTF-8 conversion, trimming,
normalization, directory-only flags or a new length limit.

HIA validates interior NUL before opening. It requests openat(AT_FDCWD, path,
O_RDONLY|O_CLOEXEC, 0666), retries open and fsync on EINTR without a counter,
and closes the acquired descriptor once after either fsync success or error.
The close result is ignored and never replaces the primary fsync result.
Ordinary File::open may open a regular file or follow a symlink; this entry
preserves that behavior. No unlink, creation, write or lock operation is issued.

## Canonical source reuse

The new source owns frame geometry, initial-state validation and exclusion of
the cleanup-only phase. It imports the canonical nc_* helpers from the existing
initialization-cleanup component through components.json. Its initial state
calls the directory-validation transition with zero predecessor status;
it does not request or claim any preceding unlink. Every subsequent state uses
the canonical open/fsync/close transition implementation. The predecessor's
source, objects and five-member archive remain unchanged.

## NDS1 frame and transition

The immutable frame is ASCII NDS1 at bytes 0..4, twelve zero bytes at 4..16,
path length as LEu64 at 16..24, one zero byte at 24, then the complete path at
25 followed by a zero terminator. Its exact extent is 26 + path length.
The spare field and zero prefix allow canonical directory-path helper reuse;
they cannot encode another operation.

The six-span step accepts the frame, at least 64 output bytes and at least
32 mutable state bytes. State and action words retain the canonical cleanup
layout. Allowed phases are 0 (new), 2 (open result), 3 (fsync result), 4 (close
result), and 5 (terminal). Phase 1 is refused. New state must be entirely zero.
The first action is openat or an interior-NUL terminal error.

Malformed geometry wins before short state; invalid state wins before short
output. Refusals preserve all output and state bytes. Successful publication
changes only the 64-byte action prefix and 32-byte state prefix. Input and both
suffixes remain unchanged. Terminal states are idempotent.

Public status is zero for success, 1..4095 for the unchanged Linux errno,
0x100000002 for the standard interior-NUL InvalidInput error, and 0x100000001
for an internal contract failure. Status is interpreted at full u64 width.
The Rust decoder reconstructs the NUL diagnostic from a fixed invalid path
containing only NUL, preserving std Debug and inner-error shape. It never
replays the real path; this diagnostic refuses before any system call.
The minimal assembly transport dispatches only HIA's action and returns the
complete syscall result to the next HIA transition. It implements no retry or
error-selection policy. It checks the full native RAX envelope.

## Validation and integration

The default Rust body stays intact. The existing explicit Node initialization
feature and selfhost profile select the complete path owner through a separate
two-member archive. The earlier five-member archive is not replaced.

Direct and pinned Selfhost execute an independent action inventory, including
every errno, full descriptor boundaries, repeated EINTR, ignored close results,
atomic refusal and wide raw paths. Direct's existing test wrapper has a 1 MiB
input ceiling; the two wider path cases execute through pinned Selfhost's
existing explicit private-input opt-in. That fixture limit is not an API limit.

Standalone Rust boundary and real filesystem/std comparisons are recorded
separately from pure step execution. Frame allocation must succeed; allocation
failure timing is not claimed identical to std's stack/CString path handling.
Physical power-loss, cross-target behavior and whole-chain migration require
their own acceptance evidence. No node service is started by these checks.

## Ordinary Node qualification

qualify_node.py executes the original four initialization unit tests, the
original four-cut process integration test, both original native Node profiles,
strict scoped Clippy, and the eight cross-profile initialization/cold-reopen CLI
calls. It reuses the frozen command builders, test rosters, metadata checks,
predecessor ELF inspector, and CLI executor without altering their sources.
The selected actual ordinary, unit, and integration ELF files additionally
require the complete two-member directory-sync text and its actual RX load
mapping; default artifacts must omit the new symbols.

The versioned Cargo-event adapter admits only the single canonical OUT_DIR
search string or exactly two byte-identical copies of that same string when
the unchanged SQLite C layout witness is also selected. This handles the
existing Node emitter and C witness both printing the same search directory.
The raw Cargo event and raw build stdout remain retained, the frozen predecessor
archive checker validates the one exact filesystem candidate, and distinct
locations, alias spellings, extra repeats and missing witness evidence refuse.
Four focused regressions cover these positive and negative cases.

A fresh external report directory is always required. An explicit external
Cargo target root can reuse the prior isolated per-mode/per-role cache while
the new run captures its own commands, actual artifacts and source interval.
This does not relax the original Cargo arguments, compiler profiles, test
rosters, timeouts, error handling or final executable readback.


## Private and public return contracts

The private step uses the pinned Selfhost legacy
f0(readbuf, mutbuf, mutbuf) -> u32 Core contract selected by
hia/tools/toolchain.py. The separately supported Direct borrowed-byte wrapper
packs its Core u32 result with ABI guard status in the upper word. That packed
Direct result is not the Selfhost return contract.

The installed Selfhost wrapper's complete machine code loads its Core return
slot into RAX before returning. The assembly transport requires the complete
bound result to be zero; this does not interpret a Selfhost ABI-status field.
The public handwritten trnm_node_directory_sync_hia_v1 entry independently
returns the documented u64 status, including the two reserved values above
2^32. Its Rust declaration and full-width status checks remain unchanged.
