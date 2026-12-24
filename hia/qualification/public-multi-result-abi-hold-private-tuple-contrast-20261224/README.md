# Public multi-result ABI HOLD, private tuple positive contrast

The exact upstream Hepta f33 source defines Core ordered multiple return
semantics but explicitly limits the reviewed native public C ABI to zero or
one scalar/unit result (HIA_SELF_HOSTING_CORE.md, v30, lines 1434–1438).
The existing selfhost tuple-result slots are private internal call mechanics,
not public aggregate field layout or external calling convention.

An independently verified generic two-result scalar `pair` explicitly
exported at the C boundary is rejected by stock Direct x86-64 and stock LLVM
x86-64/AArch64. The separately experimental single-result mixed mode also
rejects the exact two-result helper on both targets. This is the intended
fail-closed behavior; no new aggregate convention has been invented and
no source, guard, upstream branch or pinned compiler changed.

Positive contrast: the same generic internal tuple is consumed by two
separately declared, allowed single-result public scalar wrappers. Actual
stock Direct x86-64 and stock LLVM x86-64/AArch64-under-QEMU execute these
private tuple calls and agree byte-for-byte with independent Rust numerical
oracles on both those execution paths for 70,756 finite input pairs. The
public aggregate function itself is never called or emitted. The archive
contains generic synthetic source/code, exact Core documents, object and
IR observations, refusals, and complete value streams; executable and
upstream document identities are retained as hashes.

A reviewed public aggregate result representation and target-specific ABI
contract, independently validated against real cross-target caller layout,
would be required before qualifying the actual optimizer's mixed
multi-result source. This leaves the stock public multi-result/optimizer
blocker HOLD; physical ARM and production activation are not implied.
