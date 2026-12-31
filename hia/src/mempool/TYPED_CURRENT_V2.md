# Current M05 source successor v2

This is the separately named current source selection for the existing QoS,
durable batch, terminal GC, and typed metadata native archives. It accepts the
three existing Cargo features individually or in combination. Set
`TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE=typed-v2`, and set the existing profile
variable to `selfhost` for each enabled feature:

| Feature | Existing profile variable |
| --- | --- |
| `hia-mempool-qos-native` | `TRNM_MEMPOOL_QOS_PROFILE` |
| `hia-mempool-durable-native` | `TRNM_MEMPOOL_DURABLE_PROFILE` |
| `hia-mempool-typed-metadata-native` | `TRNM_MEMPOOL_TYPED_METADATA_PROFILE` |

The default feature set continues to use the original Rust implementations. A
current profile with no native feature is rejected. Unknown current namespace,
wrong per-feature profile, changed source, missing archive, or changed archive
is rejected. Missing current namespace retains the historical source checks;
it does not silently adopt a later manifest or use a Rust fallback.

## Finite source admission

The three historical manifests and their `mod selected` loader bodies remain
unchanged. The new loader first verifies their exact original SHA-256 values.
It then admits exactly the eleven predecessor/source pairs listed in
`native/current_source_v2_delta.manifest`. Each row contains the original size
and hash from the historical manifest and the exact new size and hash. Every
other historical source must still match its original identity. Duplicate,
unused, missing, or extra delta rows are rejected.

Nine source pairs describe the explicit M05 Cargo/build/caller additions. Two
QoS pairs record the already existing component registry and Node Cargo
successors. This work does not modify either external file. The current
manifest binds an explicit 91-file union of retained producer and consumer
sources, lockfiles, original Rust test observers, new loaders and tests, and
the finite delta file. No directory-wide or future-source exemption is added.

## Unchanged native machines

`native/current_source_v2_publish.py` invokes the existing HIA builder, existing
durable batch producer, and existing terminal GC producer. It also retains the
QoS producer's exact original object check. All four resulting Selfhost static
archives must be byte-identical to their original qualified archives, including
the newly qualified typed phase archive. Actual archive members, ELF exports,
undefined imports, and relocation inventory are inspected. The compiler remains
the pinned native executable. The publisher creates only the new current
manifest; it never rewrites a legacy manifest or archive.

Fresh publication is an emission receipt, not a runtime success claim. The
current tests execute the original M05 Cargo suite and strict all-targets
Clippy for the default and all seven nonempty feature combinations. The same
public Rust observer runs in every combination and compares exact metadata,
rejections, mutable callback traces, and duplicate queue/hook stability. Native
symbol presence is checked where the observer actually reaches the feature.
The four durable combinations also execute the complete retained batch and GC
Rust consumer tests through the ordinary crate modules. A seventh test calls
typed metadata and QoS in the same executable; native symbol checks prove all
enabled archives are linked and reached in that process. Only the two original
test module imports are redirected, preserving all original assertions.
Negative current-profile, finite-delta, source, archive, and retained-manifest
checks exercise the ordinary build-script boundary.

This source successor does not make the entire mempool, Node storage owner, or
chain native. It changes no transaction signature domain, persistent schema,
reservation authority, stored data, deployed process, or production activation.

## Complete typed suite routing

The finite current selector uses the exact three M05 loader source identities.
The historical typed suite remains byte-for-byte unchanged. Its current successor
retains all three original methods, all Direct and Selfhost cases, all ordinary
public API and mutable callback comparisons, and all source/profile refusals.
Eight explicit transformation rules modify nine source sites: the class identity,
the current publisher/profile namespace, and the corresponding manifest/error
binding. The phase machine, Rust observer, assertions, and callback traces remain
exact. Historical loader guard bodies and manifests retain their original pins.

The shared qualification route consumes the complete 27-case real-ID roster.
Current sources select 24 cases: three complete inherited methods, two complete
Cargo matrix/negative supplements, six integrity controls, and thirteen routing
controls. Historical sources retain the three original methods. Mixed epochs,
missing/duplicate/extra or fabricated cases, physical source aliases or interval
changes, and an invalid publication all refuse. Routing preserves unrelated cases,
original order, guarded suite lifecycle, and exact collector/runner denominators.
It does not select by successful Cargo compilation, host capability, or a skip.
