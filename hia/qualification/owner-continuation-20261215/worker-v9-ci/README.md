# Existing fixed-producer Worker v9 CI audit

This record verifies an existing GitHub Actions result. It does not re-run the
Worker gate or replace the separate local FAIL record.

## Verified result

[Run 49479886270](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/49479886270),
attempt 1, completed successfully at 2026-12-15T07:22:54Z. Producer:
d7624f818394c5d365f5d610dbd125396aa3cf7d; tree:
b21a7b4984c743c12e86e3e56e97cae988480f73. A final read of all 36 runs for this
head found one worker-persisted-v9-qualification.yml run.

The original qualifier, public CI wrapper, and native composition receipts
each report PASS. Both the qualifier and wrapper report full_worker_accepted=true;
the wrapper records original gate exit code 0. These findings come from retained
receipts and source intervals, beyond the workflow status alone.

| Complete suite | Reference passed | Candidate passed | Failed |
| --- | ---: | ---: | ---: |
| trnm-worker-agent | 390 | 458 | 0 |
| flush_bounded_runtime | 5 | 5 | 0 |
| private_submit_stdio | 5 | 5 | 0 |

All six suites record complete unfiltered rosters, exit 0, no timeout, and zero
ignored, measured, or filtered-out tests. Both domains passed workspace rustfmt
and strict Worker clippy, with 28 workspace packages and 157 checked registry
sources per phase.

## Actual candidate and source interval

Actual candidate: b187b440e81c5815ece099797f1d88fc13f04ceb; tree:
3e959636c261de9e7a80807ea9f573ce6115c4b0. The fixed original qualifier creates
and verifies this real direct child of the producer. Its recorded real commit,
bundle creation, and bundle verification commands returned 0. This audit does
not claim independent execution of the bundle verifier. The verified artifact
inventory binds actual-candidate.bundle (1,497,123 bytes) to SHA256
8c852e38f8ab8caed9817e6ecbf7a7636d4976972e0890e138108416931ac109.

Producer and reference each bind 7,296 active source files; source identities and
genuine Git bindings match exactly. Candidate binds 7,332 active sources. Its
43-path difference exactly matches 23 materialized source files and 20 package
artifacts. Qualifier sources and retained private qualifier sources are equal
across all three domains. All 838 package inputs and 756 native inputs match the
fixed producer.

Producer, reference, candidate, and native before/after snapshots match
byte-for-byte by SHA256; the native interval contains 9,110 file identities.
The original snapshots remain in the independent audit directory and original
GitHub artifact. Their archive names and full hashes are in audit-summary.json.
Full materialization of historical archive payloads is not claimed.

## Native binding

Selfhost package, pinned Hepta source:
f33d8da316de8fdf27b504371f1a5310997ff548.
Compiler SHA256:
87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54.

The native composition passed with 49 objects and 116 globals. Actual candidate
dev Worker, test-profile Worker, and main suite executable receipts each record
PASS inspection of those same objects/globals in their final executable.
No fallback is recorded.

## Artifact integrity and evidence

[Worker artifact 16854436495](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/49479886270/artifacts/16854436495)
is named worker-persisted-v9-d7624f818394c5d365f5d610dbd125396aa3cf7d-49479886270-1.

- ZIP: 400,553,122 bytes; SHA256
  e79ee0aaa05f9ea310331480d8f0333d908f7197282174d3319a670206deb751.
- Inner GZIP: 400,552,635 bytes; SHA256
  8c9af8b6123c6060878bec0dde6508e1cf8297d791f8bebfb9e9e22d90e6f2d8.
- The full ZIP hash matches GitHub's artifact digest. Inner GZIP matches its
  archived checksum member and ZIP CRC32.
- One bounded-memory stream retained 25 selected JSON files and checked their
  identities against the artifact inventory. No artifact program was executed
  and no whole source tree was extracted.
- The artifact was unexpired when observed at 2026-12-15 08:10:23 UTC; recorded
  expiry is 2026-12-29T07:22:44Z.

receipts/ preserves the original result/manifest bytes. receipt-identities.json
maps those files to original archive members and their bytes/SHA256.
observations/ contains parsed GitHub API JSON observations, producer commit
metadata, and the job log returned by the connector. SHA256SUMS covers every
file in this review package except itself.

## Limits

This evidence applies to the fixed producer and its actual candidate.
The separate local Worker FAIL remains FAIL. It does not qualify the newly
implemented SQLite v5 or prepared owner profiles, any later commit, or
production activation. Original receipts retain whole_worker_native=false,
whole_chain_native=false, production_activation=false, and rust_packages_retired=0.
Compiler recovery did not repeat the full cold compiler qualification.

The audit made read-only queries and downloaded existing evidence. It did not
trigger or re-run workflows, change refs, or execute the archived gate.
