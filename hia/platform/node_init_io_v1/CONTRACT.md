# Node initialization I/O: HIA transition and syscall transport, version 1

`step.hepta` owns write-all, bounded-read, progress, error, EOF, WriteZero, EINTR
retry and transition-to-fsync decisions. `borrowed_linux_x64.S` is a minimal
Linux x86-64 SysV transport. It invokes the compiled HIA transition before every
syscall and after every raw syscall result. The separate marker encoder remains
byte-for-byte original. This component alone does not claim whole-node,
persistent-node, system-I/O, cross-target or deployment qualification.

The earlier full assembly loop and HIA ELF constructor are external reference
artifacts only. They cannot be counted as an HIA rewrite of I/O control flow.

## Ordinary ownership and behavior

The caller retains descriptor ownership. These functions never open, close, dup,
seek, pread, truncate, change permissions, take locks or install signal handlers.
`read` and `write` advance the original shared file-description offset. All caller
spans are private, disjoint and valid throughout the call. The safe Rust bridge
retains original open/metadata/regular-file/link-count checks.

Public interfaces are in `node_init_io.h`; the platform has 64-bit usize.

| Operation | Success | Failure |
| --- | --- | --- |
| write_all_sync | Write all bytes, then fsync; empty bytes still fsync | First non-EINTR write error, zero write gives WriteZero, or subsequent fsync error |
| read_prefix | EOF or limit, then publish actual count; limit zero has no syscall | First non-EINTR read error; consumed prefix and actual offset remain advanced, actual count is not published |
| sync | fsync | First non-EINTR fsync error |

EINTR retries are unbounded. No business size cap or rollback is introduced.
Real spans remain subject to checked allocation/slice geometry. Full-u64 step
tests are arithmetic tests, not claims of allocations of those sizes.

Status is 0 success, 1..4095 unchanged positive Linux errno, 0x100000000
WriteZero. The latter maps to io::ErrorKind::WriteZero, raw_os_error None and
Display `failed to write whole buffer`. 0x100000001 is a contract failure, never
a replacement OS error or fallback. Match full u64 before narrowing errno.

## HIA transition ABI

The standard f0 six span arguments are renamed in the actual object to
`trnm_node_init_io_step_hia_v1`. The private foreign-buffer return is a
full RAX envelope: low 32 bits are the Core result, high 32 bits are wrapper
ABI status. The pinned Direct wrapper explicitly packs errors into the high
half; testing EAX alone would incorrectly accept such errors. The shim tests
the full RAX. The separately pinned Selfhost legacy-f0 object is qualified
with full-RAX observations for valid, malformed and short-capacity returns.
Both source and actual object identities are mandatory; a different emitter
cannot inherit that observation merely from the Core u32 type.

Input is exactly 32 bytes:

| Offset | Width | Value |
| --- | --- | --- |
| 0 | 4 | ASCII NIS1 |
| 4 | 1 | mode 0 write-all/sync, 1 read-prefix, 2 sync |
| 5 | 1 | phase 0 initial, 1 data result, 2 sync result |
| 6 | 2 | Reserved zero |
| 8 | 8 | limit LEu64 |
| 16 | 8 | progress LEu64 |
| 24 | 8 | raw syscall rax bit pattern LEu64 |

Output is 48 bytes, six LEu64: next phase, status, progress, syscall number,
offset, count. Phase 1 requests one data syscall, phase 2 one fsync, phase 3 is
HIA's completed decision. Nonterminal status is zero. Terminal syscall/offset/
count are zero. Data offset=progress, count=limit-progress; fsync offset/count=0.

Return 0 is a complete plan; FFFFFFFF malformed; FFFFFFFE capacity under 48.
Complete validation precedes capacity; a measurement pass never writes. All
refusals preserve output. Input, scratch and output suffix after 48 are always
unchanged. Scratch is unused. The source has no external Core includes.

Mode/phase must be 0..2, reserved zero, progress<=limit. Sync mode requires zero
limit. Initial states require zero progress/raw. Data results require mode 0/1
and progress<limit; positive result must fit remaining. Negative result is valid
only for errno 1..4095. Sync results require mode 0/2 and progress==limit, and
either zero or valid negative errno. Other states are malformed.

Data result zero is read EOF or WriteZero; sync result zero succeeds. Only HIA
accumulates positive progress. EINTR repeats the same pending operation without
a retry counter. Completed writes request fsync; completed reads return success.

## Minimal transport and publication

The shim has three public entries and one common local transport, with exactly
one undefined relocation target: hidden `trnm_node_init_io_step_hia_v1`. It
dispatches HIA action codes, never derives completion from progress or raw rax,
never compares errno, and never accumulates progress. Pointer formation adds
the HIA offset to the borrowed base. Raw rax is stored unchanged for the next
step. The actual pointer is published only on HIA's successful terminal action.

Publication must bind source, pinned compiler receipt, original and renamed
step objects, shim source/object and unchanged marker source/object. Linked text
validation must cover the entire step/transport and actual shim-to-step call.
Emission, standalone I/O qualification and selected ordinary Node qualification
remain separate claims. Default build behavior/fences remain intact.

## Preserved Node sequencing

Node retains namespace/owner.lock checks, exact context construction, marker
create_new and flags, metadata checks, four original fault cuts, SQLite commit,
marker removal and directory sync order. Only encoding and borrowed File I/O
are selected. No node service or production network is activated.

The original encoder takes exactly 96 bytes (genesis, parameters, schema, 32
opaque bytes each), returns 234 original JSON bytes or FFFFFFFE for wrong extent
or short output, and leaves scratch untouched. Opaque values are transported;
no cryptographic operation or security assumption is changed or investigated.

## Reproducible static archive interface

Run the source helper from a reviewed complete checkout with explicit compiler
pins and a fresh external output directory:

    python3 hia/platform/node_init_io_v1/static_build.py --output-dir /absolute/new-output --compiler /absolute/pinned-compiler --compiler-sha256 EXACT_SHA --caller-source trillionnium/crates/trnm-pon-node/src/store.rs --caller-source trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs

The output consists of libtrnm_node_init_io_hia.a, node_init_io_selfhost.hex and
node_init_io_selfhost.manifest.json, plus the actual compilation receipts and
command streams. The ordered archive members are node_init_io_step.o,
node_init_marker_encode.o and node_init_io_transport.o. The helper refuses any
reviewed executable-source or emitted-object identity mismatch. It verifies
archive members byte for byte and the one transport relocation.

Explicit source-root, tooling-root and caller-root arguments support external
candidate construction. Their captured identities remain separate. The tiny
components.json in an external candidate is isolation metadata; never replace
the repository's full component registry with it. Before ordinary integration,
regenerate the manifest against the final checkout and bind every caller/build
source required by the consumer. A manifest with minimum_caller_binding_present
false cannot qualify an ordinary caller. Even true means only that the two
minimum caller files were captured; the entire build selection and executable
qualification remain mandatory.

The helper always reports EMITTED_NOT_EXECUTED and never runs a Node. The chosen
Cargo feature and environment selector are enforced by the consumer build;
this generator does not weaken default build fences or enable services.
