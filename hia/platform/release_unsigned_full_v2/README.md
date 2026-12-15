# Versioned full unsigned qualification with separate source domains

The v2 entry runs the existing standalone unsigned HIA and the unchanged
original Rust verifier from three explicitly identified source domains. It
addresses the source-selection failure in the v1 gate after new, unrelated
component include entries were added. It changes no business HIA, original
component pin, original generator, original checker, test, or original error
mapping. The old v1 result remains an observation of its own actual source.

Source code for this driver is not a successful qualification. A successful
v2 result requires actual executions from a clean, committed producer, and
every final source, tool, dependency and output check must pass.

## Three real domains

| Domain | Required source and use |
| --- | --- |
| Producer | The actual clean checkout named by the exact 40-character --expected-head. The v2 driver, all old builders, the existing 205,890-byte HIA program, observers, fixture writer, and reference adapter run from this checkout. |
| HIA donor | A separate clean, genuine checkout of d7624f818394c5d365f5d610dbd125396aa3cf7d. Its whole component graph retains SHA256 ddac130097d10d3cde9a4e4ceb3b78d0d15a787595834978003aad3a5157d8cd. The original builder receives this actual path through its existing --repository argument. |
| Original Rust | The complete trillionnium and config/pon trees exported and checked by the unchanged reference builder from genuine commit 017149cc83a910426d39eda5f1e63e515c7e8e2f. It is explicitly a Git-blob-verified source export, not another Git checkout or an extracted function. |

The producer and donor retain their actual full Git tree identities, clean
worktrees, original origins, and complete active source maps under the original
source-capture policy. The three pinned compiler qualification files are inside
that policy. Other historical evidence archives stay bound by their Git tree
entries; this driver does not claim to hydrate every archived payload.

The producer's whole Rust subtree must equal the original subtree, including
every original crate source and test. The current config/pon tree and the
original config tree are identified separately.

## Component graph relation

The contract reads JSON with duplicate-key and non-finite-number rejection.
It compares old top-level values and old include mappings using canonical
bytes that retain JSON scalar types. All old mappings must remain unchanged.
Only additional include keys are admitted; their exact mappings, entry files
and dependencies are recorded from the real producer.

The unchanged producer hia.tools.toolchain.checked_source parser admits the
original unsigned entry and every added include closure. Its real canonical
path, symlink, explicit-function, cycle, owned-function and Core checks apply.
Every consumed file must equal the producer's previously captured Git-bound
bytes. This admission is repeated at the end. It is source/Core admission,
not native execution qualification for the added components.

All thirteen HIA body inputs in the original fourteen-input unsigned binding
must remain identical in both checkouts. The fourteenth input is the distinct,
fully pinned donor component graph. The old source binding remains unchanged,
as does the existing 79-function standalone HIA program. Selected legacy
builders, observers, fixtures and source/tool/dependency gates must retain
their exact genuine donor blobs and modes.

The original generator runs with --hia-root DONOR/hia --output PRODUCER
--check. Each original native builder runs from the producer with
--repository DONOR. This uses the builder's existing interface: its actual
HIA program and generator still come from the producer. No ROOT, module
path, component manifest, return code, acceptance flag or source pin is
overridden.

## Actual executions required for PASS

The [driver](../../../scripts/ci/hia_release_unsigned_full_v2.py) requires:

1. Original preflight on both source checkouts; exact pinned tools; the full
   original locked archive roster and every resolved dependency's actual
   cached source checked by the unchanged original registry verifier.
2. The original generator check and actual Direct and Selfhost builds of the
   same HIA program. The original native report checks are reused.
3. A fresh complete original crate build and original refusing-signature
   reference adapter linked by the unchanged reference builder.
4. A Cargo-emitted original unit-test executable from that same source export,
   with no test-source edits, no feature additions and no test filter. Its
   complete --list roster, binary identity, actual full run, zero ignored or
   filtered tests, and the original zero-doctest run are retained separately
   from the reference build.
5. The unchanged twelve-case full normal differential: twelve Selfhost
   invocations and five Direct invocations, checked by the original checker.
   Seven large normal values remain outside the retained Direct 1 MiB
   borrowed-buffer limit and are explicitly not run on Direct.

The original native-build, original-reference and differential outer budgets
remain 180, 900 and 3,600 seconds respectively. The new complete original test
steps use separate retained 300-second budgets, with a 30-second roster read.
The original nested compiler, link and normal-case budgets are unchanged.

The reference builder's own crate_test_suite_executed: false is preserved:
that builder only built its reference. The new original-crate-suite receipt
records the distinct actual test execution. The final v2 result promotes
neither a build nor a list-only invocation into a successful test run.

## Invocation and evidence

Run the committed producer's driver. The donor must already be a genuine
independent clean checkout with the original active source policy materialized;
a copied or reconstructed component file is insufficient.

The existing original common CI preparation receipt can be supplied:

    python -B scripts/ci/hia_release_unsigned_full_v2.py \
      --root /absolute/producer --expected-head EXACT_PRODUCER_COMMIT \
      --donor /absolute/genuine-d762-checkout \
      --inputs-json /absolute/original-ci-inputs/inputs.json \
      --output /absolute/fresh-v2-evidence

For an already prepared exact toolchain and offline official Cargo cache,
select the real files explicitly instead of supplying a preparation receipt:

    python -B scripts/ci/hia_release_unsigned_full_v2.py \
      --root /absolute/producer --expected-head EXACT_PRODUCER_COMMIT \
      --donor /absolute/genuine-d762-checkout \
      --hepta /absolute/pinned-Hepta --compiler /absolute/exact/E3.elf \
      --rustc /absolute/rust-1.95.0/bin/rustc \
      --cargo-home /absolute/original-offline-cargo-cache \
      --output /absolute/fresh-v2-evidence

Explicit-tool mode checks the real Rust/compiler identities, complete pinned
Hepta source, original Cargo context, locked archives and actual dependency
sources. It does not claim that this driver rebuilt the compiler or ran the
full upstream cold qualification. Native build outputs and the original Rust
reference/test outputs are fresh in both modes.

The output contains distinct producer/donor snapshots, original source export
and inventory, graph-relation and original-parser receipts, tool and registry
snapshots, native objects/libraries, original Cargo artifact and test roster,
all command stdout/stderr, normal differential receipts, and failures. Preserve
the entire directory on every outcome. All before/after intervals must close
before the final status becomes PASS. Any missing execution, skipped test,
source drift, failed command or failed final check leaves FAIL.

This is an unsigned V0 qualification. The original signature callback refuses
approval after exposing the original projection. Full original default crate
tests do not establish complete HIA invalid-input parity, optional-feature
parity, same-call PQ authority, durable release ownership, Node integration,
service limits, other targets, package retirement or production activation.
Those remain separate gates.
