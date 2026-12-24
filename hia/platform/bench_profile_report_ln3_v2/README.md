# Standalone BPRO ln(3) replay static alternate
The original v1 builder, archive, profile source, active Rust build script and
default/selected consumer remain unchanged. This independent alternate emits
the exact qualified deterministic ln(3) scratch-footprint replay profile
member and the unchanged v1 stateless report member. The two members and
archive are independently pinned and reemitted with the existing compiler.
No Rust owner or Cargo feature selects this alternate; it is retained for
bounded pure numerical qualification only.

The separate matched BPRO stage improves its median and p95/p99 versus the
original native BPRO stage. A complete ordinary selected report comparison
did not demonstrate material improvement and observed tail regression, so
the active R3 report remains selected. No full report performance, default
activation, original retirement or production claim.
