# Partial-release observer: completed Colab CPU observation

The [complete original output packet](colab-result-original.tgz) records the original partial-release observer completing **six cases and twelve phases** on one Colab CPU allocation. It preserves all 15 original members, including the exact 49-member Desktop build packet, observer/helper/fixture, raw native output, environment, command, runner, phase summary and result. It contains no private Hepta source or private scheduling/account receipt.

## Fixed execution and inputs

The production source baseline is `358568c4b1c409bb6aea861235f0a465dca8cc5d`. The [unchanged observer](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-data-availability/examples/partial_release_observer.rs) has SHA-256 `e0193018f3db7c2af875d6f7b4197b36b907c7819c6fe1410b55a433fe83f031`. Its Linux x86_64 ELF is 4,090,064 bytes, SHA-256 `a2ad4ec3cf4ac721dddc531c061b38c41d7cdca76348b23cf8c6870378251220`.

The executable was built on Desktop with the original locked release profile, then downloaded from the build packet published at `8043a3285820ebcd880194b116fdf75af4f90850`. Colab did not compile it. The [historical build record](README.md) retains the original build command, source maps, graph and lockfile.

Three cohorts each exercise both tensor sizes. The tensor member is 8 MiB + 252 bytes or 16 MiB + 252 bytes; the respective complete fixture releases contain 8,388,980 or 16,777,588 payload bytes. Two loopback suppliers hold complementary real CAS files for the tensor member. Suppliers and consumer run within the same observer process, with source-serving threads; they are not independent operator processes. The first phase has an empty consumer CAS; the second uses the populated consumer CAS. Source pages were warmed by fixture creation, so neither this naming nor the first phase establishes cold physical-disk performance.

The native program completes acquisition, snapshot admission, full readback and the typed F32 computation. Every element is checked against the integer reference for `2 * input + 1`; independent reconstruction also checks the complete recorded reference hashes. This is a public affine tensor fixture, with no ordinary Hepta model or independent-operator network acceptance.

## Actual phase observations

Each row contains three cases. Times are seconds for the complete recorded phase. The goodput numerator is complete release payload bytes, and the denominator is that same phase's wall duration; the table reports the median of those per-case ratios.

| Tensor payload bytes | Consumer CAS phase | Wall median, seconds | Complete-release goodput median, MiB/s |
| ---: | --- | ---: | ---: |
| 8,388,860 | Empty | 1.382261513 | 5.78787349 |
| 8,388,860 | Warm | 0.880801871 | 9.08303562 |
| 16,777,468 | Empty | 2.628258276 | 6.08781675 |
| 16,777,468 | Warm | 1.734472940 | 9.22490885 |

The phase includes acquisition, snapshot admission, readback and typed computation, with a small separately visible residual. It is not just transfer time or a sum of independent component medians. A warm case downloads zero payload bytes, but still performs local acquisition/admission/readback/computation work; its release goodput is not network throughput. Three samples per group do not establish a population tail, a causal universal speedup or sustained service capacity.

The original `typed_compute_only_ns` covers a checked callback: element reads, complete input/output reference comparisons and three SHA-256 streams accompany the affine arithmetic. It is not a bare ML kernel. Acquisition includes cached-content verification and complete member readback; the later owner readback, new residency pool and typed admission perform additional checks. Warm CAS uses fresh admission and is not an already-admitted resident-hot tensor path. No measured reuse speedup is assigned to such a future comparison.

The complete native process returned exit 0 in **32.937080463 seconds**, with **30.731723 seconds of whole-process CPU** and **61,128,704 bytes of peak RSS**. Those resource observations cover the entire native process, including fixtures and all cases. They cannot be apportioned to individual phases or presented as phase-specific CPU/RSS. The original phase wall clocks, fixture preparation and process clocks retain their distinct scopes.

## Wire accounting semantics

For empty consumer CAS, the 8 MiB case records 9,442 bytes sent by the consumer and 8,397,343 bytes received; the 16 MiB case records 18,146 and 16,792,609 bytes. The complementary supplier totals agree with those byte counters. The native `wire_counts_match` observation compares bytes.

The original fields named `messages` are **frame-budget reservations charged before an attempted operation**, which can include EOF or an incomplete cursor. They are not counts of completed delivered messages and need not be equal at the two endpoints. For example, the smaller case records consumer reservations of 531 sent / 537 received and supplier reservations of 536 / 536. These original values remain unedited. An additional reviewer assumption that both message fields must be symmetric was rejected after checking the original source semantics; it is not a native transfer failure.

## Complete raw packet

| Identity | Bytes | SHA-256 |
| --- | ---: | --- |
| Published `colab-result-original.tgz` | 3,881,691 | `44a1cdb846b903e5df8b915e3b97e727c2af3109b5599715a51b55e164ad5314` |
| Original uncompressed tar stream | 4,096,000 | `be9c2f64dd64f91e344eb913b2585c7051c860f3853d858ce2e84da1ee567727` |
| Raw observations / identical native stdout | 71,911 each | `e908096b487ba9ea4eef57426834172eef2d69bfe9dfa736156a1e305f8c033c` |
| Embedded Desktop build XZ | 3,846,336 | `bb4b82a0db3ce7dad3531bd6785677ba6521e0d1dd08bbb0108163ef34facd0f` |

All 14 outer payload members and all 48 embedded build payload members were checked against their original manifests. The original gzip packet naturally fits the unchanged 4 MiB source-reader limit. No splitting, removed members, regenerated logs or alternate executable is involved. [Representation metadata](colab-result-representation.json) retains the exact scope and identities.

```text
bounded_partial_release_observation_passed = true
cases = 6
phases = 12
colab_compilation = false
phase_cpu_attribution = false
phase_peak_rss_attribution = false
independent_failure_domain_experiment = false
ordinary_hepta_final_use = false
wan_network_qualification = false
network_tps_qualified = false
production_qualified = false
```

The result supplies one bounded cache/acquisition/readback/compute measurement. It does not establish cross-operator retention, continuous data availability, full-model device loading, general training throughput, consensus throughput or production qualification. The earlier build-only packet remains a separate historical record.
