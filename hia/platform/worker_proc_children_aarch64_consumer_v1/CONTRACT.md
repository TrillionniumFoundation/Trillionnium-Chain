# Ordinary Worker child parsing on native AArch64

This explicit consumer selects the original HIA child parser through the
architecture-neutral Rust conversion and ordinary descendant-owner call site.
Activation requires Cargo feature worker-proc-children-candidate and
TRNM_WORKER_PROC_CHILDREN_PROFILE=aarch64-direct. The compiler, build script,
host and target must all be native Linux AArch64, little endian, 64 bit.
No default configuration is activated.

## Source and product contract

The producer and Rust loader use the same ordered, literal 54-source list.
Every current source must match its real Git HEAD blob, non-executable Git
class and physical mode 0644. The two original Rust bindings and original x64
loader keep their exact bytes. The original task scan, whole-scan retries,
deadline handling, pidfd ownership and Rust error conversion remain unchanged.
The build dispatcher adds the explicit ARM selector before the retained
x64 configure call.

The manifest is exactly 57 LF-terminated lines: version header, locked direct
backend identity, complete archive identity, and the 54 current source rows.
The archive is 65,424 bytes with SHA-256
b9a2f583fb32d8871c8244b2ccd61fda0cd7a4a890f86958058432af76e71720.
It contains exactly child-arm.o and child-abi.o with their complete qualified
ELF identities. The direct HIA object retains its borrowed-buffer ABI and all
16 functions; the AAPCS64 adapter implements the existing public u32 status ABI.

The producer build(root, head, compiler, output) first executes the committed
r6 producer and all six original C/Rust callable methods in a fresh external
directory. It verifies the ABI, two large live-span cases and four complete
ELF negative controls before writing the manifest and hex candidate. It never
installs into a source checkout. Commit the reviewed two outputs before calling
verify_existing(root, head) or the ordinary qualifier. Readback does not claim
to have repeated native execution.

## Ordinary execution

The qualifier run(root, head, compiler, output, target=...) runs on actual ARM.
It admits its own committed code and both committed products, records every
materialized tracked source and the complete Git view, and runs the original
preflight. The original Rust/Cargo 1.95.0 identities, compiler driver and complete
locked anyhow archive/source verification remain required.

It executes all-targets Worker tests and strict Clippy for both default and
explicit child-selected configurations. The 16 original child-selection tests
must actually pass in both configurations; the two original Rust error-conversion
tests must also pass when selected. Cargo JSON must identify the actual Worker
binary, its build script and the verified anyhow implementation.

The actual Cargo image and any legitimate Cargo hardlink peer are both bound.
An independent full-byte copy is used for the unchanged single-link ELF reader.
Default Worker must lack both child native symbols. Selected Worker must bind
the full 61,484-byte direct text, all 47 CALL26 relocations, all 16 functions and
the complete 76-byte adapter, including its actual call into the borrowed HIA
entry. The qualifier executes the real selected Cargo build script against
source/archive/path and host/target/endian/width refusal fixtures. It also runs
the retained profile refusal cases and the explicit ARM selection refusals.

The retained x64 qualifier and its original 44-command domain remain unchanged.
They are not reported as reexecuted on ARM. This qualification covers the child
selection only; it does not claim other native feature compositions, compiler
self hosting, default activation, the old ARM nine-carrier implementation, or
whole-chain completion.

## Commands

Use a clean actual source checkout and external output directories.

    python3 -I -B -S hia/platform/worker_proc_children_aarch64_consumer_v1/publish.py \
      --root "$CHAIN_ROOT" --head "$CHAIN_HEAD" \
      --compiler "$HEPTA_ROOT" --output "$PUBLICATION_OUTPUT"

After the two reviewed products are normally committed:

    python3 -I -B -S hia/platform/worker_proc_children_aarch64_consumer_v1/qualify.py \
      --root "$CHAIN_ROOT" --head "$CHAIN_HEAD" \
      --compiler "$HEPTA_ROOT" --output "$QUALIFICATION_OUTPUT" \
      --target "$CARGO_TARGET_OUTPUT"

The 24 source controls use genuine isolated Git fixture commits, the exact
retained archive and real filesystem mutations. External fixture inputs are
explicit test-only arguments through environment variables. They cannot make
an uncommitted in-tree production source qualify. Production entry points do
not read those test variables.
