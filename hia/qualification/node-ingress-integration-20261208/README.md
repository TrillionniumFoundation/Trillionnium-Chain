# Node authenticated ingress: merged-source qualification

**Local status: PASS for the actual classical request-authentication bridge.**
This integration starts from published commit
`f0fbe485d8fcb8385d419605f4cd77efcf1bdfb9`; the complete original comparison is
fixed at `a7d586f371f160b55bd31c90f03f67294acf6a5f`.
The [machine-readable report](report.json) records the precise scope, input
identities, actual jobs and all explicit artifact exclusions.

## What passed on the merged source

The mandatory consumer admitted three newly produced, complete source-bound
bundles before executing their Node binaries. Original used a fully equal,
independently reconstructed original-source cache and a real Cargo cache hit;
default and native used fresh current-source trees and actual new compilation.
The current compiled-source manifests are identical. All three retain the
original Node opt-level 3, debug level 2, debug assertions and overflow checks.

- 36 actual retained-method invocations, each one passed and none ignored.
- Each profile: 85 authentication, 11 real socket and 3 recovery observations.
  Every complete default/native record equals its original counterpart.
- All seven actual native fault methods.
- Four bundle-integrity, 21 inherited-environment, five Cargo-configuration
  and two actual ignored/zero-match libtest rejection controls.
- 100 unique native-worker PIDs: 88 request-image, eight I/O-fixture and four
  hang-fixture executions. This is not a count of successful signatures.
- 144 source/CI/integrity tests: all previous 129 retained, 15 added, none removed.
- Locked offline Cargo graph inspection, workspace formatting and strict
  workspace/all-target/all-feature Clippy.
- The six existing package-library suites: 814 passed, zero failed, 12 original
  ignored tests. This count does not represent every Node or workspace test.

The native producer uses the repository's actual fixed OpenSSL 3.5.9 helper.
Its source digest, fresh static build, real ML-DSA sign/verify/wrong-message
rejection and final backend identities were verified. Readelf confirms the
produced Node binary has no dynamic libssl/libcrypto dependency. This provider
preparation is not Node PQ transport qualification. The older V6 authoring
binary used the system dynamic libraries; its result keeps that separate scope.

## Implementation and retained observations

[The implementation and four-stage CI contract](../../platform/node_authenticated_ingress/INTEGRATION.md)
describe private owner input, full native metadata admission and mandatory
producer/consumer jobs. The authoring source is preserved unchanged in
[the V6 archive](authoring-v6-source-raw.tar.xz), with all 831 members independently
read and hashed in [its index](authoring-v6-members.json).

[The merged-source raw archive](merged-source-raw.tar.xz) preserves the fresh
builds, runtime observations, rejection controls, source manifests and genuine
039 whitespace failure. [Its complete member index](merged-source-members.json)
enumerates every retained file and exclusion. Two redundant final newlines in
the authoring README/qualifier were removed before fresh qualification; the
complete Python AST is unchanged and the original V6 files were preserved.

The three complete large Node executables remain in the exact operator bundle
paths recorded in the report and their original bundle manifests. They are
explicitly excluded from the compact Git archive, together with reproducible
Cargo/materialized-source caches and the provider build namespace. Full
successful executable bundles are mandatory artifacts of the four-stage hosted
workflow. No hosted PASS is inferred from these local observations.

## Remaining ownership

The feature remains disabled by default. The original socket, durable SQLite
replay, RPC dispatch and response-signing owners remain in use. Outbound
response verification, the entire native Node and production activation are
separate unfinished work. All 26 original packages remain, none is retired, and
all nine whole-chain gates remain OPEN.
