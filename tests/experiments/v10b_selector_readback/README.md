# V10b test selectors and actual case outcomes

At [7f00287](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c), 625 of the 638 distinct declarations have a literal passing case in the captured original Linux runs. Only **600** have such a case in a passing group. Two registered cases failed. No product completion, production safety or acceptance fraction follows from these counts.

## Exact denominator

| Selection | Passing group | Body only | Failed | Ignored | No literal result | Total |
|---|---:|---:|---:|---:|---:|---:|
| Procedures | 539 | 24 | 2 | 4 | 5 | 574 |
| Profiles | 303 | 4 | 0 | 3 | 5 | 315 |
| Intersection | 242 | 3 | 0 | 2 | 4 | 251 |
| Union | 600 | 25 | 2 | 5 | 6 | 638 |
| Python | 356 | 7 | 1 | 0 | 1 | 365 |
| Rust | 244 | 18 | 1 | 5 | 5 | 273 |

For each column, add the first two rows and subtract the third. The language rows partition the union. Counts use distinct declarations across 110 files. Every member of a module, operation or profile is counted at most once in that group. Groups overlap.

The declaration union for each of M00, M09 and M16 has passing groups for all its selectors. This is particularly easy to misinterpret for M16. Its two declarations belong to CompareOrAbstain. **M16.TrainCompatibleCandidate has no registered case**. The registry explicitly uses retained campaign observations there. Of 39 procedures, 13 have a nonempty selector set with all selectors observed in passing groups. One has zero. Of 25 profiles, 19 have every selector observed in passing groups. This does not establish that any profile entrypoint executed end to end. See [the document census](../v10b_document_scope/README.md) and [per-group results](summary.json).

## What was measured

* One passing group requires both a literal case success and a successful final result for its Cargo test binary or Python unittest invocation. A filtered binary is only evidence for the tests it ran. There is no inference from a sibling, import, zero-test program, setup failure, body without a verdict, or ignored case. An entire Cargo command may include multiple binaries.
* The second column counts cases with success only inside a failing group. The two failed cases have no recorded original pass here. Index 135 tests block-wide worker accounting in the original Python native executor suite. All three failures in that suite are retained, only one belongs to this union. A [separate experiment](../account_hint_conformance/README.md) changes test expectations. Its passes cannot turn the original group green.
* Index 610 requires an authenticated CLI push and sync. The host refused the required fixed cgroup parent (`PUBLIC_HOST_KERNEL_PARENT`). The other 18 registered successes in that binary are body-only. See the [development plan](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md#L11139-L11146). The guard was preserved.
* The explicit cost and capacity cases at indices 415, 454, 459, 463 and 539 were ignored in the default runs. Keep subsequent opt-in assessments separate. No eligible observation was captured here for 168, 365–368 or 631. The earlier separate local attempt on 168 ended before its native binary was available.
* A passing result takes precedence when reconstructing observed coverage, without erasing earlier outcomes. Of the 600, 25 also have records in a failed group and 10 have at least one different outcome or a missing literal verdict on a requested case. No chronological or independence assumption is used. The diagnostic subclass probe is excluded.
* This is a frozen set of specific original binaries and unittest runs. Additional independent runs can fail, even when a related suite passed here. This matrix is neither a complete CI history nor a flake rate estimate.

## Reproduction

Run in this directory with Python 3.10 or newer.

```sh
python3 -B test_readback.py
python3 -B readback.py
python3 -B readback.py --cases /tmp/v10b-cases.jsonl
python3 -B readback.py --root "$V10B"
python3 -B catalog.py "$V10B"
```

The first three need no checkout or network. The last two use the pinned candidate root. The catalog compares both full registry hashes, the content-derived selector map and its exact order. The root check also verifies direct Python source blobs and the zero-selector operation. Case indices are zero-based positions in the sorted union. Each emitted case lists all matching observations with the source label, explicit verdict and enclosing group success flag.

The z64 files are standard base64 of zlib-compressed JSON. The catalog rows hold a selector, operation names and profile IDs. The direct rows include selected indices, file, Git blob, command exit, final result, matching literal names, SQLite warning count and transcript size and digest. The remaining two JSON files record per-case Python and Rust evidence. Rust matching requires a unique declared test name plus the expected crate or integration binary and source target. A child binary's early summary does not replace the outer result. No assertion of semantic test completeness follows from name matching.

These are summaries of actual runs, not signed remote attestations. Full host logs remain outside the public package. With those original logs, `python3 -B catalog.py "$V10B" --logs "$LOG_ROOT"` re-reads the raw bytes and reconstructs the observations. The public tests recheck the compact evidence and accounting, without issuing any native or Python test command against the candidate.

## Execution context and corrections

The fresh direct collection used Python 3.14.4 on Linux. Each selected source file was run from its own directory using `python3 -B -m unittest -v` and its registered module, class and method names. Collection A requested 311 selectors. Three groups needed missing source, evidence or numeric dependencies. Collection B requested 17 including two artifact checks. It used verified candidate inputs and NumPy 2.4.2, with one OpenBLAS thread. All 17 passed. The initial 8 and 92 unclosed SQLite connection warnings in two passing groups remain counted. A warning does not establish the number of live or leaked connections at any one time.

Other Python groups used the pinned native executables, fresh outputs where needed, the declared closed-round evaluation policy for its round and complete class invocations where teardown requires them. The successful model reader used the native generation-one export and matching arithmetic observations. The versioned remote records retain earlier missing imports, incomplete reader inputs, execution and teardown failures. Only literal originals are eligible. The Rust collection used offline locked Cargo invocations with Rust 1.95.0, including native library, CLI and integration targets. Profile, feature and test selection differed across groups. These heterogeneous observations are not a single release build, finality test or service-level measurement.
