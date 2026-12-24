# Same-task resident snapshot: compiled observation input

The subsequent [completed Colab observation](COLAB_RESULT.md) is retained as a separate execution record. The build-stage statements and false execution flags below remain historical facts; they are not retroactively changed by that later run.

This record supplies a compiled input for a bounded comparison of fresh typed admission and repeated use of the same admitted snapshot. **The resident-hot observer has not been executed in this build record.** No performance result or host authorization is granted.

The [complete v2 build packet](desktop-build-provenance.tar.xz) preserves all 56 original regular members. The [complete original v1 failed build](build-attempt1-original.tar.xz) preserves all 40 original members. Neither packet is partitioned or trimmed. Their identities are recorded in [build-bundle-representation.json](build-bundle-representation.json).

## Existing implementation and proposed observation

Production source is fixed at `358568c4b1c409bb6aea861235f0a465dca8cc5d`. The existing [release snapshot API](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-data-availability/src/cell/release_snapshot.rs) permits repeated `with_local` calls on one already admitted borrowed handle. It retains the original task, owner, deadline, cancellation and current complete version/snapshot bindings. The new example changes no production implementation.

The frozen plan has three cohorts at each of two tensor payload sizes, 8 MiB + 252 B and 16 MiB + 252 B: six cases. Each case retains one original 120-second deadline, one complete strong readback, one resident pool and one typed admission. It makes one checked first callback and four additional same-handle callbacks. The original two-attempt readback ceiling stays unchanged; the planned successful path uses one attempt. The executable selector is `--fixed-same-task-hot-v1`.

The original fixture prepopulates the CAS. There is no download, network or source-serving phase, and this is not a physically cold-disk experiment. Every callback checks all input elements, float32 arithmetic, independent integer references, three SHA streams, shape/dtype and composition/environment identity. Its checked-callback timer is not a bare ML kernel timer. Guarding, output and cleanup costs retain their documented enclosing timing boundaries.

The intended denominator pays for actual readback, pool construction, both cached preparations, typed admission, store close, five checked callbacks and handle/pool destruction. The plan records these phases separately; whole-process CPU/RSS cannot be assigned to individual phases. Four hot calls within a case share the same allocations and are not independent material samples. Five-call amortization does not establish unlimited authorized reuse.

A successful future observation would contain 50 JSONL records and 30 checked calls. Those are planned validation counts, not results from this build. Ordinary Hepta CURRENT/withdrawal/generation/FinalUse owners remain separate responsibilities; this synthetic local callback does not stand in for them.

## Actual build and retained failure

The formatted v1 example failed to compile because its final large `serde_json::json!` reporting expression exceeded the default macro recursion limit. Cargo returned 101 and no observer ran. The original failure receipt remains unchanged; its initial `production_sources_unchanged=false` was not an observed source difference because the builder did not reach its after-snapshot check.

Revision 2 only splits the final reporting object after the case timer has ended, then merges the two objects. It changes no recursion limit, compiler flags, computation, deadline, validation criterion or production code. Its actual Rustfmt/check returned zero without changing the reviewed bytes.

The isolated Desktop checkout remained at the fixed source commit, with Rust/Cargo 1.95.0, original release profile and lock, two build jobs and the existing independent build cache. The exact command was:

```text
cargo build --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --example resident_hot_observer_v2
```

All 14 recorded build/provenance commands returned zero. The build command took **4.889501324854791 seconds** with cache reuse; that is compilation time, not observer execution time or a clean-build comparison. All 2,915 monitored tracked-source hashes match before and after. The new example is recorded separately; the retained git-status outputs also show untracked experiment examples, so this is not a claim that the independent build checkout had no untracked files. The original 29-member / 186-package / 186-resolve-node graph and lock remain unchanged.

| Retained identity | Bytes | SHA-256 |
| --- | ---: | --- |
| Complete v2 XZ build packet | 3,595,772 | `3c2f73cd0359da218d23dddb6e98175d1dc769d20ba1292f2cb702dff8fa1ea2` |
| Complete v1 failed-build XZ packet | 428,516 | `e74f338590d282d8e06bab09deb85fd608956012d6a8394922ba270d400ea448` |
| Observer v2 | 21,135 | `dbb4f42ef6570ad8c27ca1944f4899cfdace7112df6a20e5f86b86529f5ae272` |
| Builder v2 | 9,748 | `33380f4adea986b1465abe4e9321952d01aa72a92311a63cba32cfe1c07e5cc9` |
| Actual x86-64 ELF | 3,743,848 | `51d73350b2516e218797823d5bdeab88764d1d11aeafc3c84ad5492d138e332a` |

The packet includes complete command outputs, source inventories, resolved metadata, lock, original fixture and partial observer, formatting records, observer source, builder and executable. Independent readback checks all 55 manifest entries, the actual ELF header and its gzip copy, all command output hashes and both source snapshots. This is readback of the actual build, not a reviewer rerunning the observer.

The separate Colab plan retains its normal 600-second plan, 540-second runner and 32 MiB file ceiling. No platform limit was changed to accommodate either packet. Future execution and independently reconstructed output hashes require their own records. Network TPS, real model training, consumer FinalUse, availability, quantum work security and production qualification remain unclaimed.
