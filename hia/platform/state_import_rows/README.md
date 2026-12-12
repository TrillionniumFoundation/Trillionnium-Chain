# Native private ownership of complete migration rows

This owner captures complete source or target rows in a private Linux process,
validates each original row and the strict (namespace, key) order, and retains
the bytes until the last immutable clone is released. All row copying, owner
lookup, reference counts, validation, SHA-256 contexts, Merkle construction,
commitments, release and erasure execute as HIA native code.

A source builder fixes its expected count and Merkle root at creation. Sealing
requires the exact count and a Merkle root computed from every retained,
checksum-validated row. Sealing consumes the builder handle and issues a new
immutable handle. A target builder computes the complete original target rows
digest from its actual retained rows; it does not accept that digest as input.

## Authority boundary

These handles prove private ownership and checked content. They do not represent
VerifiedExportV0, VerifiedSourceCheckpointContextV0, source consensus finality or
an application state root. Source begin accepts a root commitment as data; that
commitment has no independent trust authority here. There is no operation that
imports a caller success boolean, claimed verification result or fixture label.

The active original crate exposes SourceFinalityVerifierV0,
SourceCheckpointContextVerifierV0 and TargetRootBuilderV0 injection boundaries.
Only its test fixtures supply concrete implementations in the current retained
tree. The private native rowset is a required primitive for those later owners;
it does not replace their missing trust and schema mapping contracts. Historical
PoCO finality packages explicitly retired by the portability inventory are not
restored or promoted to the current protocol.

The source row Merkle root is not the canonical M06 application root. No arbitrary
TargetRow namespace/key/value-to-State mapping is invented here.

## Native representation and lifetime

The sealed ELF reuses the execution_state mechanical Linux adapter and private
allocator. Its arena grows using actual mremap; all references are offsets that
survive relocation. No heap pointer, group pointer, hash context or frontier can
be supplied by the production pipe caller. Non-wrapping process-scoped serials
identify live owners. They must remain coupled to their original process
endpoint; they are not authentication tokens between callers or processes.

Each builder owns a private group with complete linked rows, two streaming SHA
contexts and a 32-level Merkle frontier. Immutable clones share the group by a
native reference count. Append only accepts builder kinds; sealed handles cannot
mutate rows. A successful seal changes the serial, so the consumed builder
cannot be reused. A failed append or seal preserves the retained rowset.

Dropping the last owner zeroes and frees all row allocations and private group
state. Orderly close checks allocator invariants, releases every owner, clears
the control header and verifies the entire allocated arena is zero before the
adapter exits successfully. Abnormal process termination is not a claim of
forensic erasure.

The reused ELF adapter has two native image slots. The exact canonical root
image occupies the second slot for mechanical compatibility. This owner never
returns dispatch 5, so callers cannot invoke that slot and no application root
result is claimed.

## Full row and stream boundaries

The original limits are preserved: namespace 1–128 bytes, key 1–65,536 bytes,
value 0–16,777,216 bytes, and at most 100,000,000 rows. Source rowsets must be
nonempty; target rowsets may be empty. The seven original authority namespace
prefixes are rejected, with the original distinction between InvalidTargetRow
and ForbiddenAuthorityState. Source checksum validation precedes the source
authority-prefix check. Tuple order is unsigned byte lexicographic order.

The row hash uses the original length-prefixed export-row domain. The ordered
rows and target rows commitments use their distinct original raw domain bytes
followed by all canonical row digests. Full streaming SHA entry points avoid the
smaller whole-message fold workspace ceilings.

Each appended leaf is folded into the frontier using the occupied low bits of
the prior count. Finalization starts at the lowest occupied level, duplicates
the right subtree as needed, and merges each higher left subtree. This preserves
the original duplicate-last rule for arbitrary odd and even row counts. Empty
target rowsets use the original empty-root domain.

The numeric row bound does not promise enough physical memory for every
theoretically valid rowset. Actual kernel allocation failures terminate without
publishing success; they are distinct from an original semantic limit.

## ABI and qualification

[abi.json](abi.json) specifies the exact command fields, owner kinds, errors and
private dispatch values. Frames use the existing bounded native transport.
Rows are appended individually and complete immutable rows can be retrieved
individually; there is no fixed eight-row or one-megabyte rowset profile.

Run with the pinned compiler/toolchain environment:

    PYTHONDONTWRITEBYTECODE=1 python -m hia.platform.state_import_rows.qualify \
      --output /absolute/new/output-directory

The qualifier compiles an exact captured copy of the complete original M13
source with the visible Rust adapter appended. It invokes the original row
validators, strict target row checker, canonical row digest, Merkle root and
private target rows digest. No accepting finality fixture or verified export
constructor is used. The ordered digest is composed from actual original leaves
with the original domain. Source and target errors retain their original
validation order.

The declared suite covers odd/even Merkle boundaries, all seven reserved
prefixes, duplicate and descending tuples, checksum precedence, full maximum
namespace/key/value bytes, maximum value plus one, immutable clone/consume/drop,
full row recovery after caller input destruction, and an interleaved complete
source/target stream beyond prior bounded kernels. It checks actual guarded
native calls, true arena relocation, native serial/sequence exhaustion and real
kernel mremap ENOMEM injection. All raw process input/output and compiler/original
build logs are retained. Source inputs and pinned compiler bytes are checked
again at completion.

Fault cleanup shares one three-second deadline across drain, termination and
reaping. If controller scheduling skips the earlier termination point, the
expired branch still signals the actual process group and performs nonblocking
polls. It records timeout and any unreaped process; it never starts a second
wait window or converts timeout into native success. A separate regression
uses a real child with an explicitly synthetic 0-to-3.1-second controller clock
jump, checks the retained timeout and actual signal delivery, and records its
own observer separately from native qualification. The natural ENOMEM control
still requires native exit 72, exact FAIL72 bytes and no cleanup signal.

A generated report is evidence only when its status is PASS and its source
fence remains unchanged. Draft code or a completed native build alone is not
original differential qualification. Finality, verified checkpoint issuance and
application root recomputation remain explicitly false in every report.
