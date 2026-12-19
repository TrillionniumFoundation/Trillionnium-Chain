# Exact locked fetch before offline Relay metadata

The old crypto-types job compiled a subset of the original workspace before both Relay reference builders asked Cargo for full-workspace offline dependency metadata. Its 85 downloaded crate archives did not contain anstream 1.0.0, so both class setup paths failed before the original/native cases could run.

This change adds one explicit cargo fetch --locked stage after the unchanged original core helper and before cryptographic/types execution. The original helper remains exactly 4121 bytes, SHA256 171498087a33dc64a553ae9dc40d23af1e9f14d8bbf1a037bba38088e9c9f631. Existing oracle commands, offline metadata, Cargo.lock, all runtime cases, and the twenty-minute workflow limit remain unchanged.

## Actual failure and repair

[report.json](report.json) records the actual execution. The complete decoded hosted job log is retained in the raw archive with its byte count and SHA256. Its 85 archive names and versions were used to construct a separate Cargo cache from exact downloaded package archives, with a separately copied local sparse index; this is an explicit reproduction fixture, not a claim to possess the runner's original cache. The old metadata command failed with exit 101 and the same missing anstream 1.0.0 diagnosis. The exact new workflow shell then fetched the unchanged locked graph in 10.081 seconds, and the same locked/offline metadata command passed. The actual original core helper passed, followed by all 20 original Rust/native Relay tests.

The first full bootstrap module retained 24 passing tests and one error because the partial Git object store lacked the frozen original subtree. No test or timeout was changed. The real source tree 563bb7e471b3db278d50feceb3cbac7de4ab281a and all 1700 blobs were verified in an existing read-only checkout and imported by Git object identity. All 1995 required tree/blob objects were then available without lazy fetching. Required formal/q24 source paths were also added to the independent worktree's sparse patterns by exact HEAD identity, preserving them across parent adoption.

On parent 68584154c15447250d49dd44b9b2e5ebfb05dbd3, the complete final 45-test run passed: 25 bootstrap/workflow controls and 20 actual Relay methods. Producer elapsed time was 68.80452367383987 seconds; 6638 materialized repository source files were identical before and after. Earlier and final runs are retained separately and their repeated methods are not added together as unique coverage.

## Failure evidence and component admission

The fetch streams use a separate hia-relay-dependencies artifact, always retained on success or failure. The existing component reader still receives its exact original six-file artifact; no extra files or blanket reader allowlist were introduced. The new source controls reject missing, unlocked, late or optional fetch, and missing or success-only retention. The existing qualification source map binds the complete workflow and bootstrap control script.

[raw-evidence.tar.xz](raw-evidence.tar.xz) contains the full hosted log, exact cache catalog, expected pre-fix failure, actual fetch/metadata/core/Relay streams, initial bootstrap failure, immutable-object recovery receipt, all final test logs/source maps, and publication gates. [raw-members.json](raw-members.json) authenticates every archived regular member. Reproducible Cargo cache contents, compiled Cargo target intermediates, and the historical hydration pack remain at their recorded host paths and are excluded from this compact diagnostic archive.

One minor editing launch had an unknown remote launch outcome. The original identity was fenced with the runtime's retire-unobserved operation, its unknown historical outcome remains recorded, and unchanged actual file SHA256 was observed before a new conditional edit. No unknown execution was blindly replayed.

This change does not approve the original dependency graph for current supply-chain policy, assert a hosted workflow PASS, or qualify the whole cryptographic/types partition or Node. All 26 original packages remain, none are retired, and the nine whole-project gates remain open.
