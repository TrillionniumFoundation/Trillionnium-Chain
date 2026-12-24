# Actual Node authenticated-ingress HIA bridge

The optional `hia-classical-auth-native` Cargo feature connects the existing
`trnm-pon-node` classical authenticated TCP server to the complete
[HIA request verifier](../../src/transport/authenticated_request.hepta).
A successful native signature check is required before the owner constructs
its private `VerifiedAuthenticatedRequest`. A failed native execution or
refusal ends authentication.

The real TCP connection, current Settings, private server identity, allowlist,
SQLite replay transaction, application dispatcher and response signer remain
owned by the retained Rust Node. This component closes their authentication
call boundary. It does not claim an independently native Node daemon, native
SQLite replay owner, PQ authentication, deployment or production activation.

## Target boundary

The fixed verifier is qualified for Linux x86-64. With the feature enabled on
other targets, Node's unrelated storage/history code remains compilable, while
constructing an authenticated server, entering an authenticated listener, or
requesting authentication returns `AUTH_NATIVE_UNSUPPORTED_TARGET`. The existing
CLI reaches this refusal before listener binding. No unsupported path returns
a verified request or selects the Rust verifier. The native adapter's own
compile-time guard and embedded ELF remain unchanged. See the explicit
[target contract](INTEGRATION.md#target-availability) and retained four-stage
qualification requirements.

## Actual call path

The retained
[ingress implementation](../../../trillionnium/crates/trnm-pon-node/src/ingress.rs)
reads a length-prefixed frame using its existing absolute request deadline.
For the enabled feature it calls
[the private bridge](../../../trillionnium/crates/trnm-pon-node/src/ingress/hia_classical_auth.rs)
with that frame, its current Settings, its existing `AuthenticatedServer`,
and the same progress/deadline closure.

The bridge preserves the original typed-deserialization, canonical-wire,
schema and allowlist error order, then checks the current classical account
scope. It encodes only the owner's public network/parameter/genesis digests,
generation, server public key, sorted allowed peers and actual wire bytes.
No signing key leaves the owner. The caller cannot choose a verifier program,
supply a successful-verification boolean, or replace the Settings or allowlist
through a wire field.

The fixed HIA image independently validates the complete owner configuration
and request, canonical JSON, full original hash domains, session, replay nonce
bounds and strict Ed25519 equation. On success, the bridge verifies every
returned metadata byte against the held wire and typed request before
constructing the private request capability. Three original domain hashes are
recomputed in Rust solely to bind that metadata. This implementation therefore
retains Rust typed parsing and metadata binding; its admission decision requires
the actual HIA signature-verification path.

The existing owner then performs `begin_authenticated_dispatch`, dispatches
the real `head`, `submit`, `history`, `confirm` or `confirm_many` operation,
signs the actual response, and records its durable terminal replay result.
Repeated requests receive the same stored response bytes. Conflicting requests
under the same nonce use the existing refusal path. No protocol domain,
stored schema or RPC meaning changes.

A repository call-site audit found no retained production Node call using
`RelayAuthEnvelope` or `RelayAuthVerifier`. Relay's separately qualified
value/preflight/history methods are not substituted for this authenticated
request protocol.

## Fixed code and owned process inputs

The crate embeds
[authenticated_request.elf](../../../trillionnium/crates/trnm-pon-node/src/ingress/native/authenticated_request.elf)
as literal bytes, with no build-time image environment variable and no runtime
path selection. Its identity is:

| Property | Value |
| --- | --- |
| Size | 450,102 bytes |
| SHA-256 | `e6fe02777eb822389bbba499c90fc8bef3fe2a6978e119ba1499b758a9457dd7` |
| Platform | Linux x86-64, little endian |
| Native compiler | The repository's pinned HIA compiler and qualification binding |
| Request body | Existing complete-frame limit of 2 MiB |
| Returned capture | 520 bytes: return word, 384 metadata bytes, 128 unchanged canary bytes |

The bridge checks the embedded size and SHA-256 before creating the executable
owner. It seals an anonymous executable memfd against writes, resize and mode
changes and holds that descriptor. Each call creates separate sealed public
input and private output/error descriptors. Execution resolves the held
descriptor through `/proc/self/fd`; no mutable application path chooses code.
The worker receives an empty environment and no private signing key.

The image comes from the existing captured-frame HIA emitter. Its bounded
stdin reader, protected mappings, pure verifier call and output writer now
execute as a finite child of the actual Node request owner. The child does not
own a listener or persist between requests. The retained Rust host owns this
process boundary and its system calls.

Normal Cargo default, `--all-features`, documentation and Clippy commands do
not need an image environment variable. The separate mandatory qualification
rebuilds the request image from the exact selected HIA function closure using
the pinned native compiler and HIA emitter. It requires full byte equality with
the embedded artifact and the declared identity. Merely compiling the crate
does not establish that source-rebuild result.

## Deadline, failure and cleanup behavior

The bridge invokes the original progress closure before spawning, throughout
execution, after process exit and immediately before returning a verified
request. The original absolute deadline and owner stop condition remain
effective. A separate fixed 30-second worker ceiling also bounds direct
internal uses that do not have a socket deadline.

The bridge rejects a nonzero process exit, stderr output, short or oversized
stdout, damaged metadata, changed canaries and every native refusal. A refused
native result must leave the complete 512-byte capture untouched. On success,
the full 384-byte metadata is checked, including consumed lengths, operation,
nonce, generation, public context, payload and authority hashes, query count
and reserved words. Signature error formatting may use the original bounded
hex decoder; it never invokes a successful Rust signature-verification
fallback.

All ordinary returned error paths kill and reap a still-owned child. An
already reaped child is disarmed before its PID can be reused. Per-call file
descriptors close when their Rust owners leave scope. A panic also retains a
best-effort kill/reap path. Cleanup failures are explicit.

The fault tests observe actual child removal and descriptor closure on the
qualified host, including real HIA infinite-loop cancellation and deadline
expiry. They do not prove a universal hard cleanup latency when the operating
system cannot kill or reap a process. The explicit reap remains a blocking
operating-system operation in that situation. No production service latency
or PQ security claim follows from this development qualification.

The finite input profile includes all frames admitted by the retained socket
reader. Direct calls to the old private authentication helper with an envelope
larger than the socket's 2 MiB limit are outside this bridge's admitted profile.

## Independent original and current-feature qualification

[qualify.py](qualify.py) extracts the complete pre-bridge Rust and configuration
roots from Git revision
`a7d586f371f160b55bd31c90f03f67294acf6a5f`, together with exact required original
formal vectors and the original literal embedded-source closure. It verifies
each extracted Git blob and captures the resulting SHA-256 source manifest.
It does not take the current modified Rust authentication branch as the
independent original.

An append-only test module is added to each isolated copy of `ingress.rs`.
The same [qualification hook](rust_reference.rs) calls the actual private
functions, original signer, real TCP server, Node/SQLite owner, dispatcher and
response verifier. It does not copy the authentication or replay algorithms.

Three independent producer stages compile the real Node library-test profiles.
A fourth consumer stage admits their complete source-bound bundles before
executing any supplied binary:

1. The frozen original without the new feature.
2. The current candidate with default features.
3. The current candidate with all features, including the native bridge.

The actual Cargo artifacts must report Rust 1.95.0, the original package test
optimization level 3, debug assertions and overflow checks, the unchanged
dependency lock, and the targeted `serde_json` 1.0.149 default/std feature
profile. The whole-workspace JSON feature-unification profile is handled by
the repository's existing independent workspace gates. No compilation-profile
relaxation or alternate algorithm is used here.

Before creating build outputs, every stage explicitly refuses inherited
`RUSTFLAGS`, encoded Rust flags, compiler wrappers, `RUSTC_BOOTSTRAP`,
`CARGO_PROFILE_*`, target-specific compiler/linker settings and other Cargo
build overrides. Empty override values are also refused. Only the selected
canonical Rust compiler, private Cargo target, fixed one-worker setting,
disabled incremental compilation and standard derived compiler loader path
are controlled by this gate. Registry credentials and ordinary unrelated
environment values are not printed. The accepted environment contract is
recorded with the actual compiler identity.

The gate also rejects both Cargo configuration filenames, `config` and
`config.toml`, in the selected Cargo home and every directory where Cargo
searches from the actual compilation working directory to the filesystem
root. It checks planned compilation locations before creating output, then
checks the actual compilation locations before and after Cargo runs. Existing
files, directories and dangling symlinks all refuse this profile. Configuration
contents, which may contain registry credentials, are never read or printed.
Each producer records the exact checked paths and absence observations; the
consumer independently checks their complete expected path sets.

The consumer executes all twelve named retained authentication, account-scope,
frame-deadline, replay, socket and durable-outbox tests listed in
`qualify.py` against each of the three profiles. Every invocation must report the exact
method and a real libtest summary of one passed, zero failed and zero ignored.
An exit status of zero by itself is insufficient. Common observations compare exact original and current outputs
for authenticated request variants and malformed fields, strict signature
edge cases, Unicode, nonce boundaries, 64-peer configuration, the full 2 MiB
frame, all five actual socket RPCs, replay conflicts, invalid signature before
the next valid nonce, durable pending recovery and cached signed responses.
Both current profiles must match every original observation.

The all-features profile additionally executes the seven
[fault tests](../../../trillionnium/crates/trnm-pon-node/src/ingress/hia_classical_auth_tests.rs).
These mutate every one of 520 returned bytes and test output lengths, actual
process exit, real native signature refusal, actual owner cancellation,
absolute deadlines, the unchanged 30-second worker ceiling, original
zero-digest diagnostics, memfd seals, and per-call descriptor cleanup.
The small
[test-only HIA loop](fault_hang.hepta) is compiled by the same pinned compiler
and emitter, and its embedded bytes must also reproduce exactly. It is
included only in the Rust test target.

A second fixed test image supplies deterministic short/long stdout, nonzero
exit, stderr and corrupt complete output. Its complete
[carrier assembly](fault_io_adapter.S) and
[HIA emitter](fault_io_emitter.hepta) are committed together. Qualification
independently assembles the carrier, compiles and runs the HIA emitter, and
requires both results to equal the embedded 437-byte image with SHA-256
`d865849439638b0b3e5f5e20761f1860ed6671007afca6696974d5f4bbeb9681`.
The original short/long/exit checks and descriptor/reaping checks remain
mandatory; stderr is additionally exercised with an exactly 520-byte stdout.
This removes dependence on a host's coreutils multicall-name behavior when
executed from a sealed memfd. GNU-compatible `as` and `objcopy` are required
only for reconstruction. Alternate failure programs and synthetic output
injection are confined to the Rust test target.

## Reproduce and evidence

Use the normal pinned HIA environment from the repository's native gates and
an actual Rust 1.95.0 toolchain. `RUSTC` must name the canonical compiler
binary. The complete original Git revision must be present locally; this
gate does not substitute a partial current tree when a shallow checkout lacks
the original.

Run the fixed-image reconstruction alone with:

```sh
python3 -B -m hia.platform.node_authenticated_ingress.build \
  --output /tmp/trnm-node-ingress-native-rebuild
```

Run the three producer stages independently (they may run concurrently on
separate qualified workers). Each stage has its own source/output/target and
retains the original optimization and debug profile:

```sh
python3 -B -m hia.platform.node_authenticated_ingress.qualify \
  --stage original --output /tmp/trnm-node-ingress-original \
  --cargo-target /tmp/trnm-node-ingress-original-target
python3 -B -m hia.platform.node_authenticated_ingress.qualify \
  --stage default --output /tmp/trnm-node-ingress-default \
  --cargo-target /tmp/trnm-node-ingress-default-target
python3 -B -m hia.platform.node_authenticated_ingress.qualify \
  --stage native --output /tmp/trnm-node-ingress-native \
  --cargo-target /tmp/trnm-node-ingress-native-target
```

Only each producer's `bundle/` directory is an exchange artifact. It contains
the complete executable, raw compilation and test-list observations, process
receipts, exact original/current/compiled source identities, and native rebuild
evidence. Cargo targets and source workspaces are not part of that bundle.
A producer reports `BUILT_RUNTIME_NOT_RUN`; that is not a passed runtime gate.
All producer jobs must capture the same current checkout and frozen original.

The mandatory consumer runs separately, with all three complete bundles:

```sh
python3 -B -m hia.platform.node_authenticated_ingress.qualify \
  --stage compare --output /tmp/trnm-node-ingress-comparison \
  --original-bundle /tmp/trnm-node-ingress-original/bundle \
  --default-bundle /tmp/trnm-node-ingress-default/bundle \
  --native-bundle /tmp/trnm-node-ingress-native/bundle
```

The consumer independently reconstructs both source snapshots, rebuilds all three
native images, checks the complete closed bundle file sets and SHA-256 values,
actual Cargo graph and original test profiles, compiler identities and source
manifests, and only then imports the three executables into its private output
area. Before any Node executable runs, four negative controls exercise the actual
bundle admission: a changed native image byte, changed current source identity,
changed frozen original blob, and an internally consistent but relaxed Cargo
debug profile. Each must be refused for the intended reason. Exact changed
evidence and refusal observations are retained. Twenty-one additional negative
controls invoke the actual producer CLI with inherited compilation overrides;
each must fail before a source/output directory or Cargo target is created.
Five additional actual CLI controls introduce each Cargo home/ancestor config
filename and a dangling config symlink; all must refuse before output or
target creation. Two actual libtest controls, an ignored method and an exact
filter matching no method, must also be rejected by the retained-test observer.
All three real producer compilations exercise the accepted environment path.

It repeats the actual test-list checks and runs every retained test,
differential observation and native fault test. The producer and consumer are
trusted qualification jobs within the same CI run; source manifests are not
remote build attestations against a malicious producer machine. Splitting the
work keeps each CI job's 20-minute budget without relaxing or deleting a
compilation or test profile.

Output directories must be fresh and outside the repository. The explicitly
selected Cargo target may be reused; exact source, lock, compiler and binary
identities are captured and rechecked. The permanent CLI always reconstructs
fresh source copies. A same-session authoring harness may call the same producer
API with an existing read-only compilation tree only after independently
reconstructing the full expected input and comparing every file, including the
frozen Git original and exact observer. This still executes the real locked
Cargo command and reads its fresh report and complete binary; it records
`verified_readonly_source_cache` in the evidence. It never changes old source
or logs and provides no CLI skip or reuse flag. The gate derives the actual Rust
sysroot loader directory required by the retained SQLite build qualification
and uses it identically for the original and current compilations. It does
not relax that build gate's permitted loader set.

The result preserves raw stdout/stderr and bounded process receipts for every
build and invocation, exact native worker counts, all deterministic comparison
rows, current and frozen source manifests, compiler identity, actual Cargo
feature/profile artifacts and native reconstruction receipts. Only a complete
successful run writes `qualification.json` with `status: PASS`.
Unavailable dependencies, missing source, build failure, failed retained
tests, a changed source snapshot, any native failure or any differential
mismatch fail the gate. Partial observations and failed raw logs remain in
their output directories.

The existing original native-transport gate, full retained Rust tests,
formatting, strict Clippy, workspace all-features gates and source-integrity
checks remain required. This component's gate adds the real owner call path;
it does not replace those gates.

### Selected native process entry readiness v1

The fixed, source-bound entry emits exactly one `R` byte to the separately
captured stderr descriptor before reading request input or running the HIA
core. The parent validates this entry marker while serializing native exec
readiness and the original single nonblocking owner-lock acquisition. It
then releases the process-local fence before proof execution, readback and
ordinary child wait. The original stdout request/result frame, deadline and
refusal checks are retained; any additional stderr byte is rejected. The
verdict grants no production activation.

The current ingress caller's cancellation and absolute deadline callback
remains a non-I/O stop/clock check during local mutex and entry readiness
waiting. Same-thread reentrant fence entry is explicitly refused; uncertain
pre-readiness cleanup prevents subsequent in-process owner acquisitions.
