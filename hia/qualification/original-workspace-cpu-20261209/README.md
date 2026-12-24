# Fresh exact-source original workspace CPU qualification

The local x86_64 run **passed** at source commit
`739213430675f0df8c2bfb221ecd5d7e2f1fe978`, tree
`7a9de3304711a9beaba354df49d735609c4d3444`, with original Rust tree
`738781c06b435f19267409b39bbda6eefcc90ca3`.
This is the actual execution after the feature-roster correction, distinct from
the earlier replay of retained build artifacts.

The exact source workflow is
`.github/workflows/pon-original-workspace-large-state-cpu.yml`, Git blob
`266e61cda31224569258c231a099a573c0f4c421`, SHA-256
`e3f948ec0e2823debaa11c6f8c32064ba6de53ace262f3b55b44af5eb21a9325`.
All eight executed shell bodies equal the corresponding committed YAML `run`
values byte for byte. The original two Cargo jobs, locked dependency graph,
test profile and 10,800-second total budget were retained. The total includes
source acquisition and the first checkout failure and its ordinary Git repair.

| Actual stage | Result | Wall seconds |
| --- | --- | ---: |
| Complete workspace, all targets and all features, test-profile `--no-run` build | PASS | 826.931 |
| Four selected original CPU/reactor runtime tests | PASS | 16.989 |
| Sixty selected arithmetic, canonical and reorg semantic controls | PASS | 12.233 |
| Original account/history growth observation and independent readback | PASS | 192.968 |
| Final original Node test ELF identity | PASS | 0.665 |
| Final original M06 test ELF identity | PASS | 0.114 |
| Complete tracked-source recheck | PASS | 10.931 |
| Total, including acquisition and repair | PASS | 2,669.722 |

The growth reader reports `COMPLETE_LOCAL_OBSERVATION`: nine cohorts, nine cold
reopens, nine cancelled admissions, 72 measured native blocks and 153 observed
stages, comprising 144 accepts and nine refusals. These are wall-time
observations. Stage CPU usage was not measured, p99 is absent and
`throughput_qualified` remains false. They do not establish production or public
network throughput.

The final source guard verified all 44,733 tracked entries and 3,757,948,556 bytes.
Both original test executables and the pinned provider retained their actual
identities. The workspace Cargo target was fresh. The existing public registry
cache and previously built provider were reused with explicit provenance;
provider preparation is not represented as a fresh build in this run.

## Retained evidence and independent publication review

[original-workspace-cpu-7392134.tar.gz](original-workspace-cpu-7392134.tar.gz)
contains 474 ordinary files and is 346,517 bytes, SHA-256
`36ab6190b0fcdb6f95b4faaeb8f813d61deddd4f0e5e06346d273f89fa368efa`.
Its manifest binds all 472 evidence files; the remaining files are the manifest
and descriptive README. The archive retains every original raw stdout/stderr,
the complete Cargo JSON stream, resource and artifact receipts, source/ELF
guards, the eight shell bodies, growth observations, and the first failed
checkout and subsequent repair. The compiled targets and executable bytes remain
at the original ai395 paths recorded by the archive; this compact publication
contains their identity receipts.

[report.json](report.json) is byte-identical to the archived execution report.
[durable-status.json](durable-status.json) confirms job
`1a25e1816a8-10ced-a2c` completed with exit zero and complete durable logs.
[publication-review.json](publication-review.json) independently checks every
archive member, all eight bodies against the exact Git source, all 22 stage log
streams and the terminal job result. An initial reviewer invocation selected
the unrelated HIA migration workflow; its provisional failure record is kept
separately and explicitly corrected in the review. It was not an execution or
source failure in the CPU qualification.

This execution is local and binds the stated commit. It does not execute the
entire workspace runtime test suite, run hosted GitHub Actions, test a prospective
merge, qualify ARM, or close any of the nine whole-project gates. The original
26 packages remain retained, and legacy retirement is not authorized by this
CPU evidence.
