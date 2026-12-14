# Complete Worker composition with fresh Ack lookup

This additive qualifier selects eight complete native owners in a real ordinary
Worker candidate. It preserves the original Worker, all original test names,
the retained native owners, Cargo graph and lockfile. Actual qualification of
the new source pair is required before claiming Worker runtime acceptance.
The common gates remain those documented in
[the seven-owner composition](../worker_ingress_consumer_v6/README.md).

## Explicit selection and exact source domains

The feature is `worker-composed-native-v7-candidate`. Set only
`TRNM_WORKER_COMPOSED_NATIVE_PROFILE` to
`private-v6-ingress-v3-replace-v2-flush-v1-lock-v1-ack-v2-log-v2-ack-lookup-v2`.
The selected build rejects another `TRNM_*_PROFILE` and requires the pinned
compiler, Rust toolchain, and `x86_64-unknown-linux-gnu` host and target.

The transform produces 21 effective source files and 18 package artifacts:
manifest, binding, and a separate archive/linker-script pair for each role.
The actual child commit therefore has 39 changed paths, comprising seven
modifications and 32 additions. Inversion must recover all seven original
files byte for byte. Original and effective source identities remain separate;
the generated binding is bound by the actual candidate Git/source proof and
does not claim its own hash.

The new Ack lookup capsule contributes its actual seven members, 19 strong
global definitions, eight public entries and sole host import `abort`. The
complete eight-role union must contain 47 objects and 114 disjoint globals.
Construction and final inspection derive and verify the new contribution from
the capsule's exact roster. Every archive is retained whole, every native
global is retained explicitly, and each owner keeps its own linker script.
The existing Log-to-Ack append dependency still resolves to the unique Ack
append implementation. The lookup capsule has a separate reader/File cache.

## Fresh read, original oracle and failure ownership

The selected `load_acked` and `is_task_acked` call the new safe lookup adapter.
Both exact original function bodies live together in an independent generated
reference module, so the original membership function still calls the original
projection function. The persisted `load_ack_records` path and the flush
consumer's fresh lookup after acquiring the task lock remain unchanged.
Projection retains exact `accepted` status matching and full unsigned task IDs.

The Rust owner adopts the actual native success or failure mapping before
validating its diagnostic fields. The failure view belongs to the same read
that failed. Typed JSON errors use the actual rejected line, including original
whitespace, and UTF-8 errors use the actual rejected bytes. No failed path is
reopened and no synthetic witness is used to manufacture an error. Safe views
cannot outlive their owner; release failure retains the live native owner for
retry. The unique lookup gate is separate from the retained shared Ack/Log
append gate, and both strong gate symbols are checked in the final Worker.

The source contract does not claim universal equivalence for allocation
failure, poisoning, panic, unwind or OS cleanup refusal. Native construction,
source controls and a draft Rust compile do not establish Worker behavior.

## Complete actual gates

The reference must pass all 390 original unit tests and both five-test
integration suites. The candidate must pass all 443 unit tests and the same
integration suites. Its 53 additions retain all 45 prior additions and add
eight Ack lookup tests covering exact projection, complete fresh membership
reads, actual JSON/UTF-8 failure ownership after path changes, independently
live success/failure owners, original error observations, concurrent lookup
calls and the actual lock-after-query flush behavior. The seven original Log
consumer tests remain part of the original 390-test baseline.

Both genuine checkouts must pass formatting and strict Clippy under pinned
Rust. All eight complete native inspectors examine the same unchanged final
ELF, including every owned instruction/constant byte, the actual lookup reader
image and cache, and the retained shared Log/Ack implementation. Producer,
reference, candidate, native-artifact and registry intervals must remain
unchanged throughout the complete run.

Cold package construction retains the explicit 900-second build bound. The
previous seven-owner 300-second construction timeout remains a failed retained
observation. Original Worker runtime deadlines and the independent production
service budget are unchanged; no earlier source pair's run is attributed to
this candidate.

```sh
python3 -B -m unittest -v hia.tests.test_worker_ingress_consumer_v7
python3 -B -m hia.platform.worker_ingress_consumer_v7.qualify \
  --output /tmp/trnm-eight-owner-qualification \
  --target-dir /tmp/trnm-eight-owner-target
```

Use fresh output and target directories outside the source checkout. This
component does not retire the Rust Worker package, establish whole-chain HIA
completion, satisfy the production service budget or activate production.
