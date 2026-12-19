# Native release root and initial material owner

This Linux x86-64 SysV component implements the original release root message and
digest, independently pinned initial public-key preparation, and creation of a
fresh initial authority in the same process as the native PQ objects.

The source authority is trillionnium/crates/trnm-release-bundle/src/pq_release.rs
and pq_release/initial_root_material.rs. These are the project's binary release
APIs, separate from the JSON TUF message adapter. No TUF client, metadata-fetching
policy, activation path, or durable authority is supplied here.

## Implemented boundary

The C interface is in pq_release_owner.h; exact transport/error numbers are in
abi.json.

| Original operation | Native operation |
| --- | --- |
| PqReleaseRootV1::signing_message | trnm_pq_release_root_signing_message |
| PqReleaseRootV1::digest | trnm_pq_release_root_digest |
| PqInitialRootKeyMaterialV1::prepare_pinned | trnm_pq_release_initial_prepare_pinned |
| PqInitialRootKeyMaterialV1::matches_root | trnm_pq_release_initial_matches_root |
| PqReleaseAuthorityV1::bootstrap_pinned | trnm_pq_release_bootstrap_pinned |
| PqReleaseAuthorityV1::bootstrap_pinned_with_material | trnm_pq_release_bootstrap_pinned_with_material |
| Fresh initial authority queries | root digest, checkpoint, generation, role version, current content |

An initial authority owns a complete root clone, its own initialization time and
checkpoint, and empty version/current/history/retired/event state. It shares only
immutable public-key preparation with matching material. Its C kind explicitly
identifies an **initial authority**. No exported operation accepts a release,
rotates a root, recovers history, checks current authority after events, or
activates an artifact. Those subsequent original operations remain open.

## Native business and linking

The delivered owner object is emitted by owned_emitter.hepta executed through the
fixed native compiler. authoring/generate_owner.py derives that source from the
independent assembly reference. Every build requires exact equality between the
actual HIA-emitted ELF relocation object and an independently assembled reference.

The owner links the unchanged actual native PQ objects from pq_auth/build_owned.py.
Every key is prepared by the real trnm_pq_verifier_from_pinned_spki function. No
caller-provided success bit, prevalidated key list, callback policy, or host
verifier substitutes for it.

Root hashing calls the native HIA SHA-512/SHA-256 bodies with their real ABIs.
SHA-512 mode zero includes both a mode word and a positive chunk-size word.
SHA-256 returns 32 on success; the owner normalizes that exact result. No Python
or Rust process participates in runtime business decisions.

The shared image has 75 exported symbols: 55 existing PQ exports and 20 release
exports. It depends on libc allocation/copy/free primitives, and does not make
the syscall-only or no-libc claim of other standalone components. There are no
OpenSSL business calls in this native image.

Fixed declarations and assembly-time checks bind the original domain lengths.
Independent object inspection rejects unintended absolute memory operands,
preserving a regression check for the concrete forward-constant/addressing error
found during development.

## Validation order and identity

The original checks execute in their original order:

1. Check the network, generation and expiry against the operation's time.
2. Check the offline role's threshold/count and prepare every offline verifier.
3. Require the complete set of four online roles.
4. Validate each complete online role before checking its IDs against already
   validated roles.
5. Encode the root and compute its digest.
6. For initial material/bootstrap, compare the independent pin, require generation
   one, and require an all-zero previous-root digest.

Message and digest operations use original time-zero validation. Preparation and
bootstrap each use their supplied trusted initialization time. Material does not
save its preparation time as a later authorization result.

Matching material compares the complete canonical root and its independent pin.
Bootstrap with matching material still re-encodes the root, recomputes SHA-256,
checks the initial pin/generation/previous-root conditions and calculates a fresh
checkpoint for that call's time. A mismatch preserves complete malformed-root
error order, returning RootPin for an otherwise valid different root. An expired
root cannot become current by reusing earlier preparation.

The root message preserves the 29-byte original profile, including its terminal
NUL, and the separately appended zero byte. That prefix and a 64-byte SHA-512 digest
make a 94-byte message. Its root digest is SHA-256. The checkpoint binds the original
checkpoint domain, empty previous checkpoint, this call's time, message length
and actual message.

The original limits are 16 keys per role and five roles, at most 80 actual
prepared verifiers. A maximum valid RLR1 root has 161,270 bytes. This describes a
valid root; the typed constructor does not introduce a smaller content limit on
malformed values before original validation.

## Typed transport

RLR1 represents already typed original fields and canonical BTreeMap ordering.
It is a local C transport, not a network format or proof of trust.

| Field | Encoding |
| --- | --- |
| Tag | 8 bytes: RLPROOT1 |
| Network ID | 32 bytes |
| Generation, expiry | two little-endian u64 values |
| Previous-root digest | 32 bytes |
| Offline role | threshold u16, key count u64, then key rows |
| Online roles | count u64, then ascending role tag 1..4 and role encoding |
| Key row | key ID 32 bytes, SPKI length u64, then exact SPKI bytes |

Key IDs must be strictly increasing unsigned lexicographic bytes within each
map; role tags must be strictly increasing. Duplicate/unsorted entries, truncated
or overflowed extents and trailing bytes are typed-transport refusals. Empty key
maps, zero thresholds or malformed SPKI may be structurally valid typed inputs
and receive original business errors later.

## Ownership and errors

Every operation borrows its inputs for the call. The root constructor copies
incoming bytes. Message/digest results and error text own separate allocations.
Material owns a root clone and a reference-counted map of real PQ verifier owners.
Each initial authority owns another root clone and its own state while sharing
that immutable map. Final map release drops every verifier exactly once.

Status zero may return a business-error owner; callers must inspect the kind.

| Code | Original error |
| --- | --- |
| 1 | InvalidThreshold |
| 2 | InvalidKey |
| 3 | InvalidRoot |
| 4 | MissingRole |
| 5 | CrossRoleKey |
| 6 | RootPin |

Nonzero ABI status returns null: 103 allocation refusal, 104 invalid C argument
or typed transport, 105 internal native refusal. Display text remains owned and
readable after its originating business-error object is dropped.

Views expire when their owner is dropped. Handles must be live values from the
documented owner family. Immutable root/material borrows may be shared by threads;
destruction requires exclusive custody. Arbitrary/stale pointers and racing
mutations are outside the C contract. Allocation-failure parity, complete erasure
qualification and constant-time claims remain open.

## Qualification

A native build alone does not establish original equivalence. qualify.py and
hia/tests/test_pq_release_owner.py require this complete chain for a PASS:

- The full original crypto gate: 343 tests, two doctests, complete original targets,
  format/Clippy, retained executables and raw streams.
- A fresh native PQ build and release build, actual compiler streams, exact source
  inputs, independent object equality, exports and image hashes.
- 80 actual ephemeral public keys and a fixed 143-case public-method corpus:
  complete 5-by-16 roots, SPKI lengths, thresholds/counts, role separation, missing
  roles, pins, time boundaries and compound original error precedence.
- The complete unmodified release crate with all features and all targets, every
  emitted test binary's full listing/execution, doctests and strict Clippy.
- A fresh public Rust caller with rustfmt, -D warnings and Clippy against the real
  retained dependency graph. It contains no rewritten release decisions.
- The native caller on the identical corpus, complete observation comparison and
  independently specified original error-order checks.
- Fourteen normal control groups: 107 short extents, 45 other transport refusals,
  ordinary C11/C++ consumers, eight threads creating 32 fresh authorities and
  independent owner lifetimes after root/material/pin storage is released.
- Ten actual native emitter controls and 21 source/evidence/receipt controls.
  These alter copied evidence, never runtime process state. Missing/reordered
  results, an incorrectly accepted expiry on both sides, failed compiler stages
  and absolute-address operands are refused.

All observation streams and compiler/test output are retained. Tests do not install
seccomp filters, use ptrace, inject signals or impersonate kernel results. Failed
or timed-out stages remain failed with their original limits recorded.

The original graph is fresh by default. Reuse requires an explicit complete crypto
qualification, original source repository and actual target. It still builds/runs
the complete release crate and fresh public caller, and retains the actual rlibs
and native archives. A missing historical rlib is a hard failure.

### Running

Set the pinned repository HIA environment plus:

- HIA_PQ_RELEASE_RUST_BIN: actual Rust 1.95.0 tool directory.
- HIA_PQ_RELEASE_PROVIDER_ENV: bound original OpenSSL 3.5.9 provider environment.
- HIA_PQ_RELEASE_OWNER_EVIDENCE: fresh absolute evidence directory.

~~~sh
python3 -B -m unittest hia.tests.test_pq_release_owner -v
~~~

For explicitly authorized reuse also supply all three:
HIA_PQ_RELEASE_OWNER_FULL_ORIGINAL,
HIA_PQ_RELEASE_OWNER_ORIGINAL_REPOSITORY and
HIA_PQ_RELEASE_OWNER_ORIGINAL_TARGET. Output survives success and failure.

Successful qualification closes only this initial root/material/authority boundary.
Release acceptance, rotation, replay, current authority, durable storage,
application integration and whole-chain migration remain separate work.
