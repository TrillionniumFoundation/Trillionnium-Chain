# Native grouped-reservation qualification

The separate `hia-node-grouped-reservation-aarch64-v1.yml` workflow is a
read-only qualification of the ordinary Node grouped-reservation path. It does
not run or modify the Worker ARM9 transport capsule and does not install any
product. The workflow has only repository read permission. It runs on a push to the existing
controlled HIA task branch only when the new profile or its own qualification
files change, or by explicit manual dispatch. The old Worker ARM9 capsule paths
are outside its trigger.

## Required source state

Before dispatch, install the reviewed source increment in an independent normal
checkout and run both real source publishers on that checkout. The x86 publisher
must produce the current 24-source manifest and its unchanged machine archive.
The ARM publisher must produce the current 29-source manifest and the fixed
9,478-byte AArch64 archive. Install only their verified manifests and the actual
new ARM hex output, retaining the original x86 hex if its bytes are unchanged.
Commit that exact source using the ordinary project preflight and Git workflow.

The private development manifests include the private registry source identity.
They must not be copied into a different public source epoch. Both publishers
must observe the final target checkout; their machine identities remain fixed.
The native runner checks the original ARM producer's complete manifest encoding
against all 29 actual current source files. It does not claim to rerun either
compiler on the hardware runner.

For manual dispatch, provide the actual committed SHA and tree. Neither field
may be a future placeholder. A matching source push uses the real service SHA
and its actual Git tree, observed and retained before execution. The runner checks HEAD, tree, clean status, the complete committed
tree listing, every materialized source's Git object identity and permission
class, and complete physical source and non-object Git intervals. A shallow
checkout is sufficient for this current-source check; it is not a claim that
all historical Git objects are present.

## Actual native execution

The execution environment is Linux AArch64, little-endian LP64 with 4,096-byte
pages, at least 6 GiB RAM and 8 GiB available on the executable output filesystem
after source and toolchain preparation. The standard hosted runner is
`ubuntu-24.04-arm`. Full source checkout is retained; resource failures remain
failures rather than selecting a smaller test or source domain.

Rust is fixed to `1.95.0-aarch64-unknown-linux-gnu` with rustfmt and Clippy. The
workflow fetches the exact locked dependencies before the observation interval;
the original Cargo build and test commands then run locked and offline. It
preserves the existing four build workers and disables incremental compilation.
The controller does not impose an additional total timeout on the original
methods. The separate hosted job has a 360-minute ceiling. Original 30-second
identity/list checks and 120-second project preflights are retained.

The driver first verifies the exact machine archive and its unique exported
reservation entry plus the sole `abort` import. It compiles the unchanged ABI
client with the actual native C compiler at O0 and O2 and directly executes both
AArch64 binaries. Each execution must pass 773 arithmetic requests, nine common
buffer shapes, five original numeric wrapper cases and 18 added ARM boundary
cases: 805 actual calls per optimization level. It retains raw streams and the
actual ABI executables.

The original Node runner then compiles and executes all seven retained methods
without the feature, followed by those same seven methods and all four HIA
differential methods with `hia-node-grouped-shard-reservation-native` and
`TRNM_NODE_GROUPED_SHARD_RESERVATION_PROFILE=aarch64-direct`. Actual test inventory
and symbol inspection must show exactly one HIA entry only in the selected
binary. The complete original Rust reference method and all original Node test
bytes are pinned without rewriting their bodies.

Strict Clippy uses `-D warnings`. Formatting and all three original selection
refusals remain mandatory. Every command's exit status and complete stdout/stderr
are retained, and all materialized source and non-object Git states must remain
equal at the end, even when a command fails. The Cargo build cache and temporary
scratch are not uploaded; original command streams, both executed Node binaries and all source proofs are.

## Meaning of a result

`PASS_NATIVE_AARCH64_GROUPED_METHODS_ABI_AND_STRICT_BUILD_CHECKS` covers this
ordinary grouped-reservation path on the recorded native runner. Bind that
receipt to the real service run, job, artifact and committed source when using
it later. Local syntax checks, source-only fixtures, x64 compatibility tests,
object emission and QEMU runs cannot supply this status.

This is not whole-Node, whole-chain, final publication or production activation
qualification. It does not change the existing explicit x86 `selfhost` profile,
permit arbitrary machine imports, mask the high ABI status word, or add a Rust
fallback.
