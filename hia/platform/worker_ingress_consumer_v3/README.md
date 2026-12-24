# Ordinary Worker private, ingress, CAS and flush composition

This additive selection combines four separate native owners in the ordinary
Worker: private submission v6, ingress snapshot v3, replacement v2, and the
pure ingress flush update. It retains the source, dependency, runtime and
failure controls of the [private/read/CAS composition](../worker_ingress_consumer_v2/README.md).
Previous qualifiers and their observations remain unchanged. No result from an
older source pair establishes acceptance for this selection.

The flush owner computes the state transition and complete record replacements.
The existing Rust adapter transports the original 22 fields and five optional
provenance fields through the typed boundary. Snapshot reads and durable CAS
saves remain with the separately selected ingress and replacement owners.
Successful mutation leaves the read digest unchanged; missing tasks and state
errors retain the original snapshot. Durable acknowledgement ordering remains
part of the actual retained Worker tests.

## Explicit source and artifact selection

The new source, package and qualification namespaces are:

- `trnm.worker-private-ingress-replace-flush-source.v3`
- `trnm.worker-private-ingress-replace-flush-package.v3`
- `trnm.worker-private-ingress-replace-flush-qualification.v3`

Only the separately materialized candidate selects this profile and feature:

```sh
TRNM_WORKER_COMPOSED_NATIVE_PROFILE=private-v6-ingress-v3-replace-v2-flush-v1 \
  cargo build --locked --offline --manifest-path trillionnium/Cargo.toml \
  -p trnm-worker-agent --features worker-composed-native-v3-candidate
```

The complete transform has 14 effective source files and ten generated
artifacts: a manifest, its binding, and separate archive hex/linker-script pairs
for private, ingress, replacement and flush. A genuine selected commit changes
exactly 24 paths: five original files are modified and nineteen files are added.
The five originals are the four existing Worker originals and
`src/native_ingress_flush_update.rs`. The complete inverse recovers all five
exact original byte strings. The flush adapter's existing body and regression
tests remain unchanged apart from the explicit boundary import selection.

The derived `worker_journal_cas_v2.rs` keeps the original Journal file unchanged.
Its two original encode/replace functions remain compiled for tests and for
the unselected Rust path. The normal CAS candidate selects the native owner
through explicit configuration, with no lint allowance or suppressed warning.

Original and effective hashes have separate meanings. The candidate must match
every effective source and every unchanged original input. Its five recovered
original identities must also equal the separately recorded reference values.
The frozen private admission and its old input hashes retain their original
meaning. The generated binding is covered by the real final Git/source domain;
it does not claim to hash itself.

## Complete native construction

The actual component manifests provide four disjoint global rosters and member
counts. This version requires 19 private, six ingress, four replacement and one
pure flush member: 30 objects and 75 globals. The pure flush member exports
`trnm_worker_ingress_flush_update_hia_v1`. Counts are read from actual native
construction, reconciled with the full component rosters, and checked against
the explicit versioned selection.

Every selected archive is linked whole and each exact linker script is applied.
The construction retains the real frozen-Ack compatibility check. All four
native inspectors examine the same development Worker, test-profile Worker
and Worker unit-test executable. The complete global and public rosters must
match the actual composition manifest. Original Workers must contain none of
the selected native globals. Host dependencies, image permissions, relocated
native text and the absence of selected private DSOs or runtime search paths
remain required by those inspectors.

## Full qualification and retained tests

From an actual clean committed producer with the pinned HIA compiler and Rust
1.95.0, use fresh separate evidence and Cargo target directories:

```sh
bash scripts/project-preflight.sh
python -B -m unittest hia.tests.test_worker_ingress_consumer_v3 -v
python -B -m hia.platform.worker_ingress_consumer_v3.qualify \
  --output /absolute/fresh/worker-four-owner-evidence \
  --target-dir /absolute/fresh/worker-four-owner-target
```

| Actual source domain | Worker units | Bounded flush | Private stdio |
| --- | ---: | ---: | ---: |
| Original | 390 | 5 | 5 |
| Private, read, CAS and flush candidate | 418 | 5 | 5 |

The previous 22 additions remain: eight private, six ingress-read and eight
CAS-save tests. Six existing tests in the original flush adapter become active
under `flush_submission::native_ingress_flush_update::tests`. They cover the
terminal transition/error relation, all fields and optional provenance values,
absent versus empty values, no matching task, first-error order and long error
display, and durable acknowledgement before a state-update failure.

The gate obtains and executes every actual test name without filtering. It
checks the exact 390-to-418 roster relation and both complete five-test
integration suites. Unit and integration deadlines remain 1,200 and 60 seconds.
Both phases must pass independently; equal failures, incomplete output, a
timeout or an unsuccessful phase cannot become acceptance.

Qualification also requires the locked 28-member Cargo graph, unchanged
registry and lockfile bytes, noncached ordinary and test builds, complete
workspace formatting, strict all-target Worker Clippy, real source commits,
and unchanged producer/reference/candidate/native intervals. The source-only
test wrapper checks source and outcome contracts; it does not execute native
code or establish full Worker acceptance.

This module defines an acceptance procedure. A PASS claim requires a completed
receipt for the actual same reference and candidate pair. It does not retire
Rust packages, qualify the whole Worker or chain as native, certify model
behavior, or activate production. Existing allocation, panic, cleanup, and
other unqualified boundaries of the retained component owners remain in scope
as limitations, without being relabelled by composition.
