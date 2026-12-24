# Node initialization marker intake validation

Scope: only the existing ordinary Node initialization marker intake gate.
This candidate does not authorize any new Node target, research target, service,
cryptographic construction, or account operation. It is not whole-Node closure.

## Exact parent and existing behavior

The source baseline is the frozen fifteenth store:
397038 bytes, SHA256
e329bb588b7b95c162fa58b501d2321ec96afa56647fcc6997ed6b61ca9d86a0.
The boundary library parent is 2939 bytes,
4cb5fd527fe309202a3800fbd69b4b009ecc1ad888a92920b069d7f5fa269da6.

The actual startup path computes the original expected marker, observes intent,
and, if intent is present, calls read_initialization_marker. That function opens
with read access and O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC, obtains metadata from
that live fd, requires a regular file with link count exactly one, and reads at
most expected_len + 1 bytes. The caller then requires exact byte equality with
the expected canonical bytes before creating the in-memory schema connection.
The existing marker contains three opaque 32-byte values represented by the
unchanged fourteenth canonical encoder; the normal length is 234 bytes and the
actual read limit is 235 bytes.

There is no JSON parser or equivalent-object acceptance at this gate. Empty,
truncated, different, trailing newline, NUL excess, oversized sparse-file prefix,
and valid JSON with different raw layout all retain the original
INITIALIZATION_CONTEXT result. A nonregular or multiple-link fd retains
NAMESPACE. Open and metadata errors precede the metadata verdict; read errors
precede any context comparison. The descriptor is closed immediately after the bounded read and before the
complete context comparison or outer Node conversion of any read error. Path checks, initial namespace
checks, lock acquisition, marker creation, all four existing cuts, SQLite,
cleanup and its directory synchronization remain at their original locations.

## HIA ownership and safe host transport

The single new entry owns the complete two-stage policy state:
metadata facts -> Namespace or Read(limit), then retained bytes -> Accept or
ContextMismatch. The Rust bridge follows the returned Read request using the
already selected fourteenth read_prefix function. It never recomputes the
regular-file predicate, single-link predicate, or byte-equality decision.
It checks frame geometry, unchanged spans, legal result shapes, and returned
read-limit integrity. There is no fallback.

Node continues to open the path and obtain the real fd metadata using its
unchanged safe API. The prepare function borrows that File only for phase 0
and the returned read request; it does not close, seek, reopen, or inspect its
pathname. It returns a privately constructed, consuming MarkerRead state whose
lifetime is tied only to expected bytes, never to the File. Node retains the
prepare Result, explicitly drops its File, and only then uses result?.finish()?
to enter phase 1. Namespace has no read or phase 1; read errors are converted
only after this same explicit drop. The close-before-context order matches the
original helper and caller, including complete large-field comparisons. The previous read helper remains byte-exact as the
default/test oracle; all original tests remain unchanged. The selected ordinary
caller uses the new complete gate.

## NMV1 byte grammar

Linux x86_64, 64-bit usize. Public symbol:
trnm_node_init_marker_validate_hia_v1.
The HIA f0 uses three disjoint spans (readbuf, mutbuf, mutbuf). Its full native
return envelope is checked: low 32 bits are the Core result and the upper
32 bits must be zero.

The 40-byte little-endian header is:

| Offset | Width | Field |
| --- | --- | --- |
| 0 | 4 | ASCII NMV1 |
| 4 | 1 | phase: 0 metadata/plan, 1 retained/context |
| 5 | 3 | zero reserved bytes |
| 8 | 8 | full Linux mode, required to fit u32 |
| 16 | 8 | link count, full u64 |
| 24 | 8 | expected byte length |
| 32 | 8 | retained byte length |

Phase 0 is exactly 40 bytes, retained length is zero, and expected length must
allow addition of one in u64. It has no payload and no expected-byte allocation.
Phase 1 appends the exact expected bytes then exact retained bytes. Both lengths
must fit the complete input extent with no trailing byte or overflow. Retained
length cannot exceed expected length + 1, the previously requested limit.
No UTF-8, JSON, character, 1 MiB, 64 MiB or business-length rule is added.
The expected and retained spans may contain any byte, including NUL.

For a well-formed frame, mode bits S_IFMT == S_IFREG and link count == 1
authorize the read/context state. Every other file kind and link count returns
the Namespace action. Other mode/permission bits do not change that decision.
Phase 0 then requests exactly expected length + 1. Phase 1 compares length
and every byte exactly, with an empty pair allowed at the generic ABI level.

## Output and refusal

Successful Core return is 0 and writes exactly 16 bytes:
LEu64 action at 0, LEu64 read limit at 8.

| Action | Meaning | Allowed phase | Limit |
| --- | --- | --- | --- |
| 0 | Accept | 1 | 0 |
| 1 | Namespace | 0 or 1 | 0 |
| 2 | ContextMismatch | 1 | 0 |
| 3 | Read | 0 | expected length + 1 |

Malformed framing returns 0xffffffff. A valid frame with output shorter than
16 bytes returns 0xfffffffe. Framing and policy are fully determined before the
capacity check; no refusal writes output. Input and all scratch bytes remain
unchanged in every outcome. Successful output suffix remains unchanged.
Zero output capacity cannot yield success because this entry publishes a plan.
No native I/O occurs in this pure entry; I/O occurs only when the typed bridge
executes the returned Read plan. Read failure retains ordinary partial bytes
and offset effects and never invokes phase 1.

Safe Rust maps a valid Namespace/ContextMismatch to a distinct enum. Node maps
that enum to the exact old NAMESPACE / INITIALIZATION_CONTEXT errors. Invalid
Core/envelope values, output shape, or changed guard/input/scratch spans yield
an InvalidData transport error and never authorize startup. Allocation failures
in framing are ordinary errors; resource-exhaustion allocation timing is not
claimed identical to the original std Vec comparison. The production expected
marker remains the original fixed 234-byte value. The generic borrowed API
keeps checked usize geometry and does not introduce that production size as a cap.

## Required bounded verification

The existing four active init_marker_tests plus their one bounded child and
the one original native_node initialization/process-cut integration test remain
the only Node qualification targets. No whole Node, all-targets, all-features,
research example, or mathematical research target is added.

Before integration, the standalone typed/native checks must establish:
exact original fd-kind/link results; strict framing/short-output atomic refusal;
all header/reserved/mode/phase/length boundaries; zero/maximum arithmetic as
arithmetic, not enormous allocations; empty/equal/last-byte/length mismatches;
non-UTF8 and control bytes; complete 17 MiB field execution under Selfhost;
no read on Namespace; original read error before ContextMismatch; shared file
offset and borrowed File ownership; an actual native-entry observer establishing
phase 0 while the fd is open, no context call inside prepare, and phase 1 only
after the original File is closed; no phase 1 on Namespace or read failure;
a selected-helper source guard on prepare -> drop(file) -> finish;
actual read limit including the excess byte; and exact mapping of original canonical/truncated/trailing/oversized
fixtures. No previously emitted or linked object is called qualified until
its actual execution and full source/object/ELF identities are recorded.

The whole store/library inverse removes only the declared selected helper,
restores two cfg attributes and the exact 190-byte context caller, and removes
the one new boundary module declaration. It must recover the entire fixed
fifteenth parents above. The original 17567-byte captured test region and
all unrelated parent bytes remain identical. Any current-region mutation,
missing region, duplicate region, wrong parent, or replacement of the original
default/test body is refused. Historical fourteenth/fifteenth objects and
evidence remain unchanged.

## Revision evidence boundary

Candidate r2 corrects the fd close order found after the r1 standalone run.
Candidate r1, its 35 actual Rust tests, and freeze-r1 remain historical evidence;
they do not establish the corrected close-before-context behavior. The HIA
source and both emitted objects are unchanged. New bounded validation recompiles
the actual changed bridge and harness against those same pinned HIA objects and
the original retained initialization reader. This revision remains prepared for
formal integration against the accepted fifteenth parent; it is not a Node or
repository-wide qualification.
