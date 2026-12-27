# V11 request-observation checks with the retained release libraries

**39 distinct V11 methods** passed in individual libtest invocations.
The original named-test reader accepted each transcript independently.
Four further process runs at 1, 4, 4 and 1 test threads passed the same
39 methods. These invocations give repetition under two thread settings.
The registry contained 1,704 names. This is a local check of the
request-observation module only.

## Why this build has a separate identity

A fresh default Node build on the clean V11 source with
`cargo test --locked --offline --no-run --message-format=json-render-diagnostics --lib -p trnm-pon-node`
returned 101. The local Cargo cache lacked the archive for libc 0.2.184.
The existing source directory alone did not let Cargo finish the step.
That build remains unsuccessful. No lockfile or upstream code was changed.

The fallback used rustc 1.95.0 to compile the V11 Node test crate
directly. The 21 direct external rlibs were identified using the local
Cargo fingerprint records for the exact prior
[default release executable](../v10b_original_cpu/README.md).
The [driver](compile_test.py) checks the source tree, prior executable
digest, lockfile identity, three changed Rust workspace paths, and
the dependency bytes before and after compilation. The retained build
record contains the file digests and flags. Fingerprints are local
lookup keys. These checks do not establish independent compiler or
dependency provenance. The test crate has optimization level 1, debug
assertions and overflow checks enabled. Its dependencies have their
prior release profiles. A fresh Cargo build, release-profile acceptance,
full V11 workspace, alternative architectures and hosted CI are still
separate requirements.

## Source and observations

The V11 change in [request_observation.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/request_observation.rs#L2665)
observes a completed copy in the test while the task owner is still
held. A test thread previously polled a brief row lock. Its new
[snapshot helper](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/request_observation_snapshot_tests.rs)
sends a single copy notification. The selected registry includes
the revised method and the three snapshot-lock controls. The measured
pass applies to these executions. It supplies no all-schedules argument
and grants no consensus, transport or release authority.

## Recheck

Run `python3 -B test_snapshot.py` from this folder. Append
`--source V11` with the clean checkout to run the original first-party
reader on each retained transcript. See [the full checkout](../v11_source_checkout/README.md)
for independent source checks. On a matching Linux x86-64 setup with
the specified V10b Cargo release folder, regenerate fresh artifacts
outside both checkouts using

```sh
python3 -B compile_test.py V11 PRIOR_RELEASE NEW_BUILD
python3 -B run_checks.py V11 NEW_BUILD NEW_OUTPUT
```

The exact historical version of the Cargo fingerprint index is required
for the recorded join. A different toolchain can require different
metadata. The binary digest, registry order, process times and schedule
can vary. [build.json](build.json) and [tests.json](tests.json) preserve
the observed run. In particular no failure was changed into a success.
