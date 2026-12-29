# Account for a completed local native pipeline

Run the standard-library reader with Python 3.10 or newer on one completed protected development campaign. No node, credentials, remote calls or replay are needed to read the JSON.

```bash
python3 -B scripts/account_native_pipeline.py "$CAMPAIGN/summary.json"
```

Use the repository's [continuous_pipeline example](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c5dc47cfb0117a4a251ec856502797b8dc9bdf4d/trillionnium/crates/trnm-pon-node/examples/continuous_pipeline.rs#L175-L249). This is a bounded example of a new 8-block, 8-transfer development run on a trusted, locked local build.

```bash
bash scripts/project-preflight.sh
CAMPAIGN="$(mktemp -d)/campaign"
cargo run --frozen --manifest-path trillionnium/Cargo.toml -p trnm-pon-node \
  --example continuous_pipeline -- "$CAMPAIGN" 8 8 1000 disjoint4 protected
python3 -B scripts/account_native_pipeline.py "$CAMPAIGN/summary.json"
```

The input must be the ordinary positive `trnm-continuous-native-pipeline-v1` report with a verified final head, a protected connection-work-v1 listener and complete timing fields. The reader rejects incomplete result sets and does not certify supplied source or timing accuracy. It counts one transaction per distinct ID and requires a complete response for each business cohort. Comparing reports from different clocks, targets or build profiles requires their separate context.

Each initial answer must be at inclusion height. Completed answers must reach at least six successors and the reported required work. This is a scope condition for the selected development campaign.

## Meaning of the counters

- The producer's recorded intake-to-ACK interval encloses construction and signing, joint execution and block generation, producer admission, producer activation and the entire submission round trip. Their disjoint residual is `intake_unassigned_ns`. It can include timestamp handling, active lookup, encoding and local export. Construction time also includes setup and disk accounting.
- `blocks.business` and `blocks.successor` are totals. The latter contains the six normal empty successor blocks. Its `membership_boundary_ns` measures the skipped membership branch, not a real RPC. `packet_bytes` excludes transport overhead.
- `completed_rpc_unique_ns` counts each confirmation RPC sequence only once, even if the report attaches the same elapsed value to multiple completed blocks. It omits earlier polls with no completed cohort. The reader never adds overlapping intake-to-confirmation latencies.
- The whole elapsed time equals all intake-to-ACK intervals, all membership boundaries, uniquely timed successful confirmation calls and `unassigned_campaign_ns`. The remainder includes work not timed separately, pacing, other RPCs, progress files and shutdown. It is neither pure scheduling time nor a service capacity estimate.
- `submit_nested` separates the listener's [admission solution validation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c5dc47cfb0117a4a251ec856502797b8dc9bdf4d/trillionnium/crates/trnm-pon-node/src/ingress.rs#L829-L852) and [work verification](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c5dc47cfb0117a4a251ec856502797b8dc9bdf4d/trillionnium/crates/trnm-pon-node/src/ingress.rs#L728-L755). Both are inside the socket duration. Their complement also includes connection and framing, protocol negotiation, request preparation, execution, storage, activation and reply handling. Never treat the residual as pure network latency. Calling-thread CPU within work verification is a separate, overlapping counter. Check known and unknown sample counts.
- These local observations do not establish saturation, production throughput, independent operation, GPU use, public-network readiness or finality.
