# Conditional Cell deadline capacity observations

These records belong to the [fixed finite reference](../../formal/cell-deadline-capacity-v1/README.md).
They contain no measured P2P service, native model execution or production qualification.

| Record | Actual scope |
| --- | --- |
| [Local reference](local-reference-result.json) | 64,018 exact three-algorithm comparisons, eight invalid-input refusals, four examples |
| [Independent mathematics](independent-math-result.json) | 141,288 independently implemented flow/cut comparisons; 10,216 also checked by direct assignment |

The proof is conditional on coherent pinned codewords, whole equal-size shards,
complete dependency identity and simultaneously deliverable per-domain capacity.
The independently checked online counterexample has two Cells and three domains;
all eight static schedules fail an allowed hidden-fault scenario although every
known failure has a full offline flow. Finite enumeration supplements the proof.

The local source and case stream are immutable observations. Future cloud or
native observations must retain their own source, environment and execution scope.

## Colab readback

[The original Colab result](colab-reference-result.json) records the same 64,018 comparisons and eight negative cases on Python 3.13.18. All four source hashes match the local run. The full compressed case stream was independently retrieved and byte-identical to the local archive (SHA-256 `179939c5c22360b22db51bb679e8c60acf6af369f6c3adfc96dbef636f40f31c`). The 9.819801-second campaign is a mathematical execution, not measured P2P throughput. The explicit CPU allocation was executed once, collected and released through HeptaRuntime; operational account/transport records remain in the private audit evidence.
