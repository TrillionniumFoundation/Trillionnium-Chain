# Ordinary GroupingProfile on Linux AArch64

This is an explicit successor. The x86_64 executor_profile_native_v1 producer, publisher, loader, ordinary qualifier and tests remain unchanged.

## Source and ABI

The original five HIA files, include selections and 48-function composed Core remain exact. The compiler is genuine clean Hepta commit 62649f3b05e84ef1309837de52958ca6df8fb923, tree 189b18b3532ac745743e4deed2d560ec10250f27. Shared direct_target.py and compiler sources are not patched.

The producer first retains the original one-MiB borrowed-entry object, receipt and Core. Profile-specific borrowed_extents.py replaces only f0's external wrapper with actual synchronous Rust slice lengths. All Core instructions, other wrapper bytes, symbols and relocation targets are compared with that independent reference. The new entry checks isize::MAX representation, nonempty null pointers, unsigned address wrap and overlapping mutable ranges. Numeric guards do not prove allocation provenance or liveness; callers must supply valid live allocations with exclusive mutable loans.

Original input160, output24, scratch2048, statuses1..6, metric-local overflow, rejection and tail guarantees remain. ABI guard failures are 0x80000001..0x80000004. There is no one-MiB business limit. Forty actual-slice checks, retaining the original eleven and adding both alias directions, each address-wrap direction, empty/null spans and numeric isize::MAX boundaries, cover one MiB minus one, one MiB, one MiB plus one and numeric/alias rejections. Numeric invalid-address cases must refuse before any load; they do not claim allocation of isize::MAX bytes.

Only f0's public name changes. Other scalar wrappers become local; all instructions and relocation semantics remain bound. abort and memset are explicit. The loaded-image checker reconstructs every CALL26 to the exact internal function or observed runtime target, then compares complete RX text and every object-relative function. PIE, RELRO, BIND_NOW and NX stack are required.

## Native qualification

From a genuine normal source commit, using actual ARM Rust and the fixed compiler:

    python3 -B -m hia.platform.executor_profile_aarch64_v1.qualify --output FRESH_QUALIFICATION --compiler /opt/trnm/hepta-62649
    python3 -B -m hia.platform.executor_profile_aarch64_v1.freeze_image --qualification FRESH_QUALIFICATION/result.json --output FRESH_TWO_SOURCE_CANDIDATE --compiler /opt/trnm/hepta-62649 --rustfmt ACTUAL_RUSTFMT

The initial image identity is explicitly UNFROZEN. After the complete genuine ARM qualification, freeze_image independently rechecks all six consumer images and the forty-case image, the emitter/reference proof and actual source interval. It reconstructs the exact ordered command contract from the retained corpus, four Rust configurations, six consumer compilation routes, complete Cargo dependency output and actual ELF import routes. Empty or partial lists, duplicate or substituted commands, changed working directories/budgets, omitted input streams and foreign command directories are refused. The original Commands implementation remains exact; a new audit subclass separately records the actual PATH-resolved executable bytes and physical interval plus an explicit non-secret execution environment. The freezer also re-reads all original/consumer results, the complete observation archive and seven native build-command streams. It writes only two external source candidates: image_identity.py and the loader's four exact image constants. Normal source commit and fresh native qualification are required before publication:

    python3 -B -m hia.platform.executor_profile_aarch64_v1.publish --output FRESH_PUBLICATION --compiler /opt/trnm/hepta-62649

Production is external by default. Explicit --install uses the retained descriptor-owned transaction/rollback. Publication requires all four original Rust configurations, all50 methods and deterministic corpus, six real C/C++/Rust consumers, eight source/archive methods, three typed Rust tests and forty actual-slice controls. Retained commands keep their original120/240/600/900 second budgets.

The actual Rust oracle is genuine commit a20a6c24e4e5ae888892f2923f74974f0356a587. All logarithm/binary64 results compare bit for bit on ARM. Four typed entropy regression expectations come from this same actual ARM Rust execution. No x64 libm observation is promoted to ARM evidence.

Three new products are executor_profile_aarch64_slices.hex, executor_profile_aarch64_slices.manifest and executor_profile_aarch64_slices_binding.rs under the executor native directory. Source rosters exclude these products. Both the Python reader and Rust loader require source-owned qualified image pins, so mutually consistent replacements of all three generated files still refuse. Generated bindings explicitly retain ordinary and Schedule qualification as false. Source/data controls and object emission alone do not publish them.

## Ordinary feature and scope

Select feature hia-profile-aarch64 and TRNM_EXECUTOR_PROFILE_AARCH64=aarch64-direct-slices on native Linux AArch64 with matching HOST/TARGET. Old hia-profile-native remains separate and mutually exclusive. Cargo.toml/build.rs/lib.rs changes are finite routes. profile_aarch64_native.rs retains all50 method bodies and the original overflow boundary.

    TRNM_EXECUTOR_PROFILE_AARCH64=aarch64-direct-slices cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-executor --lib --features hia-profile-aarch64
    python3 -B -m hia.platform.executor_profile_aarch64_v1.qualify_ordinary --output FRESH_EXTERNAL

New ordinary qualification is explicitly Profile-only: four original optimization/debug-assertion/overflow settings, complete real-original comparisons, library/test ELF checks, default and selected tests, strict selected/default Clippy, publication/source controls and three selection refusals.

AArch64 Schedule co-selection is OPEN. The old x64 Profile+Schedule qualifier and complete scheduler-image obligations remain unchanged and unclaimed. Whole-chain qualification, deployment activation and unrelated carriers are outside this result.

## Evidence

An external candidate is not a committed admission. Production must run in a genuine checkout after its source commit and original preflight. common.snapshot binds the complete literal source list to actual Git blobs/modes/HEAD/index/physical intervals. No historical module receives fake ROOT/__file__. Retained x64 source serves exact AST/text provenance; no old native gate executes under a substituted root.
