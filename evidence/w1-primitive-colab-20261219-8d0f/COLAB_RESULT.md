# W1 primitive observer: completed Colab CPU observation

The [complete original Colab output packet](colab-result-original.tar.xz) records one successful execution of the existing generic W1 primitive observer. It contains **32 measured samples and 2 retained warmups**, raw stdout/stderr, commands, environment, deterministic public inputs, distributions, the exact observer and runner, and the complete original 52-member Desktop build packet. The outer packet has 13 original members; all are retained.

This is an observation of fixed public finite-field inputs on one CPU allocation. It is not a measurement of model training, nonce-search success, node admission, network TPS or the fastest legal prover.

## Source and execution identity

- Production source baseline: `358568c4b1c409bb6aea861235f0a465dca8cc5d` ([original W1 implementation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs)).
- The observed Linux x86_64 ELF was built on Desktop with Rust/Cargo 1.95.0 and the original locked release invocation. Colab did not compile it. The [separate build record](README.md) retains the original command, source maps, lockfile and graph.
- The runner downloaded the exact build packet from commit `4de183563d84fe4b47b3651031034b68d68f495c`, checked its SHA-256 and retained the full packet in this output archive.
- ELF: 1,828,536 bytes, SHA-256 `0f8bc5d263e535c88da54d89bd9b828f8d8bd19503a1f33972b9c864e288dbf6`.
- Observer: 9,287 bytes, SHA-256 `b3106560aad777073d01b06a78f6c45bd7008eb1c649104e7f95ed9b0292b0e9`; selector `--fixed-audit-v1`.
- Recorded environment: Linux x86_64, Intel Xeon CPU reported at 2.20 GHz, two logical CPUs. The program uses the actual calling-thread CPU clock; it does not measure total process CPU. No GPU kernel ran.
- The original command returned exit 0 in 0.518187422 seconds. That command duration includes observer and output work and is distinct from individual phase timings. Artifact download and outer runner setup are outside those native phase timers.

## Observed phase costs

The following values are milliseconds per operation. The median uses the midpoint for even sample counts; p95 is the nearest rank `ceil(0.95 * 32)`. All 32 measured samples are included, with both warmups excluded from these statistics and retained in the packet.

| Phase | Wall median | Wall p95 | Calling-thread CPU median | Calling-thread CPU p95 |
| --- | ---: | ---: | ---: | ---: |
| Generic full proof generation | 3.497881 | 5.041847 | 3.4986735 | 4.722383 |
| Original production full verification | 1.714824 | 2.635206 | 1.715665 | 2.637815 |
| Paired generation + verification | 5.1997215 | 7.529822 | 5.2020365 | 7.218885 |

The paired statistic first sums generation and verification within each sample, then computes its distribution. It is not the sum of independent medians or p95s. Material generation, task identity, Header challenge and packet codecs are separately recorded. A codec batch contains 64 operations; its per-operation figure divides the recorded batch total by 64.

The proof is 49,188 bytes and the encoded packet is 49,508 bytes. The provenance-bound executable records complete original relation verification for every sample. Input/Header reconstruction and distribution recomputation are independent checks of the records; they do not rerun native verification or provide remote execution attestation.

These phase intervals end when the respective API returns. They do not close every returned object's later release or the entire node lifecycle. Existing `PreparedTask` and legal FullLimb APIs are separate source paths; this generic observation cannot be treated as their cost or as an all-algorithm lower bound. The [prepared-path build input](../w1-prepared-colab-20261219-8d0f/README.md) specifies a separate within-run comparison with explicit setup and teardown, without assigning it any result before execution.

## Complete single-archive representation

| Representation | Bytes | SHA-256 |
| --- | ---: | --- |
| Published `colab-result-original.tar.xz` | 3,946,608 | `178b1a1ab6fa08c926417eb3821b804412efe190a9a6225dda0753b85eaf4c90` |
| Retained original gzip archive | 5,407,973 | `ef927f023d3afc93e3e5d94d400197b1e1da617e1c398375a171277b0a96e226` |
| Identical uncompressed tar stream | 7,475,200 | `fd299b050c382bc397947a64265f2d10b29660c5ea9bed3c2089f23a28759ec8` |

The XZ representation uses preset 6 and CRC64. Decompressing it gives exactly the original tar bytes. No members, duplicate stdout/sample records, raw logs or inner build artifacts were removed. The full single file naturally fits the unchanged 4 MiB source-reader limit. Its original outer manifest binds 12 payload members; the embedded build manifest binds 51 payload members.

The packet contains public Chain observer/build inputs and the bounded observation. Private compute scheduling/account receipts are retained separately and are not published here. [Representation metadata](colab-result-representation.json) binds this packaging decision.

## Qualification boundary

```text
native_relation_observation_passed = true
measured_samples = 32
retained_warmups = 2
colab_compilation = false
nonce_search_cost_measured = false
network_benchmark = false
node_admission = false
gpu_kernel_used = false
hardness_accepted = false
post_quantum_security_accepted = false
production_qualified = false
```

The record supplies one measured component-cost distribution. It does not close the joint consensus obligations, demonstrate useful model improvement, authorize production, or establish end-to-end quantum security. The original build-only qualification record remains unchanged and retains its historical scope.
