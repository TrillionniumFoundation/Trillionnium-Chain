# First native COST qualification: retained failure and offline runner preparation

## Actual result

[Run 46599547730](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46599547730)
used candidate `d64c2dc9a0e846d02fbd7c4d55823dbad82f596b` and completed with both
feature jobs failing. This is **not a native qualification of the new parser**.
The four added controls were absent from both executable test lists.

| Feature | Job | Baseline original control | Candidate process | Candidate build time |
| --- | --- | --- | --- | --- |
| `default` | [142477017222](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46599547730/job/142477017222) | exit 0 | exit 0; required complete-scope gate failed | 0.114128669 s |
| `arbitrary_precision` | [142477016675](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46599547730/job/142477016675) | exit 101, expected original refusal-test failure | exit 101 | 0.115414811 s |

Each job used the same compiled executable path for its baseline and candidate.
Both candidate `--list` stdout hashes are
`a79fa2622510d6a0f00a530d80f4153ab3533a94ea58049a91ee5124089f57c8`.
Reconstructing the exact original 22-name libtest list from the already retained
[original native job log](../original-job-142400471953.log) produces that same
hash. [The reconstruction](ORIGINAL_22_TEST_LIST_RECONSTRUCTION.txt) is an explicitly
derived file, not an extracted member of either new artifact.

The old runner shared one `CARGO_TARGET_DIR` between two source worktrees. The
matching original roster, shared executable path and approximately 0.11 s
candidate builds establish that the required candidate test executable was not
qualified. Cargo reuse through that shared build directory is the diagnosis;
the internal Cargo freshness messages were not independently read from the ZIP.
The original complete-scope assertion failed closed. No successful parser,
payment, model, useful-work reward or production result is claimed.

## Evidence retained and download limit

The two full decoded job logs returned by the GitHub log reader are retained
without text edits:

| File | UTF-8 bytes | SHA-256 |
| --- | ---: | --- |
| [job-142477016675.log](job-142477016675.log) | 93,549 | `9194e810029c810b8ee4b2feadd0736cafc80b27607adadeedb3b9a9345ab192` |
| [job-142477017222.log](job-142477017222.log) | 77,486 | `c1a372420ef39d1a78be33c9448272f47f2d88ac6347a651296b6859860b4c54` |

[WORKFLOW_TERMINAL.json](WORKFLOW_TERMINAL.json) retains selected provider job,
step and artifact metadata; [READBACK.json](READBACK.json) binds the full logs,
actual command records, roster and provider artifact identifiers.

The complete provider ZIPs **were not downloaded or verified**:

| Artifact | Provider size | Provider metadata SHA-256 |
| --- | ---: | --- |
| `15463098328` | 2,386,130,312 bytes | `b56e2423fd0c24391a76ee77c097b05a19ba34d94ce9d384300b61c400d39b09` |
| `15462834153` | 2,386,128,138 bytes | `4005d22846c7a95656b06f3a5cce71d7fe1989b93a8107c2c87fe37af816d1b2` |

The attempted download of artifact `15463098328` returned exactly:

```text
InvalidInputException: Artifact exceeds max size of 536870912 bytes: 2386130312 bytes.
```

The other ZIP exceeds the same limit and was not attempted. No alternate
channel or range request was used to bypass the limit. Its accidental size has a
separate source cause: the baseline worktree was created inside the directory
selected for artifact upload. Full job logs do not substitute for those unread
ZIP members; in particular, raw candidate stdout members remain unread.

## Offline preparation for review

At the offline review checkpoint, the runner change was prepared locally on
the independent COST source line. No new commit, publication, native execution
or workflow run occurred at that checkpoint.
[OFFLINE_READER_PREPARATION.json](OFFLINE_READER_PREPARATION.json) records seven
inert Python reader-fixture checks, not Rust/native test results.

The proposal gives each feature and source commit a new explicit Cargo target
directory, requires a non-reused compiler artifact tied to the correct source
path, and rejects an executable outside that directory. It retains shared
`CARGO_HOME` downloads. Baseline source and all compiled outputs live outside the
artifact upload tree. The baseline must enumerate the original 22 names; the
candidate must enumerate exactly those names plus the four added controls.
The candidate must still complete the original full integration target with
18 passed, 0 failed, the same 8 original ignored identities and 0 filtered; each
new control must actually report `ok`. The retained multiline test stdout is
accepted without weakening those identity or count gates.

[verify_readback.py](verify_readback.py) re-derives the original roster from the
full retained log, verifies both new log hashes and their command records, and
checks the seven inert reader fixtures. Its actual local result was `PASS`;
`native_tests_run`, `new_workflow_started` and `provider_zips_downloaded` were all
`false`.

The workflow trigger remains a push to exactly
`fix/chain-cost-json-feature-20261201-fadf`. There is no added pull-request,
schedule or manual-dispatch trigger. A push to that branch would start the
workflow, so no such push is part of this offline preparation. The two feature
lanes, Rust 1.95, original lockfile, full target, diagnostic-only baseline edit,
source-integrity checks, strict workspace Clippy, formatting and negative
controls remain required. No pressure or traffic task is added or resumed.

The parser source is unchanged from `d64c2dc9a0e846d02fbd7c4d55823dbad82f596b`.
The runner proposal received separate source review before normal preparation
and publication were authorized. Current-source inventory bindings and original
preparation checks must complete before publication. Actual native results
remain pending; this retained failure evidence makes no subsequent success claim.
