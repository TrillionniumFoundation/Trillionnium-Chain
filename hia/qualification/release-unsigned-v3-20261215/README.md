# Unsigned release V3 qualification

This commit adds an actual current-source release qualification while preserving
the complete genuine original reference and the unchanged V2 qualification.
It removes the release driver's dependency on the whole current Rust tree being
identical to the historical tree, which is necessary for subsequent Worker
integration. The qualified implementation consists of five additive files.

## Actual execution

The successful run used current commit
`641bfa435ce98cb0a859f8724180205d7e4fe274`, original commit
`017149cc83a910426d39eda5f1e63e515c7e8e2f`, and HIA donor
`d7624f818394c5d365f5d610dbd125396aa3cf7d`.
It completed in 184.293490 seconds in durable job
`1a27b1e7feb-10ced-1e547`; the actual result and terminal observation are retained.

| Observation | Result |
| --- | --- |
| Original complete unit suite | 55 passed; no failed, ignored or filtered tests |
| Current complete unit suite | The same 55 names passed; no failed, ignored or filtered tests |
| Actual doctest invocations | Zero doctests in each source domain |
| Original Rust normal observations | 12 complete 168-byte outputs |
| Current Rust normal observations | 12 additional actual calls; all complete outputs equal the originals |
| Fresh Selfhost native observations | 12 matches |
| Fresh Direct native observations | 5 matches; 7 cases outside the unchanged extent |
| Original/native raw differential commands | All 29 command/stdout/stderr triples rechecked |
| Locked and resolved official registry packages | 162 locked; 157 resolved |
| Source, tools, registry and output intervals | Verified before and after the added current phase |

The native images and Rust test/reference programs were built fresh. The pinned
compiler and Rust toolchain were existing exact tools; this run did not rebuild
the toolchain itself. The selected release crate has no default or optional
features in this gate.

## Source attribution and publication

The five V3 files copied onto public parent
`0635dd3a0c755860a90eb17e05ac5e222aade51f` retain their tested bytes and modes.
The integration receipt records that copy. The local runtime result remains
attributed to its actual tested 641bfa commit. The dedicated workflow executes
the complete source-pair qualification on its triggering current commit; its
public result must be recorded separately.

## Retained evidence

`files.json` binds all files in this directory. The 20,608,024-byte
`retained-run.tar.xz` has SHA-256
`679fe1a1520901e857406bced0bba561ce9b0bc30eb54da0dc4dbb4bc5556f9a`.
It contains 2,248 indexed files plus its internal index, covering 111,742,737
indexed raw bytes. These include both native images and objects, all retained
command/test/differential streams, the complete exported original source, source
and dependency maps, the observed failed attempt, and a tested-current source
reconstruction index.

All 10,120 active tested-current files were rehashed. Of these, 10,060 reuse
exact Git blobs from public parent 0635dd; the remaining 60 byte-exact bodies
are included in the source capsule. The raw current commit and full tree roster
are also included. Historical unmaterialized archive paths remain identified
by Git; the capsule does not claim to contain the entire historical repository.

The driver removed large generated wire bodies after successful comparisons.
Their fixture definitions, generator source/pins, complete identities and actual
command observations remain retained. Cargo targets, duplicate registry
archives and Rust observer ELF files remain on the execution host: 1,569 files,
391,139,387 bytes, with an exact retained index. They are not duplicated in
this compact archive.

Attempt 01 was an unobserved launch and was fenced; historical execution remains
unknown. Attempt 02 actually failed during historical-source export. The exact
missing historical objects were recovered, and attempt 03 completed the real
gate. `attempt-history.json` preserves these distinct outcomes.

## Remaining scope

This is the unsigned normal-case qualification. Same-call PQ signature
authority, complete ownership/accept-bundle behavior, invalid-input parity,
service budgets, optional features, full Direct coverage, whole-workspace
acceptance and production activation remain separate obligations. All 26
original packages remain, no package is retired, and all nine whole-chain
completion gates remain open.
