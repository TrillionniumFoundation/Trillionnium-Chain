# Fresh local byte-residency observer

This integration imports the exact source-only synthetic residency observer
from donor blob `7962f88f6432ece4be264098a59347f0813e3d46`. Its historical
output is not imported or qualified and the original historical branch remains
unmerged. Current residency production source is unchanged.

Run the original bounded example:

```sh
cargo run --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --example cell_residency_observer
```

The example creates two synthetic three-file versions in temporary paths. It
checks actual localhost acquisition, a prefetch with shared base/tokenizer,
selection preservation, provider shutdown before 1,000 local byte readbacks,
shared immutable base buffers, resident quota and exact selected-version
eviction behavior. Nine refusal conditions cover cold miss, stale selection,
deadline/cancellation, hot and selected pins, wrong generation and byte budget.
The example returns nonzero if its checks fail.

This is local byte staging, not actual model/tensor inference, GPU allocation,
CURRENT, FinalUse, production authorization, WAN throughput or latency
percentile qualification.
