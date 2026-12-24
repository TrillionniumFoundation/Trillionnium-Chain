# Ordinary Worker private, ingress and CAS HIA composition

This additive selection combines the retained private-submission v6 owner,
ingress snapshot v3 reader and complete replacement v2 transaction in one
ordinary Worker. The common source, Cargo, runtime and evidence gates remain
those described in the [previous composition](../worker_ingress_consumer_v1/README.md).
The producer preserves the four original Worker files, frozen private binding,
original ingress v3 and replacement v1 sources, Cargo lock and earlier qualifiers.

The selected `save_ingress_snapshot` lends all 22 original fields and the five
optional provenance fields to the native encoder. Full-width `u128`, `u64` and
`i32` values, absent options and present empty strings remain distinct. One
native operation performs encoding, snapshot locking, raw reading, raw-byte
digest comparison and atomic publication in the original order. It does not
decode the current journal as typed JSON. A stale snapshot does not overwrite
the file; an error after rename can leave the new file visible, as in the
original transaction. The caller's records and read digest remain unchanged.

## Explicit selection and binding

Only the separately materialized candidate uses this profile and feature:

```sh
TRNM_WORKER_COMPOSED_NATIVE_PROFILE=private-v6-ingress-v3-replace-v2 \
  cargo build --locked --offline --manifest-path trillionnium/Cargo.toml \
  -p trnm-worker-agent \
  --features worker-composed-native-v2-candidate
```

The transform binds 13 effective source files and eight generated artifacts:
the manifest, binding, three archive hex files and three linker scripts. Its
complete inverse recovers the exact four original files. The real candidate
commit therefore has exactly 21 changed paths: four modified originals and
17 additions. Original and effective identities remain separate; the generated
binding is covered by the final Git/source qualification without a self-hash.

The selected Worker uses an exact derived journal module. The replaced Rust
`encode` and `replace` functions and their `Serialize` import remain enabled for
tests and unselected builds. The original journal file stays byte-identical.
This closes selected non-test unused-code diagnostics without a lint suppression.
The complete inverse checks the derived module against its pinned original,
and all original runtime tests still execute.

The fresh component manifests supply the complete member and global rosters.
The current native composition has 19 private, six ingress and four replacement
members, with 43, 17 and 14 disjoint globals respectively: 29 members and 74
globals in total. Replacement counts are derived from its actual manifest.
Every archive is linked whole, every native global is retained and each exact
section script is applied. A real partial link also checks the frozen Ack
archive. All three complete native inspectors examine the same development,
test-profile and unit-test Worker ELF, including relocated code, embedded
images, symbols, host imports and permissions. Old profiles stay unset; mixing
profiles or selecting another host/target is rejected by the build contract.

## Complete qualification

From a clean committed producer with the pinned HIA compiler and Rust 1.95.0:

```sh
bash scripts/project-preflight.sh
python -B -m hia.platform.worker_ingress_consumer_v2.qualify \
  --output /absolute/fresh/worker-cas-evidence \
  --target-dir /absolute/fresh/worker-cas-target
```

| Actual source domain | Worker units | Bounded flush | Private stdio |
| --- | ---: | ---: | ---: |
| Original | 390 | 5 | 5 |
| Private, ingress and CAS selection | 412 | 5 | 5 |

All previous 404 selected unit tests remain, with eight additional save tests.
They compare real original/native results, typed field transport, raw-only CAS,
error types and precedence, capacities before filesystem effects, persistent
locks, genuine concurrent CAS and post-rename failure. Tests also replace and
unlink the failed path while a genuine UTF-8 loan remains live. Unit and
integration deadlines remain 1,200 and 60 seconds respectively. Complete test
names, outcomes, source intervals, locked dependency bytes, formatting and
strict all-target Clippy remain required; shared failures never become PASS.

A UTF-8 failure owns the immutable allocation from that same actual read after
the source File and snapshot lock have been released. The real `Utf8Error` is
constructed while borrowing those bytes and then outlives checked release.
Ordinary I/O, rustix and semantic errors preserve their original concrete shape;
entropy errors retain the original formatted owned-string representation.
No failure reopens the journal or selects the original Rust save as a fallback.

Allocation growth/failure, panic/unwind, poisoning, protection or cleanup refusal,
backtrace locations and error-construction timing remain explicit unqualified
boundaries. A release refusal retains the token for checked retry; a refused
destructor release can leak the mapping. This candidate does not retire a Rust
package, complete the whole Worker or chain rewrite, or activate production.
