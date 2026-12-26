# Worker shell leaf on native Linux AArch64

This profile emits the unchanged two-function `shell_program.hepta` through the
explicit Hepta `62649f3b05e84ef1309837de52958ca6df8fb923` direct AArch64 backend.
Its sole product entry is `trnm_worker_shell_leaf_hia_v1`. The existing full-path
`trnm_worker_shell_program_hia_v1` entry keeps its independent meaning.

The entry uses the reviewed actual-Rust-slice wrapper from the ARM decisions
profile. An independent bounded-reference object preserves every Core body,
non-entry wrapper and call target. Only the external byte entry's borrowed-extent
guards differ. The public entry is renamed. The original `sp_ascii_lower`
helper stays in the compiler's private Core; all allocated instructions,
the complete private function partition and CALL26 targets are checked.

The existing `TRNM_WORKER_DECISIONS_PROFILE=aarch64-direct` selector requires this
one-object archive alongside the original thirty decisions and explicit ARM clock.
It requires a native Linux AArch64 host and target and the existing decisions
feature. Each source, mode, manifest and archive is verified before staging and
again before the Cargo metadata is published. Unknown modes, missing features,
another target or stale source fail. The existing x64 `selfhost` route remains
separate. Full-path shell selection on ARM is not enabled by this component.

Native completion executes the unchanged five-test leaf Rust harness and the
two-owner co-link regression against genuine separately emitted ARM objects.
The full-path comparison object belongs only to the regression executable and
is absent from the product archive. The complete original Rust helper body and
selected caller must match the source-checked standalone fixture. This finite
component result does not qualify the whole Worker, all thirty ARM decisions,
the chain, production activation or a self-hosted ARM compiler.
