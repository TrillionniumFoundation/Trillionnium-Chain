# Complete original `accept_bundle` reference

This additive reference calls the unchanged public
`PqReleaseAuthorityV1::accept_bundle` in a freshly built, complete original
`trnm-release-bundle` crate. It also transports the ordinary `accept`, root
rotation, bootstrap, and recovery requests in the reviewed normal corpus.
The original Rust crate owns all signature verification and business decisions.
The observer contains typed transport and result projection only.

The source proposal and its input conversion have an independent evidence scope.
The composition binding deliberately keeps
`fresh_original_compilation_observed=false` and
`full_original_differential_passed=false`. These are generated-source claims,
not mutable execution receipts. Actual `build` and `observe` commands produce
separate receipts in fresh external directories. A successful ordinary original
observation is still not a candidate differential or a complete test-suite run.

## Files and responsibilities

| File | Responsibility |
| --- | --- |
| `compose_reference.py` | Bind two retained transport sources and reproduce the observer with the exact formatter. |
| `reference.rs` | Decode typed inputs, call complete original public APIs, and expose their returned values and public owner state. |
| `reference-source-binding.json` | Record transport-source identities, unformatted/formatted observer identities, and exact rustfmt provenance. |
| `corpus.py` | Admit an input-only schema and convert raw fixture transport to the observer's JSONL requests. |
| `run_reference.py` | Export and verify complete original sources, build the real feature graph, link the observer, and retain an ordinary execution interval. |

## Exact source and dependency domains

The genuine original anchor is
`017149cc83a910426d39eda5f1e63e515c7e8e2f`. The source export includes every tracked
file in `trillionnium` and `config/pon`: 1,830 files under the unchanged complete
Git inventory. The retained `release_unsigned_full_v1/run_reference.py` export
helper must have SHA256
`f49befbbefd798ba1dae2b33e78cbc5ab577eb7d6f8c4da11c2e733242a26639`.
It archives the two exact commit subtrees separately and checks their original
blob bytes, executable mode, complete roster, single-link source ownership, and
the full original Cargo lock. Replacement and grafted history are refused.

The producer may also contain a newer HIA implementation. Its current `config/pon`
plan pin is not substituted for the original config tree. Both reference source
roots come from the fixed original Git objects. This runner does not modify any
original Rust file or old qualification result.

The actual build is equivalent to:

```sh
cargo build --locked --offline --no-default-features --features pq-root-v3 \
  --lib -p trnm-release-bundle --manifest-path ORIGINAL/trillionnium/Cargo.toml \
  --target-dir FRESH_TARGET --message-format=json
```

The original 28-package workspace metadata is collected with the corresponding
feature selected. The existing original `registry_inputs` gate authenticates
every active registry source against the checksum of its original locked
`.crate` archive before and after compilation and observation. It retains the
real archives; there is no replacement vendor graph or projected lock.

The Cargo JSON artifact graph retains every actual emitted artifact, including
coexisting dependency versions. It binds each target to the original metadata,
manifest, source path, features, profile, and artifact bytes. The required
release, crypto, protocol, serde_json, hex, OpenSSL, OpenSSL-sys, and ML-DSA
libraries must be present and individually unambiguous. The release library
must be freshly compiled with exactly `pq-root-v3`. The observer links the
actual release, serde_json, and hex rlibs with `rustc --extern`; dependency
resolution uses the same fresh target directory. Cargo's normal artifact hard
links are admitted without relaxing original source ownership checks.

Rust remains the exact 1.95.0 compiler at commit
`59807616e1fa2540724bfbac14d7976d7e4a3860`, with its paired Cargo and the original
environment/configuration guard. The runner retains the actual runtime DSO
inventory and verifies it again during observation. It does not require an old
crypto or release qualification to be marked PASS as a substitute for this
build. The original feature genuinely enables its OpenSSL dependency; actual
compilation and linking decide whether the available platform satisfies it.
No signing provider or signature acceptance stub is inserted. The unchanged
original verifier uses its original RustCrypto implementation on the supplied
signatures.

## Reproducible composition

`--rustfmt` is mandatory. The formatter must be the real executable with SHA256
`56b31ad3ec8fe0277a2884a189e243b8f04e9b48e5fd22e547c1516c5f8fd34c` and version
`rustfmt 1.9.0-stable (59807616e1 2026-04-14)`.

The composer uses stdin/stdout in a fresh temporary directory with an explicit
configuration containing only `edition = "2021"`. A second formatting pass
must be byte-identical, stderr must be empty, and the formatter must retain its
identity. Machine-specific formatter and temporary paths are not embedded in
the generated binding. Existing transport files remain unchanged.

```sh
python3 -B hia/platform/pq_release_bundle_v1/compose_reference.py \
  --source-root /absolute/producer \
  --output-root /absolute/observer-source \
  --rustfmt /absolute/pinned-toolchain/bin/rustfmt --check
```

The composed bundle decoder is copied only from the existing unsigned observer's
typed input codec. The refusing unsigned signature callback and its `main`
function are excluded. Original crate business-function extraction is not used.

## Input-only corpus

The reviewed ordinary corpus has schema
`trnm.pq-release-bundle-normal-inputs.v1` and SHA256
`f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3`.
It contains an initial root, provisioned root pin, initialization time, and nine
raw input rows: five bundle acceptances, two ordinary releases, one root rotation,
and one recovery. The adapter prepends one bootstrap request, producing ten
requests in original order.

`corpus.py` admits exact field sets. It does not accept candidate `result`,
`state`, projection, status, or verification fields. It preserves root and bundle
bytes, key IDs, signature bytes and order, event IDs and order, and observed
times. `RLPMETA1` conversion copies the 184-byte typed record into the original
public metadata fields, preserving the optional previous content and rollback
Boolean. It computes no digest, signing message, quorum, expected result, or
owner transition. The original Rust method constructs its own signing message.

The recovery checkpoint is a separately supplied field of this input-only
corpus. The adapter passes it unchanged to `recover_pinned`; it does not read a
candidate's output to derive the pin. Recovery references the earlier raw
events and preserves their original order. The recovery observation does not
replace the live owner. As in the original API, replaying release metadata
restores authorization state; it does not re-verify bundle contents or installed
artifact bytes.

## Build and ordinary observation

Keep all output and temporary paths outside source trees. Use fresh source and
target directories for this feature build. An already authenticated Cargo
registry cache can be reused after any other active qualification has finished;
its source/archive identities are checked again by this runner.

```sh
python3 -B hia/platform/pq_release_bundle_v1/run_reference.py build \
  --producer /absolute/producer \
  --commit 017149cc83a910426d39eda5f1e63e515c7e8e2f \
  --rustc /absolute/pinned-toolchain/bin/rustc \
  --rustfmt /absolute/pinned-toolchain/bin/rustfmt \
  --cargo-home /absolute/original-cargo-home \
  --tmpdir /absolute/evidence/pq-original-tmp \
  --output /absolute/evidence/pq-original-build

python3 -B hia/platform/pq_release_bundle_v1/run_reference.py observe \
  --build-json /absolute/evidence/pq-original-build/result.json \
  --corpus /absolute/input-only/corpus.json \
  --corpus-sha256 f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3 \
  --output /absolute/evidence/pq-original-normal
```

Build timeout is 600 seconds, linking 60 seconds, and ordinary execution 300
seconds. Each command retains stdout, stderr, argv, input/tool identities,
elapsed time, and exit status. A timeout terminates its process group. Failed
attempts keep their own evidence and require a new output directory for a retry.
These process deadlines are not a service-memory or performance qualification.

The normal observer retains all ten actual JSONL responses and a parsed
`observations.json`. Bundle success projects all 168 V0 bytes followed by the
80-byte verified release observation; ordinary success projects 80 bytes.
Owner observations include actual checkpoint, root digest, generation, four role
versions, and four current contents. Before and after the run, the driver
rechecks all original source files, registry inputs, tool and observer bytes,
the complete artifact graph, actual executable, and runtime dependencies.

The output is suitable for a subsequent comparison with separately retained HIA
observations. This command does not ingest those candidate observations and
does not mark that comparison complete. Full owner limits, original failure and
unwind equivalence, crash persistence, all original crate tests, whole runtime
retirement, and production activation remain outside this ordinary reference
scope. No historical HOLD, malformed-payload experiment, panic reproduction,
or executable mutation is part of either command.

## Compare the retained actual observations

`compare_normal.py` compares the input-only original API run with the separately
retained native normal run. It binds the original build, executable, artifact
graph, registry intervals, input transport and observer sources. For the native
side it binds the actual shared image, all seven complete compiled HIA sources,
the component graph and every captured source input. Included HIA functions are
checked through those complete compiled units and their input closure.

```sh
python3 -B hia/platform/pq_release_bundle_v1/compare_normal.py \
  --producer /absolute/producer \
  --original /absolute/evidence/pq-original-normal \
  --original-build /absolute/evidence/pq-original-build \
  --native /absolute/restored-native-normal \
  --output /absolute/evidence/pq-normal-comparison
```

The native evidence root contains `observations/result.json` and
`native/selfhost/build.json`, the shared library and each phase's `source.hepta`.
The retained normal archive supplies this layout. A checkpoint copy of the
original build and normal output may also be used if its admitted file contents
match the original execution receipts.

The comparison covers the five actual 248-byte bundle return values and ten
public states: initialization followed by the nine corpus events. Rotation and
the eight-event recovery are included. The original native runner did not retain
the two ordinary accept return projections, so those two calls contribute only
their actual public states. The independently computed expected fields in the
native report are not treated as captured return bytes.

The [retained original API observation](../../qualification/pq-release-bundle-v1/original-api-acc7/README.md)
records the completed build, actual calls and comparison, including the first
comparison's source-path mapping failure. The comparison runs no verifier and
does not rewrite either execution report. A normal-corpus match does not close
the complete original test suite, prepared work, owner lifetime, service or
retirement gates.
