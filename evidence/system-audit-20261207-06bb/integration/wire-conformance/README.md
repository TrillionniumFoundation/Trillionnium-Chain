# Exact Hepta WireAck decoder conformance probe

This is a bounded source audit experiment. It is **not** a new PoN adapter,
schema-4 implementation, Node execution, complete HTTP ACK semantic verifier,
daemon run, effect authorization or end-to-end product acceptance.

`wire_ack_original.rs` is an exact extraction of lines 496–503 from public
`hepta-private-ci@494689d10dde0883f9140b9ed6c42f1c97833fac`,
`codex-rs/model-provider/src/provider_effect.rs`. The original parser invokes
`serde_json::from_slice::<WireAck>` at line 512 before digest/status validation.
The excerpt and complete source-file hashes are in `SOURCE_MANIFEST.json`.

All input cases are labelled synthetic. The 21 Node v3 top-level keys were
compared with the exact JSON construction at Chain main
`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`; the eight nested acceptance fields
follow its actual `AcceptedTaskObservation`. No fixture is a native Node receipt.

## Observed result

The original decoder met all nine case expectations: one valid-shape ACK was
decoded; raw v3, v3 renamed to v4, CLI wrapping, additional task/observation/
authority fields, missing operation identity and a duplicate status were refused.
Successful schema decoding alone is not ACK validation or provider completion.

The independent sensitivity control removes only the original
`#[serde(deny_unknown_fields)]` annotation. This injected mutant wrongly accepts
three added-field cases and exits 1. This is a test of detector sensitivity,
**not a vulnerability attributed to the unchanged original parser**.

The first offline Cargo resolution selected four newer transitive dependency
versions. The source-binding check refused to execute that graph. Attempt 1 is
retained. Attempt 2 pins the four dependencies to the exact original lock versions;
all 11 resolved registry packages match the original version and checksum.
The direct versions are serde/serde_derive 1.0.229 and serde_json 1.0.154.

The feature scope is serde `derive,rc` and serde_json defaults. This does not
claim equivalence to the whole Hepta workspace's unified feature graph.

## Reproduce from this directory

```bash
cargo +1.95.0 run --offline --locked -j 2 -- cases.json
cargo +1.95.0 run --offline --locked -j 2 --features permissive-negative-control -- cases.json
```

Expected exits are 0 and 1 respectively. The original excerpt is never modified
by the negative control. `attempt-02` contains the exact stdout/stderr, dependency
graph and original command outcomes; `RUN_RECEIPT.json` binds their file hashes
and the runtime job identity. No production repository was changed by this run.
