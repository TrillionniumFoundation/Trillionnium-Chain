# NDS1 Linux AArch64 borrowed Rust-slice profile

The explicit profile is `trnm.node-directory-sync.direct-aarch64-borrowed-rust-slices.v1`. It builds the unchanged NDS1 HIA program with the separately pinned direct compiler, retains its original bounded `f0` wrapper, and links a Chain-owned borrowed-slice adapter to the fixed verified Core entry. This is separate from `hepta.hia.program.direct-linux-aarch64-borrowed-bytes-main-reference.v1` and its 1 MiB public wrapper. The existing direct-target API, lock, x86-64 selfhost builder and HIA source are unchanged.

## Borrowed ABI

The internal synchronous step ABI takes six AAPCS64 integer words: input pointer/length, output pointer/length, and state pointer/length. Its result packs ABI status in the upper 32 bits and the unchanged Core u32 result in the lower 32 bits. Status 1 rejects a length above `isize::MAX`; 2 rejects a nonempty null range; 3 rejects unsigned pointer-plus-length wrap; 4 rejects overlap between either mutable range and another nonempty range. Each range is checked in input/output/state order, followed by input/output, input/state and output/state overlap checks.

A zero length is an empty range. Its pointer may be null or nonnull; it does not cause a null, address-wrap or overlap rejection. All empty and short inputs reach the original Core validation in its original order, including the existing empty-path business result. These numeric checks establish address geometry only. The caller must supply live, correctly sized Rust shared/mutable borrows, valid for the entire synchronous call; they do not authenticate arbitrary native pointers. No borrowed pointer or owner escapes.

The fixed Core ABI takes x0 pointing to the six-word array and x1 pointing to one u64 result slot. The retained Core entry is `__hia_aarch64_fn_0` in the reviewed object; the independently verified source/receipt/Core/object and wrapper CALL26 bind its identity. A standard objcopy operation gives it the component-specific hidden global name `trnm_node_directory_sync_core_aarch64_v1`, and localizes the retained original `f0` and `nc_errno` symbols. All allocated machine code remains byte-identical. Every symbol and relocation association is checked, including symbol-table reordering and the explicit GNU SHF_INFO_LINK normalization. The raw original object remains separately retained and tested.

## System-call transport

The public entry remains `trnm_node_directory_sync_hia_v1(frame, length)`. The Linux AArch64 assembly implements the existing action loop. Semantic protocol actions 257/74/3 map exactly to openat/fsync/close system calls 56/82/57. Input-relative pointer words are bounds-checked before translation. The raw kernel return word is stored unchanged for the next HIA step. HIA retains frame/path validation, EINTR decisions, primary-error priority, close ordering and descriptor lifetime. The transport adds no syscall, path cap or error-policy decision.

## Qualification and integration

The standalone target archive contains the adapted original Core object, borrowed ABI adapter, and syscall transport. Its manifest names this independent profile and preserves all original direct compiler claims without relabelling the new adapter as compiler-emitted code. Building or archiving does not claim target execution.

The original bounded f0 vectors and four ABI guards remain separately exercised. The new adapter must also pass the original wide vectors, the unchanged 17 MiB + 257 path assertions, empty-range combinations and its complete numeric rejection cases. Actual public transport execution is checked against the original 128 path/status/trace oracle, with the original Rust boundary tests and full RX/CALL26 linkage proof. Native Linux AArch64 execution and compiler/linker dependencies are recorded explicitly.

This component profile does not claim complete Node qualification, whole-chain qualification or activation of unrelated native archives. Existing selfhost and Cargo selection paths remain unchanged. Research targets are empty.

## Standalone build entry

The explicit producer is `hia/platform/node_directory_sync_v1/aarch64_static_build.py`.
Its `emit` operation uses the unchanged locked direct-target API on the source
host. Its `finish` operation requires native Linux AArch64 and creates the three
object archive plus three source-bound metadata files in a fresh external output.
Both operations require the repository root and the exact platform source directory.
The separate `rust_aarch64.rs` exposes the original `sync(&Path)` API and preserves
every original Rust function; only its architecture guard changes. A native client
can compile that module and link the explicit archive. This does not activate the
existing all-Node Cargo profile or claim qualification of its other components.
