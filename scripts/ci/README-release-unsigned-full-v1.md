# Complete original Rust / unsigned HIA CI

`hia_release_unsigned_full_v1.py` runs the existing full-count unsigned release
comparison in a separate Linux x86-64 CI job. It uses the same exact input
preparation as the Worker job. The two jobs own separate working directories and
evidence; neither job supplies a successful result to the other.

The candidate is the 79-function HIA source with SHA256
`69c05ac16f4cd3708f392d4815bb4ca1f71e00f8953a9e2bb745c69db0a566b2`.
This orchestration does not change its generator, builder, original-crate
reference, fixtures, differential runner, or compiler/dependency admission.

## Two explicit source domains

The triggering commit supplied as `--expected-head` identifies the actual clean
candidate checkout. Common preparation captures its complete declared active
source set, genuine Git tree, modes and single-link files. HIA is built from that
checkout with the pinned `f33d8da316de8fdf27b504371f1a5310997ff548` Hepta checkout
and the actual 673903-byte native compiler with SHA256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.

The Rust oracle uses the genuine historical commit
`017149cc83a910426d39eda5f1e63e515c7e8e2f`. The unchanged `run_reference.py`
exports that commit's complete `trillionnium` and `config/pon` trees and checks
every exported file against its Git object and mode. The CI driver separately
requires the current producer's entire `trillionnium` tree to equal that
baseline. Both commits and both configuration trees are recorded. A newer
configuration plan pin is never relabelled as the original configuration.

Preparation must materialize the historical objects required by this export,
including the old `config/pon` blobs. A shallow current-head checkout or a
historical tree listing without its blobs is insufficient. The original export
disables lazy fetching; missing inputs fail the job.

## Invocation

Use the ordinary Ubuntu 24.04 x86-64 job and the shared helper's required GNU
tools, exact Rust 1.95.0 compiler at commit
`59807616e1fa2540724bfbac14d7976d7e4a3860`, and original Cargo.lock registry
archives. `CHAIN_SOURCE` and `HEPTA_SOURCE` below are separate real checkouts;
all runtime inputs and evidence are outside the candidate checkout.

```sh
python3 -B "$CHAIN_SOURCE/scripts/ci/hia_exact_ci_inputs.py" prepare \
  --root "$CHAIN_SOURCE" --hepta "$HEPTA_SOURCE" \
  --expected-head "$GITHUB_SHA" \
  --output "$RUNNER_TEMP/release-unsigned-evidence/inputs" \
  --inputs "$RUNNER_TEMP/release-unsigned-runtime"

python3 -B "$CHAIN_SOURCE/scripts/ci/hia_release_unsigned_full_v1.py" \
  --root "$CHAIN_SOURCE" --expected-head "$GITHUB_SHA" \
  --inputs-json "$RUNNER_TEMP/release-unsigned-evidence/inputs/inputs.json" \
  --output "$RUNNER_TEMP/release-unsigned-evidence/release"
```

The preparation output, runtime-input directory and driver output must be fresh.
The driver imports `load_inputs` and `run` from the same checkout's
`scripts/ci/hia_exact_ci_inputs.py`. Loading prepared inputs is a read-only
identity check; it does not download, substitute, or rebuild an input.

Only the helper's public input report is archived. The inherited runner
environment is passed to its controlled commands without being dumped into
evidence. No credential or write token is needed by the driver.

## Executed stages

1. Re-admit the current source, pinned Hepta checkout, Rust tools and exact native
   compiler. Record current/baseline Rust and configuration tree identities.
2. Run the unchanged generator with `--check` against the actual source and
   source-binding file.
3. Run the unchanged builder separately for Direct and Selfhost, producing real
   objects, shared libraries, Core identities and compiler/link receipts.
4. Run the unchanged `run_reference.py --commit 017149cc...`. It builds the
   complete original `trnm-release-bundle` library with the original locked
   offline graph and no default features. The observation executable links the
   actual Cargo-emitted rlib. No extracted implementation or substitute oracle
   can satisfy this stage.
5. Recheck the original export and its complete active registry package sources
   against their original locked archives. Retain this pre-differential
   identity snapshot.
6. Run the unchanged `observe.py observe --full` with both actual HIA libraries
   and the successful complete-crate reference directory.
7. Recheck the candidate, tools, original export, cached dependency files,
   retained dependency archives, original executable/rlib/adapter and both HIA
   products. A changed identity or an incomplete observation leaves the job
   failed.

The exact expected corpus is twelve legal specifications: one, two, seventeen
with maximum-length fields, 257, no required keys, 4096 artifacts, 65536 and
100000 packages, 65536 and 100000 build inputs, 100001 repeated present required
keys, and the combined original maxima. All twelve execute the original public
Rust verifier and Selfhost. Five also execute Direct. The other seven explicitly
remain outside the unchanged Direct 1 MiB per-span boundary.

Each comparison checks the complete 168-byte output, unchanged input, three
allocation guards, disjoint live buffers and exact native source/library
identity. The original Rust callback deliberately refuses after reaching the
signature boundary once. Its refusal is not a verified release.

The outer CI command limits are 60 seconds for tree/generator checks, 180 seconds
per native build, 900 seconds for the original-reference stage and 3600 seconds
for the full differential. The original internal 300-second crate build and
900-second observation-child limits remain unchanged. These are CI execution
limits and do not establish a service resource budget.

## Evidence and failure handling

Configure artifact retention with `if: always()` for the complete
`release-unsigned-evidence` directory, including the common input evidence and
the driver output. Do not upload only a status summary. Preserve the command
receipts and raw stdout/stderr, source export, locked archives, original build
target, native objects/libraries, fixtures and per-case comparison results.
The shared helper's archive command may package that complete directory before
upload. Leave sufficient job time after command deadlines for packaging and
upload; a timeout must not be converted to a pass.

The existing observation runner streams one large wire at a time. After a case
passes, it removes that reproducible wire and retains its complete specification,
length and SHA256 alongside all three results. A failed case retains the wire
and failure evidence. This existing retention policy is unchanged.

`release/result.json` starts as failed and becomes `PASS` only after the genuine
complete-crate build, all twelve original comparisons, the 12/5/7 backend roster
and the final source/dependency identity checks succeed. Failures retain the
initial exception and any additional final-check failures, and the driver exits
nonzero. The common runner bounds process groups so timed-out descendants cannot
continue a nominally completed CI stage.

This file records a runnable CI procedure, not a completed run. A successful run
qualifies the stated normal Rust/HIA comparisons. It does not claim execution of
the original crate's complete test suite, invalid-value or allocation/unwind
parity, PQ callback authority, `accept_bundle` owner integration, durable Node
state, Direct's larger domain, service-budget acceptance, package retirement,
whole-chain completion or production activation. Those flags remain false.
