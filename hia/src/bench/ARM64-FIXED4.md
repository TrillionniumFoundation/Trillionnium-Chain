# ARM64 finite fixed-four diagnostic

The read-only [ARM64 hosted job](../../../.github/workflows/hia-arm64-bench-fixed4.yml)
targets only the finite `{:.4}` formatter used in the retained Rust Bench report.
It composes the unchanged HIA formatter and dependencies, verifies the exact
Core, and uses the pinned public Hepta stock LLVM AArch64 object route. It uses
no direct/self-host backend and exposes no foreign borrowed buffers. The scalar
test carrier allocates and checks its own HIA buffers; the Rust driver only
sends scalar words and transports returned bytes.

The Rust oracle compiles the existing environment observer's formatting arm
byte-for-byte using Rust 1.95.0. Both observer and actual Bench report call site
are source pinned. On the native Linux ARM64 runner the gate executes this
oracle and the separately linked HIA driver, comparing **144** signed finite
values, including ties with adjacent representable values, subnormals, negative
zero and both signs of maximum finite binary64. It checks every output byte,
untouched output padding, immutable input and protected scratch regions.
**31** additional framed refusals check malformed lengths and magic, nonfinite
bit patterns, capacity precedence and unchanged mutable buffers.

Artifacts retain both actual executables, the AArch64 ELF object, raw input/
output streams, driver/oracle source and a receipt bound to the exact head,
tree, GitHub run and attempt. The report distinguishes the stock compiler's
object receipt from the independently executed oracle and candidate. For
downloaded evidence, pass the GitHub artifact ZIP SHA-256 and exact commit/tree/
run/attempt to `scripts/ci/hia_arm64_bench_fixed4.py verify-archive`.

Local tests can verify source, stock Core and ARM64 LLVM IR without an ARM64
runner. Neither those tests nor an x86-64 run establish hosted ARM64 execution;
that result must come from the matching hosted job and artifact. This is not
qualification of the Bench process, the complete report, the Chain, or production.
