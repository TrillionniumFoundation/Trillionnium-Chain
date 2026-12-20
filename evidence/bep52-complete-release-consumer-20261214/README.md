# Complete-release consumer observations

Base: c7d2fe849d0b37bc3ad95239efc2b9b5f7e1f685. Only a Linux test module and its two-line declaration change, plus this evidence. The observation is ignored by default. Select its exact test with --ignored --exact --nocapture --test-threads=1.

R1 retains all original successful rows, unchanged. R2 is a separate successful run with additional fixture/mapping/setup/consumer/independent-comparison timing and SQLite apparent-length/stat-allocation snapshots. File snapshots are not physical disk-write counters; source read/hash reservations are not actual read/hash work. Source totals repeated in warm rows describe their earlier cold case.

Each revision has three repeats, request windows 1/16/64, and cold SQLite/warm live/warm reopened modes: 9 cases, 243 member API calls, 27 complete-version byte readbacks and 81 normal loopback TCP connections. Each release contains 9 synthetic members, 14 chunks, 5,244,322 payload bytes, 2,610 manifest wire bytes, 736 key-charge bytes and 5,247,668 logical CAS bytes. The 75-byte dense tensor fixture with five added configuration payloads is not a complete LLM.

Each member uses one active peer endpoint; a single loopback source worker serves nine members sequentially. This does not measure concurrent members or eight independent peers. OS page cache and host load are uncontrolled. All observations are retained, and n=3 medians/min/max are descriptive, not significance/p95 or WAN claims. Warm rates measure local validation/readback, not network throughput. Summaries define every timing/billing scope. No production bound, crate recursion limit, signed domain, consensus rule or activation gate changes.

The two existing normal positive controls, exact opt-in observation, strict Clippy -D warnings and formatting passed. The initial R2 macro compilation failure is preserved separately; splitting the observation into two JSON objects fixed it without increasing a production/compiler limit. The failed compile produced no measurements.

Source identities, Cargo.lock/toolchain hashes and complete compressed inventories are retained. Each inventory describes materialized files, not an unmaterialized whole-repository checkout. Before/after source values were identical. The R1 observer source is archived so that R1 remains exactly reproducible. Validation command displays normalize the executable path; hashes identify the original command/log receipts retained by the operator.

These observations do not qualify independent provider custody, model execution or quality, WAN service, complete LLM recovery or production activation. Prior failed selected-member billing methodology remains failed and is not the source of these rows.

## Cold fetch plus complete-readback observations

The rates below exclude fixture/mapping/setup, reopening, independent comparison, source join, file snapshot and logging. R2 records those stages separately. Private chunk staging is not total RSS.

| Revision | Window | n | Seconds median [min,max] | Payload MiB/s median [min,max] |
| --- | --- | --- | --- | --- |
| r1 | 1 | 3 | 1.615079 [1.600089,1.821918] | 3.096675 [2.745116,3.125686] |
| r1 | 16 | 3 | 1.367138 [1.334543,1.489646] | 3.658282 [3.357424,3.747632] |
| r1 | 64 | 3 | 1.341792 [1.277063,1.424490] | 3.727384 [3.510994,3.916311] |
| r2 | 1 | 3 | 1.805917 [1.802157,1.912177] | 2.769438 [2.615540,2.775217] |
| r2 | 16 | 3 | 1.492129 [1.487494,1.505412] | 3.351839 [3.322263,3.362282] |
| r2 | 64 | 3 | 1.488670 [1.438679,1.512661] | 3.359626 [3.306343,3.476367] |

Reproduce analysis with analyze_complete_release.py, a raw.stdout file, a fresh output directory and --expected-sha256 from its summary. Ordinary unit tests do not run the opt-in matrix.

Exact raw test logs are stored as raw.stdout.gz with deterministic gzip headers. Decompress them before passing to the analyzer; summary raw_stdout hashes identify the original decompressed bytes, including the final blank line. Compression preserves evidence bytes without applying source whitespace normalization to raw observations.

## Publication gates and outstanding checks

The original source-integrity corpus passed all 43 tests. The tracked pre-commit and pre-push hooks run the unchanged project-boundary checks for staged source and the exact pushed HEAD. This candidate uses those hooks through Git normally. The additional whole-repository Markdown/source check was attempted and remains incomplete because the sparse checkout lacks historical linked artifacts; it is not represented as a passing check. All 1,377 tracked Markdown files were materialized and matched to the c7 Git blobs, and all 9,184 local link identities were checked against the complete Git tree, but that tree-identity review does not replace the original physical-file gate. Full repository CI and prospective-merge qualification remain outstanding. No merge or activation is authorized by these observations.
