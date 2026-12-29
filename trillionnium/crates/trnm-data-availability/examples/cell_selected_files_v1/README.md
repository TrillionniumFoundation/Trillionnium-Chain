# Parent-pinned selected complete files

This development example provides a bounded local byte-reading interface for selected files within an existing parent release. It preserves the parent CTS1/TCV2 identity, original TCD1 file indices, declared dependencies, and the independently supplied content pin. It does not manufacture a smaller complete model version.

The implementation is [selection.rs](selection.rs); the ordinary functional controls are [tests.rs](tests.rs). The [entry point](../cell_selected_files_v1.rs) accepts only `--describe`, which reports the interface scope and performs no payload read, network transfer or model execution.

## Interface and limits

`SelectedWholeFilePlanV1::new` borrows the validated release snapshot and content object, accepts an ordered unique list of `(Model | Environment, original file index)` roots, and computes their declared dependency closure. Distinct selected manifests determine the payload and chunk reservation. Original parents and indices are retained. An undeclared architectural dependency is not inferred.

`SelectedReadOwnerV1::new` binds one nonzero task identity and one original deadline/cancellation reference. The owner is not Clone and `read_once` consumes it. One shared reservation covers all selected payloads before the first chunk callback. Missing or changed data returns the original failure plus cumulative reservation/return/verification counts, without a successful aggregate object. The callback must enforce its own I/O and allocation limits; checks around it are cooperative.

`SelectedWholeFileBytesV1` has private construction and immutable owned buffers. Every admitted manifest, chunk, and complete file is checked through the existing content API before construction. `with_current` rechecks task, parent/content/context expectations and the same deadline before each consumer entry. Once the handle observes a mismatch, expiry or cancellation, restoring the previous input cannot revive it. This does not authenticate caller-supplied CURRENT values, preempt an entered callback or consumer, or retract public bytes already copied out.

| Limit | This independent local-read profile |
| --- | ---: |
| Selected file mappings | 64 |
| Distinct selected complete payload | 8 MiB |
| Selected manifest chunk positions | 1,024 |
| Original absolute lifetime | At most 30 s |
| Reads per owner | One attempt |

This profile does not extend the earlier 15/16-connection transfer owner. There is no conversion to a complete-version observation, tensor-layout admission, model execution grant, or ordinary owner FinalUse.

## Observed qualification

The frozen native source is commit `1537e4bf38af4a87c8039b297b7e465dbbd2f37c` plus exactly these three source files. The actual qualification ran one selected example only: 12 tests passed, 0 failed, ignored or filtered; scoped Clippy with `-D warnings` and example build both exited 0. Formatting changed no byte in the final qualification. The new published review tree has not acquired full workspace, ownership-inventory or publication-gate qualification from this result.

| Source | Bytes | SHA-256 |
| --- | ---: | --- |
| Entry point | 1,015 | `14dd2090a66f209e722e71556836fddc89f79016c321cba967d7b08992ec44b5` |
| selection.rs | 15,264 | `7db483476115bac8d27b0ce1953410cceec114af8ec9cc2b34b106c7e9bbe16e` |
| tests.rs | 19,785 | `76e5a29e5051a0e476ab69abfa056fba2a7a6e53010a9d53878069899d79767d` |

The observed qualification wall time was 60.644778272 s, including 14 child commands. Test execution took 0.414656835 s under the supervisor; the Rust harness reported 0.32 s. One test intentionally waits 250 ms to exercise an expired cooperative callback. These times are not throughput measurements. Child user/system CPU totals were 95.337295/8.633898 s; the cumulative RUSAGE_CHILDREN maximum RSS was 1,024,648 KiB, not an aggregate process-tree peak. The existing task Cargo target was reused.

Two earlier attempts are retained: 12.982529077 s stopped at ordinary preflight on detached HEAD; 1.670165715 s stopped after rustfmt at a lexical guard. Both executed zero Cargo compilation and zero Rust tests. A private manifest constructor found during static review was replaced by the existing public packer before the first compilation. None of these observations is relabeled as a compiler or functional-test result.

Scoped Clippy emitted three dependency incremental-cache warnings and their summaries (six warning-containing lines), while exiting 0 with the requested flag. The original streams are preserved; no cache was cleared to hide the warnings.

The 12 controls cover shared dependencies, partial-cache selected reads with whole-version refusal, model/environment scopes, canonical roots, parent/content/generation/profile mismatch, aggregate budget refusal, late missing data, altered bytes, cancellation, expiry and nonrevivable hot views. The fixture contains eight small files and two synthetic dense Safetensors containers. It does not demonstrate real model quality, HCSN execution, P2P acquisition or production-owner integration.

For the exact qualified source, the scoped commands from the Cargo workspace are:

```bash
cargo test -p trnm-data-availability --example cell_selected_files_v1 --locked --offline -- --test-threads=1
cargo clippy -p trnm-data-availability --example cell_selected_files_v1 --locked --offline -- -D warnings
cargo build -p trnm-data-availability --example cell_selected_files_v1 --locked --offline
```

No consensus primitive, cryptographic scheme, production protocol, ordinary runtime owner or original model release is changed by this example. Actual selected module loading and state continuity require separate loader and owner contracts plus their own native evidence.
