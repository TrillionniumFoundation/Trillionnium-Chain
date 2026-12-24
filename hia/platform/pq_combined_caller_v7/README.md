# Independent combined public-crypto caller qualification

This is a fresh qualification on the exact V6 additive evidence child
c6cc005c9bb30a6051c1392f9c910ea6c5ea10e5, its exact M05 source patch,
and the combined SPKI + public signature verification source-only patch.
It is not a claim that an arbitrary final V7 composition containing
additional Node changes has passed its own source or integration gates.

The prior independent SPKI and signature qualification reports are
retained byte-identically at their original paths and identify their own
3c6d parent. They are historical evidence, not relabeled as combined
qualification. The old manifest source rebinding records are also
retained. The combined qualification report records the final exact
source binding identities and native artifact reproductions.

The combined Cargo lock retains the existing M05 internal sha2 edge and
adds only the optional internal public verification bridge package and
crypto consumer dependency. External registry package versions and
checksums are unchanged. The old Rust manifest and public-key-ID
default paths remain unchanged; HIA observes only the existing public
SPKI and must match its original Rust owner. The explicit offline
public-signature verification API runs its original Rust verifier and
requires the native mathematical observation as well. Native errors
never fall back or expand authority; both original libraries retain
forbid(unsafe_code). The static signature bridge, optional feature,
and explicit offline API do not alter the default, signing, key custody,
retained network verifier, deadlines or consensus authority.

The three pinned archives (manifest, SPKI and public signature verifier)
were all re-emitted from the current exact combination, with byte-identical
readback against the earlier individual artifacts. Direct and selfhost
objects for both crypto leaves were produced and run anew. The two
original Rust oracle executables were recompiled with the combined lock,
and both complete differential corpora rerun; old results are not
substituted for the combined experiment. See qualification.json for
the exact native, source and original-oracle commitments and results.

The selected feature configuration set is default, manifest only,
SPKI only, manifest+SPKI, and all three including public signature
verification. The original and explicit offline DA release paths,
original PQ protocol/auth tests, static public-signature Wycheproof
verification, selected bridge and strict Clippy/fmt are also exercised.
This is Linux x86-64 public-crypto caller qualification only. Full
physical PQ/TLS/identity, release/QROM, timing/side-channel and whole
native Chain gates remain open. M05 and transport retain their own
source-binding/producer gates over the final lock and Node source.
