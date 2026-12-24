# Complete Ack records in the ordinary Worker

This additive source composition selects complete Ack record reads beside the
same eight native owners used by v7. It preserves the original Worker and its
complete test roster, every native object, the Cargo graph and the lockfile.
Actual qualification of the new reference/candidate pair remains required.

## Explicit selection and unchanged native owners

The feature is `worker-composed-native-v8-candidate`. Set only
`TRNM_WORKER_COMPOSED_NATIVE_PROFILE` to
`private-v6-ingress-v3-replace-v2-flush-v1-lock-v1-ack-v2-log-v2-ack-lookup-v2-records-v1`.
The selected build rejects conflicting profiles and requires the pinned compiler,
Rust toolchain and `x86_64-unknown-linux-gnu` host/target.

The transform produces 22 effective sources and 18 package artifacts: 40 changed
paths, consisting of seven modifications and 33 additions. Its inverse must
recover the seven original files byte for byte. The actual source-pair proof
binds every source and artifact without a self-hash claim for generated bindings.

All eight archives retain 47 native objects and 114 disjoint strong globals.
The existing typed Ack entry is already part of the lookup archive. Complete
record reading introduces no new archive, decoder, native syscall image or File
cache. The exact frozen lookup boundary and Worker adapter are preserved as
prefixes and each gains one `records` child module. Record, accepted-set and
membership factories share the existing unique lookup Rust gate. Ack/Log append
continues using its distinct existing gate and one shared append implementation.

## Original read, independent oracle and consumer behavior

The selected `load_ack_records` executes the complete native typed read, then
copies every original AckRecord field into the existing Rust interface. The
unchanged `persisted_ack_hashes_for_task` and its two flush callers consume that
complete result. Full read and decoding therefore still precede reverse task
selection, normalization or early completion of the hash pair. The complete
caller contract is in [the records boundary](../worker_journal_ack_records_v1/README.md).

The new independent reference module contains the exact original private
`load_ack_records` body together with the original `load_acked`, `is_task_acked`
and test-only persisted resolver. Their lexical calls resolve to the local
original reader. They never import the selected main `load_ack_records`.
The original resolver and hash normalizer remain unchanged Rust operations;
this increment does not claim that those algorithms or the entire Worker have
been rewritten. A concrete failure comes from the actual sealed failed read,
with no path reread, synthetic JSON witness or silent successful fallback.

## Complete qualification

The reference must pass all 390 original unit tests and both original five-test
integration suites. The candidate must pass all 451 unit tests and those same
integration suites. Its 61 additions preserve all 53 v7 additions and add eight
complete-record regressions. Both actual checkouts must pass formatting and
strict Clippy under the pinned toolchain. The existing eight native inspectors
examine the same unchanged final Worker ELF and its unique gates.

Cold package construction retains the separate 900-second bound. Worker runtime
retains 1200 seconds for its complete unit roster and 60 seconds for each original
integration suite. Service budgets and all prior failed observations remain
unchanged. A v7 or earlier source pair's runtime is not a result for v8.

```sh
python3 -B -m unittest -v hia.tests.test_worker_ingress_consumer_v8
python3 -B -m hia.platform.worker_ingress_consumer_v8.qualify \
  --output /tmp/trnm-complete-ack-qualification \
  --target-dir /tmp/trnm-complete-ack-target
```

Use new directories outside the source tree. These commands do not imply a PASS
until their actual complete reports and unchanged source intervals are checked.
No Rust package retirement, complete-chain qualification or production activation
is claimed by adding this source composition.
