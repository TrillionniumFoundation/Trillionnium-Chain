# Actual Node authenticated ingress integration

This slice connects the existing validated Node owner to the complete native
classical authentication verifier. The development feature is
`hia-classical-auth-native`; its default is off. Production activation remains
false.

## Actual owner boundary

The retained Node reads the real socket frame, validates its typed and canonical
shape, and obtains the server identity, allowed peer keys, and generation from
the private `AuthenticatedServer` created by validated Settings. The feature
passes that public verification configuration and the actual request to the
fixed native HIA image. Only a successful complete result, with all 384 metadata
bytes rebound to the actual original request and all output canaries intact,
can construct the private verified-request value.

Native refusal, short or long output, unexpected process exit, deadline or owner
stop, and inconsistent metadata all refuse the request. There is no successful
Rust verification fallback after native rejection. The retained owner still
performs SQLite durable replay, the five original RPC dispatches, and response
signing. This slice does not replace those owners, introduce a native daemon,
or qualify a PQ transport. No RelayAuthEnvelope path was added: the audited
production Node caller uses AuthenticatedRequestFrameV0.

The original source reference is the exact Git revision
`a7d586f371f160b55bd31c90f03f67294acf6a5f`. The candidate changes the Node
Cargo feature, the real authentication hook, and its adapter/tests. Claims that
the entire original Rust tree remains unchanged do not apply to this slice.


## Target availability

The qualified native verifier remains Linux x86-64 only. Enabling
`hia-classical-auth-native` on another target permits unrelated Node code, such
as authenticated-state migration history, to compile; it does not make native
network authentication available. `AuthenticatedServer::new` refuses with
`AUTH_NATIVE_UNSUPPORTED_TARGET`. The existing CLI calls this constructor
before binding its listener. Both authenticated serving entries and the actual
verification dispatcher independently enforce the same refusal.

A valid signed request on an unsupported target cannot construct
`VerifiedAuthenticatedRequest`, call a Rust verification fallback, or execute
the qualified ELF. The Linux x86-64 adapter retains its own compile-time target
guard and its fixed image. Feature defaults, CLI selection, wire schemas,
signature domains and the feature-disabled Rust verifier remain unchanged.
Target-specific negative tests exercise the constructor, a genuine valid
signed request, and both real serving entries. These tests do not qualify
native authentication on the unsupported platform or replace the Linux
x86-64 original/default/native comparison gate.

## Mandatory four-stage CI

All four jobs use the exact candidate SHA, the pinned Hepta compiler source,
and Rust 1.95.0. Each job retains the existing 20-minute ceiling. Cargo builds
use the original opt-level 3, full debug information, debug assertions, and
overflow checks, with one Cargo worker and incremental compilation disabled.

| Stage | Required work | Published meaning |
| --- | --- | --- |
| original | Reconstruct exact frozen original inputs, rebuild all three fixed HIA artifacts, compile the original complete Node lib-test binary, and list real methods. | Built; runtime has not run. |
| default | Independently reconstruct the current default-feature source and compile its own complete Node lib-test binary. | Built; runtime has not run. |
| native | Independently reconstruct the current source, rebuild the fixed artifacts, and compile the complete Node with all features. | Built; runtime has not run. |
| compare | Admit all three complete source-bound bundles before executing any supplied Node binary; run every retained comparison and fault gate. | PASS only after the complete runtime gate. |

The native producer uses the repository's existing OpenSSL 3.5.9 preparation
helper for the retained all-features code. That helper verifies the fixed
source archive and performs a real provider sign/verify/rejection smoke before
exporting a static provider. It does not count as Node PQ transport
qualification. The static library is linked into the native producer binary;
the classical comparison job does not select a system provider at runtime.

The preparation helper creates only an allowed local development branch after
checking the exact candidate head. This keeps the original development
preflight intact when Actions initially checks out a detached SHA. It selects
the actual Rust compiler path and a fresh private Cargo home. It does not
remove inherited overrides: the qualifier rejects their presence, including
empty flags, compiler wrappers, profile overrides, and Cargo config files in
the selected home or working-directory ancestry.

Producer bundles have exact role, head/run/attempt artifact names. The consumer
has all three producers as mandatory dependencies, rejects failed or skipped
producer outcomes, downloads only this run's three exact artifacts, and calls
the permanent comparison CLI with all three complete bundle directories.
There is no CI flag for importing an earlier qualification result or skipping
a build. The same-session read-only source cache used during authoring is not
exposed by the permanent CLI.

Complete raw observations are retained after success or failure, including
provider preparation and native bootstrap receipts. Successful producer
bundles retain their complete large Node executables separately. The raw
observation artifacts intentionally exclude large executables, compiler caches,
and materialized source trees; those source trees remain fully enumerated by
the manifests. A failure in the final source recheck can prevent the complete
producer bundle from being uploaded, while the raw failure artifacts remain
mandatory. Such a failed producer has no accepted comparison input.

## Authoring observation and remaining integration gates

The frozen 14-file authoring source set has canonical SHA-256
`64faa8dc633a5e091c7be9597c9a8068450c89d3374f14c3c44f48524f12aa6d`.
The final complete qualification is 7,254,136 bytes with SHA-256
`d3aea3009479759fe989293f36aa2216fd50e690dc7470d77652af1243efe07c`.

That run passed 36 actual retained-method invocations; each of original,
default, and native produced the same 85 authentication, 11 real socket, and
3 recovery observations. All seven actual fault methods passed. The 100
observed native worker PIDs were unique: 88 request-image workers, 8 fixed I/O
fixture workers, and 4 fixed hang-fixture workers. Four bundle-admission
controls, 21 inherited-environment controls, 5 Cargo-configuration controls,
and 2 actual ignored/zero-match libtest controls also passed.

The raw source-and-evidence archive is available as
`node-ingress-v6-source-raw.tar.xz`: 3,408,928 bytes, SHA-256
`e8a72fb12fa30cb3a16de35a846759df1e7b0b92847cd4b0eef0408d4ffbdaae`.
Its decompressed tar stream is 69,191,680 bytes with SHA-256
`48c733fd9dfafc6318bbb0ffa92132df6a5ec538b6627dd88ebf1e99d2b58f4c`.
All 831 members were checked. The original gzip archive and earlier genuine
compile/runtime failures were preserved. The archive manifest identifies the
three complete large executable bundles retained outside this compact archive.

These are authoring observations for the frozen candidate. Final merged-source
registration, source inventories, the unchanged full workspace quality gates,
and hosted execution of the four jobs are separate integration gates. They
must not be inferred from an authoring PASS or from a producer's build-only
receipt. The full blockchain rewrite and full native Node remain broader work.

### Existing authenticated test scope

Every existing authenticated ingress test remains in the source and target roster.
Success-path tests apply to the feature-off original verifier or the qualified
Linux x86-64 native verifier. With the native feature enabled on an unsupported
target, constructing an authenticated server is an explicit error; those existing
success-path tests must not be reported as passing on that target. The three
unsupported-target tests exercise the refusal paths using real inputs.

The private peer table and generation fields are compiled when tests need them,
when the original verifier is selected, or when the real native verifier is
available. Unsupported production builds do not retain unread verifier state.
This is a target boundary, not a lint allowance, a replacement verifier, or a
change to the protocol or stored schema. All existing tests remain compiled
under their original conditions.
