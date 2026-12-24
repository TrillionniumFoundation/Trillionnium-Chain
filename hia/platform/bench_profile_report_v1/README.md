# Explicit ordinary Bench profile report candidate v1

This development-only selector reuses the existing HIA `profile.hepta` and
`report.hepta` native programs; no report algorithm is copied or added in HIA.
Build feature `trnm-bench/hia-profile-report-native` implies the epoch-text
feature and is restricted to x86_64-unknown-linux-gnu. The ordinary Rust report
owner must explicitly set
`TRNM_BENCH_PROFILE_EPOCH_TEXT_PROFILE=selfhost-linux-x64-report-v1`.
No selector, explicit `rust-v1`, and the earlier epoch-only selector retain
their existing behavior. No Node feature forwards this diagnostic profile.

The original main supplies the actual typed workload, original scheduler
profile, existing adaptive decision, two canonical digests, original clock
and elapsed values. The existing native profile derives the 51 words. After
Rust completes its existing directory creation, canonicalization and path
metadata handling, the existing native renderer receives BRPT0001 state 2
and only the displayed path and basename as UTF-8, at most 16,384 bytes in
total. The native program receives no descriptor, filesystem capability,
path ownership, clock or process authority.

The selected caller requires positive successful native streams, exact original
stdout bytes (including all actual clock values), zero business exit and
stderr, unchanged borrowed input and guard tails, exact candidate prefix,
canonical exact original line and byte counters, and unchanged output after
the complete streams. A failure refuses the selected candidate without a
Rust fallback. Rust performs the same write and final canonicalization;
the native result never claims a successful OS write. Original scheduling,
stdout formatting and all default report behavior remain Rust. The original
fixed-point block is retained exactly and its historical witness and earlier
epoch successor are preserved; a separate current source rebinding checks
the same original arithmetic and real native backends.

This retains original Rust observation work for byte-equivalence admission,
adds native allocations and a second rendering, and does not claim an
improved performance budget, fully native Bench, service qualification,
or production selection. The explicit probe has a bounded displayed-text
input and exact derived/profile/report buffer capacities; its cost is
separately measured using the same release executable and public cases.
