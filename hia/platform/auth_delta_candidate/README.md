# Fixed Auth Delta candidate build

This opt-in packaging lane produces exactly two independently pinned HIA
pieces, ADF and DTR2, from each qualification stock backend. It checks the
source and composed closure, current clean Git tree, frozen Rust source tree,
exact final image bytes, x86-64 shared ELF layout and imports/exports,
and writes a source-bound receipt. No other image or symbol is selected.

```sh
python3 -B -m hia.platform.auth_delta_candidate.build build /tmp/new-private-auth-pair
python3 -B -m hia.platform.auth_delta_candidate.build verify /tmp/new-private-auth-pair
python3 -B -m hia.platform.auth_delta_candidate.check -v
```

Use the existing exact Hepta checkout and pinned Selfhost compiler
environment. The output directory must not exist before building. Build and
verify the same clean source checkout. These are link-testable artifacts;
the builder never loads them, does not build or run Rust Node, and grants no
SQLite/Node ownership, runtime activation or production authority. The
previous original signed-transaction qualification is identified separately
in the manifest; this package is not a rerun of that behavior.

The optional standalone consumer `python3 -B -m hia.platform.auth_delta_candidate.consume`
accepts no arguments. On the qualified Linux x86-64 environment, it builds its
own private package, captures each exact verified image into a separate
anonymous memfd, reads it back with all four seals set, and loads only that
descriptor's bytes. It keeps all four descriptors open through both preset
calls. Each preset runs DTR2 on three fixed synthetic tuples and passes the
produced canonical bytes to ADF, comparing an independent literal row
transcript and SHA-256 root, read loans, and output/scratch canaries.
This is an offline dynamic ABI execution witness, not a generic loader,
a sandbox for untrusted images, a static link, or a Node/SQLite integration.
It relies on the trusted Linux host dynamic linker and libc; the separate
original #421 SQLite qualification is not rerun by this command.

For engineering review only, `python3 -B -m hia.platform.auth_delta_candidate.prepare_node selfhost`
(or `direct`) builds the fixed package and creates two isolated source trees
from the exact #421 Git archive. It leaves the checkout and the original tree
untouched. Only the candidate can opt in at build time. Its private
`Record.delta_root` path uses the generated, compiled-in pair; it accepts no
image path or selector at runtime. Rust still owns the typed rows, SQLite
transaction and progress/cancellation, Record write, readback, and commit.
The candidate emits no extra public interface or deployment configuration.

Normal non-test compile gate (not executed by the preparer), using the
receipt's generated paths and the pinned Rust toolchain:

```sh
cargo build --offline --locked --manifest-path "$ORIGINAL/trillionnium/Cargo.toml" -p trnm-pon-node --lib
cargo build --offline --locked --manifest-path "$CANDIDATE/trillionnium/Cargo.toml" -p trnm-pon-node --lib
cargo build --offline --locked --manifest-path "$CANDIDATE/trillionnium/Cargo.toml" -p trnm-pon-node --lib --features auth-delta-candidate
```

Repeat the feature build for the other exact preset. Before any integration
claim, a separate local-only qualification must link these normal libraries
to the same disposable original typed SQLite writer operation and compare
the old/staged record, table, cancellation and cold reopen results with #421;
a successful build does not attest to any of those. Any change to error
ordering, fallback, or default behavior fails that gate. Do not deploy.

The signed height-one regression can run all four normal Cargo example builds
in one command using the same pinned toolchain environment:

```sh
python3 -B -m hia.platform.auth_delta_candidate.run_signed_h1
```

The command builds the immutable original and the default, Direct and Selfhost
candidate presets separately, verifies each executable's embedded bytes, and
compares one exact transcript across the four runs. The witness checks actual
temporary SQLite admission, two cancellation points, the 4,752-byte signed
work row, and the original independent cold history verifier. This opt-in
qualification alters no tracked Rust or production configuration.

`python3 -B -m hia.platform.auth_delta_candidate.bind_prepared_node` is the
opt-in source-binding recipe for the actual normal-build presets. It calls the
fixed preparer afresh for Direct and Selfhost, then represents the nine
prepared changes as private Git objects and a local index rooted at #421.
It does not write refs or repository objects in the source checkout. The
existing dual-source verifier compares the resulting objects to the two
physical trees. Its receipt records the source trees and per-path hashes;
temporary Git objects are not retained. This is the prequalification source
binding, not a second Node runtime result or a change to any default guard.

The compile-time wrong-image control is separate from normal post-write parity.
The first cancellation still takes priority; without it, the integrity error
must leave the durable tables and Record unchanged rather than falling back.

```sh
python3 -B -m hia.platform.auth_delta_candidate.run_bad_embedded_dtr2
python3 -B -m hia.platform.auth_delta_candidate.run_bad_embedded_dtr2 --selfhost
```
