# Bench report epoch text development selector v1

The existing ordinary Rust report owner supplies its captured public u64 epoch.
With the explicit `trnm-bench/hia-profile-epoch-text-native` build feature,
qualified only on x86_64-unknown-linux-gnu, and
`TRNM_BENCH_PROFILE_EPOCH_TEXT_PROFILE=selfhost-linux-x64-v1`, the original owner
uses the existing HIA BTXT0001 operation zero decimal as the report basename
component. The default absence of the selector and explicit `rust-v1` preserve
original Rust formatting. An unknown/unavailable profile and a rejected native
reply cannot fall back to Rust. No runtime profile selection occurs without
ordinary profile persistence.

The caller requires status zero, positive one-to-twenty digit ASCII canonical
decimal, exact u64 roundtrip, unchanged input, complete untouched scratch,
and all output/guard tails. Only the public scalar enters HIA; the original
Rust directory creation, join, canonicalization, line and byte fixed-point,
write, error reporting and clock remain Rust. No production or physical
service-budget qualification follows. The stateless report fixture is still
historical, while its exact arithmetic is separately retested against the
current source binding. The selected static build fails closed on all other
target triples and pins all listed source/archive bytes.
