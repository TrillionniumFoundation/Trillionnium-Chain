# Native PFT task delegate V1

## Status and entrypoint

`trnm_pon_node::pft_task_delegate_v1` is an explicit public caller component for an already authorized, funded, reserved and reconciled native PFT task. It is opt-in library code. It installs no CLI, Agentd provider, scheduler, production profile or consensus rule. It changes no existing stored schema, signed domain or original owner API.

`NativeTaskDelegateV1::new` borrows the original `Node`, `NativeTaskOperationStoreV2` and `NativeTaskArtifactTargetV1`. `execute` accepts exact caller comparison inputs and a mandatory currentness callback, then calls the existing `Node::execute_selected_pft_task_v1` and `Node::deliver_computed_pft_task_v1` APIs. Those owners remain responsible for authenticating the native contract, Begin and target acceptance. Creating a delegate or filling comparison fields grants no authority.

## Scope comparisons and ordering

`NativeTaskDelegateInputV1` contains the complete expected native binding, independently authorized expected target configuration, frozen native request, original borrowed `PftAdoptionUseV1`, candidate bytes and feature bytes. The public scope passed to every host check contains the same binding, target configuration and complete request.

Before original execution, the caller component validates binding shape and compares the actual target configuration and request commitment. It then reads one original journal snapshot and compares its complete binding and journal configuration. Claim, task, contract digest, operation, beneficiary, target scope, resource lane and every resource amount are retained in that comparison. The target identity, target capacity, and all journal network/parameters/genesis/capacity fields are compared as complete structures.

The callback is required at `BeforeCompute` and inside the original compute and delivery calls. It must consult the real current source, target, resource and revocation owners for the complete immutable scope. There is no default allow callback. A caller-controlled boolean is not authenticated permission from an independent issuer; this remains an explicit trusted host boundary. Cross-owner observations are not an atomic external FinalUse fence.

The original Node compares the full frozen native task contract and actual selected model/feature material, consumes its own Begin, and performs the calculation. The delegate accepts only the original opaque Computed returned from that API. Before entering the target API it additionally compares that value's complete binding, request preimage and original journal configuration. Checked historical data cannot be promoted into this live type.

## Outcome and ownership contract

| Outcome | Required interpretation |
| --- | --- |
| Preflight error | This component did not call original Node execution or target acceptance. It does not declare a task terminal state. |
| `NoDispatch` | The original Node's existing Begin semantics apply; the delegate makes no target call. |
| `OriginalOwnerReconciliationRequired` | The original error may follow durable Begin. Inspect and reconcile the original owners; do not infer an abort or permission to recompute. |
| `ComputedScopeMismatch` | The original opaque Computed is returned; no target call occurs. Review the integration without changing the original task or target. |
| `DeliveryUncertain` | The original opaque Computed and original error are returned. Inspect the same target and original owners. No automatic redispatch or target substitution occurs. |
| `Delivered` | The original Computed and original boxed `NativeTaskArtifactReceiptV1` are returned. The receipt establishes local byte acceptance, not useful consumer behavior, cost, completion or payment. |

The callback cannot clone or import live Computed. The returned value is still process-local; loss of that value does not make historical bytes a new execution capability. The delegate implements no retry, requeue, abort or recovery constructor.

The function is synchronous and borrows original owners. A host that places it in a background task must preserve those owners and the still-running effect/result across cancellation and timeout. A dropped waiter does not prove that computation or target acceptance did not occur. No asynchronous timeout adapter is introduced here.

## Cost and accounting limits

The fixed-size binding/configuration comparisons add bounded CPU work. The preflight also performs **one additional validated original journal snapshot read**. It therefore inherits that journal's event-replay and capacity costs; the delegate does not claim constant total preflight cost as journal state grows. Original Node validation, parsing, computation and target persistence costs remain unchanged. No latency or capacity qualification is inferred from compilation or the pure tests.

`NativeTaskDelegateTimingV1` records local monotonic elapsed intervals for preflight, the original compute call, the target call when reached, and the total call. These include host callback work and are diagnostic observations. They are not CPU time, full external queue time, billable units, a physical meter record, an issuer receipt or a service-time guarantee.

The delegate calls no reserve, funding, `record_costs`, `complete_received`, native delivery binding, payment or AuthBus settlement method. After real metering, the original completion and settlement owners must follow their existing APIs. No monetary or resource credit is manufactured here.

## Hepta assembly boundary

The inspected Hepta main snapshot is `db55ef2e792dd03a86b890ce6ad3e177fbaa083f`. Its `AgentdIntelligenceInvocationProviderV1::build` assembles host-owned intelligence inputs synchronously; the read CLI/configuration do not install this native delegate. The separately requested `be766499be4916d068cc7e3b0e7f64b881433ef4` snapshot adds borrowed canonical objective material to that provider signature. Neither signature itself supplies a funded native Task binding or authorizes effects inside a repeated provider build.

Existing Hepta `AgentdOperationsHost`, `AutomationGrantProvider`, protected automation effect host, `UnixFinalUseAuthorizer`, feature Worker/control and AuthBus settlement code provide real owner interfaces. Their existence must not be confused with a supplied instance or with native PFT permission. Automation effect configuration binds an HTTP provider/destination contract; feature execution binds Q24/NeuronFeaturePlanV2 and its original grant/control. This component binds the original native binary64 PFT/TSC1 profile. It introduces no authority conversion between them.

The following inputs remain host responsibilities: authenticated RunStart-to-native-binding mapping; the original funded task owners and reconciliation; the exact task-bound model/feature material and selection/recovery borrow; current source/target/resource/revocation authorization; the actual target and consumer use; physical metering with defined units; and the original settlement contract. Availability of concrete instances must be checked from authorized nonsecret configuration/owner observations. A missing reference in a limited source or process sample is not a global absence proof.

Relevant fixed source references:

- [Agentd invocation provider](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-agentd/src/intelligence_ingress.rs)
- [Agentd configuration](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-agentd/src/config.rs)
- [Original operations host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-agentd/src/operations_host.rs)
- [Automation effect host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-agentd/src/automation_effect_host.rs)
- [Independent final-use authorizer configuration](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs)
- [Existing feature host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-infer-worker-host/src/sequence_reader_host_v2.rs)
- [Original AuthBus settlement](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db55ef2e792dd03a86b890ce6ad3e177fbaa083f/codex-rs/hepta-authbus/src/settlement_store.rs)

## Maintained validation

The six `pft_task_delegate_v1::tests::` tests use only plain comparison structures. They cover 29 matching, changed-field and invalid-shape cases without creating a Node, owner, funded Task, grant, target database, receipt, meter or payment. Three compile-fail doctests enforce mandatory guard input, historical/live type separation and non-cloneable live output. Validation also compiles a valid external public-API consumer, then requires the negative probes to fail for E0061, E0277 and E0599 respectively. Missing-import or missing-dependency errors do not qualify.

The narrow validation commands are:

```text
cargo build --release --locked --offline -p trnm-pon-node --lib
cargo test --release --locked --offline -p trnm-pon-node --lib pft_task_delegate_v1::tests:: -- --nocapture --test-threads=1
cargo test --release --locked --offline -p trnm-pon-node --doc pft_task_delegate_v1 -- --nocapture
cargo clippy --release --locked --offline -p trnm-pon-node --lib --tests -- -D warnings
```

Run the original project preflight before edits/builds. Regenerate the existing native source inventory for the two new Rust files and check it. Combined source/plan publication remains with the normal integration owner. These checks verify the public component and type boundary; they do not execute live target effects or close real consumer/metering/settlement qualification.
