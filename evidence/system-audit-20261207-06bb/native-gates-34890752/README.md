# Original native lane and same-binary environment control

The original complete lane on commit `34890752f3a6ca87af7b3f571e6143dec72ff093` terminates with exit 101 after checkpoint-store reports 27 passed and 8 failed tests. Its original formatting and cargo-deny steps pass; later workspace steps, readers, ignored heavy tests, doctests and Clippy are not reached.

The failures report Unix socket path length and consequent missing daemon sockets. A same-ELF replay, without recompilation or test/thread changes, passes all 35 tests under a short private TMPDIR. The original prefix is 106 bytes and a probe socket is 113 bytes; the private prefix is 25 bytes and its socket is 32 bytes. The actual host header declares `sun_path[108]`; the independent probes refuse the long address and accept the short one. Both binary identities match SHA-256 `de9d3a01b0caa24f41b8e9a0c8fc515a2a61dde447a42c4d2e0118a5d219be6f`.

The archive retains original logs, allowlisted environment, source checks, authoritative terminal receipts, exact probe results, same-binary control and real compiled serde_json fingerprints. Its 22 original entries are indexed by the accompanying manifest. This diagnoses an environment error; it does not retroactively pass the original full lane or qualify the later corrected source.
