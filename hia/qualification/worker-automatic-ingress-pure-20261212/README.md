# Automatic replay diagnostics and typed ingress update

The exact published automatic replay candidate `a7f740965137951afff97e1e795a84433f6cc76f`
and typed ingress candidate `96982fce827a465000c7daa7412c026d2e7cb9b4`
passed their respective fresh pure-component gates and the complete repository
source gates on ai395. Both were published through the configured ProfHepta
Mac channel, using the original pre-push hook, a dry run, ordinary fast-forward
pushes and exact remote readback.

These observations qualify the two stated pure operations. The automatic-v2
filesystem owner, ingress snapshot/error owner, complete CAS transaction,
production dispatch, whole Worker/Node, allocation failure, panic and unwind
equivalence remain separate acceptance obligations. The original 26 Rust
packages remain, zero are retired, and the nine global migration gates remain
OPEN.

## Exact implementation identities

| Observation | Exact tested and published commit | Direct parent | Source provenance |
| --- | --- | --- | --- |
| Automatic replay diagnostics v2 | `a7f740965137951afff97e1e795a84433f6cc76f` | `e89f6d846a9fe651ff298306c8e6afd6a8ac479b` | Ordinary cherry-pick of `3cc9cad1e07382ebd275d0d6bb2c72291189aef5`; all 12 changed paths have identical Git mode/blob and SHA256. |
| Typed ingress update | `96982fce827a465000c7daa7412c026d2e7cb9b4` | `dd4a3ab5c4e855b70fe8e1570c78c973a8091147` | Ordinary cherry-picks of `dcba20c764dcbeb2b57941ff0cb48cd46b69992d` and `32250ac5d4acbec5bc95c06dfdd5b1a8dc1d754d` on a7f7409; all 16 changed paths match the final original source. |

The Rust workspace tree is unchanged in both:
`fe587bf877c2ef4cde40d7470fce4eea0964fcda`. The ingress HIA update source
is unchanged across the large-gate loader correction:
`e6b385b91082cb977935fc379ec5ab245137e19c6cd0b98f4676b80fc841348b`.

The evidence successor records these immutable implementation commits. Its
documentation and corresponding development-plan blob pin do not claim a new
Worker implementation or retroactively alter any prior observation.

## Automatic replay and genuine Serde diagnostics

The new pure entry preserves the original complete history scan and 74 helper
bodies. The four propagation replacements retain the diagnostic from the same
first failing decoder invocation and copy the decoded string from its live
scratch. Existing v1 inputs, source, ABI and consumers remain unchanged.

The fresh gate ran **24,750 actual original/native cases**, **342 refusal and
capacity controls**, and **six Rust factory tests**. It retained all ordinary
original replay and SubmissionRecord decoder cases. The real Rust comparison
verified the complete original and candidate errors, genuine
`serde_json::Error` downcast identity, category, Display, Debug, line, column
and the Anyhow chain. It did not normalize errors by changing backtrace
environment variables. The unchanged full-capacity suites remain separate;
these ordinary diagnostic observations do not replace them.

| Check | Actual result |
| --- | --- |
| Complete original/native corpus | 24,750 / 24,750 |
| Native refusal/capacity controls | 342 / 342 |
| Genuine Serde factory Rust tests | 6 passed; 0 failed, ignored or filtered |
| Native source and live-span checks | PASS |
| Factory formatting and strict Clippy | PASS |
| Gate source intervals | Before/after identical |
| Pure gate time | 14.050854458 seconds |
| Complete workspace strict Clippy | PASS, 84.003203168 seconds |

The full qualification process was
`1a26d9b3f35-10ced-113c5`, terminal succeeded, exit 0, with complete durable
output. Its full source/graph report has SHA256
`fa4ba5ee985166748172b88dbe62b0a3d403cfa679f183c1e18f936b8f6d7550`.
The pure result is 132,079 bytes, SHA256
`4d5e03383ccdc6cc0d72c3fbd2eb681bcd986c1f5fbda81f0ec8a10f13967d8b`.
See [the independent readback](automatic-independent-final-readback.json).

## Complete typed ingress operation

The fresh gate extracts the original flush mutation loop, original record
declarations, original JSON encoder and all four request-status module files.
It builds the original locked projection, verifies every registry input against
its locked crate archive, executes all **seven original status tests**, and
requires strict Clippy. The original process supplies the operation results;
successful native updates then pass their actual emitted wire to the genuine
HIA encoder for complete JSON byte comparison.

| Check | Actual result |
| --- | --- |
| Original Rust / HIA operation cases | 4,105 |
| Successful native update + HIA encoder comparisons | 1,285 |
| Exact, short and zero output capacity controls | 12,223 |
| Invalid private-input refusals | 2,708 |
| Workspace controls | 1,032 |
| Regular command processes | 462 |
| Original status tests | 7 / 7 |
| Original command deadline | 60 seconds for every process |
| Outer Python suite deadline | 900 seconds, unchanged |
| Fresh complete pure gate | PASS, 58.313507828 seconds |
| Complete workspace strict Clippy | PASS, 66.892151570 seconds |

The original regular statuses were 1,285 successful updates, 46 no-match
results, 852 unknown-state errors and 1,922 invalid-transition errors. Every
field, replacement option, matching-row order and first-error result is
preserved. Native private admission remains distinct from the already typed
original input domain.

### All eight large boundaries

The independent large gate executed 17 real command processes in
32.406945172 seconds. Every case reported complete original/native equality,
unchanged canaries and workspace suffixes, and
`native_images_distinct=true`. Both sealed memfd descriptors, loader handles
and entry addresses were checked as distinct while both images remained live.
The ordinary native runner was unchanged; each large native child retained
its declared 1 GiB address limit and original 60-second process deadline.

| Case | Original outcome | Actual native outcome |
| --- | --- | --- |
| 100,000 matching records | Success; 46,500,000 JSON bytes | Same complete bytes |
| 100,000 unmatched records | No match | No match; no encoding |
| Typed wire over 64 MiB, unmatched | No match | No match; no added typed-wire limit |
| Typed wire over 64 MiB, large status replaced | Success; 465 JSON bytes | Same complete bytes |
| Typed wire over 64 MiB, large commit replaced | Success; 465 JSON bytes | Same complete bytes |
| JSON size 67,108,863 bytes | Success | Same complete bytes |
| JSON size 67,108,864 bytes | Success | Same complete bytes |
| JSON size 67,108,865 bytes | Original serialization-size error | Update succeeds; original encoder size refusal `4294967292`, preserving the same complete-operation error |

The complete qualification process was
`1a26da3bdc7-10ced-114ae`, terminal succeeded, exit 0, with complete durable
output. The full source/graph report is 10,315 bytes, SHA256
`04d0f760853fed42ae5eaded4374c8db0faaf940b3ed728a4dd807f7615fa490`.
The pure result is 171,052 bytes, SHA256
`db62fd5a09745394bdba9f2d0aa6bcb33f8b01280f56b8e4343cd8fa6d3a68cf`.
The large result is 59,154 bytes, SHA256
`849d39e5ada32693e02a89e2ac5d60802c7d942498f8c02aae35e79ff1dba4ed`.
See [all eight independent case readbacks](ingress-independent-final-readback.json).

## Complete source, dependency and publication checks

Both exact committed candidates passed the original project preflight,
whole-tree source verification before and after execution, 13 real-Git frozen
oracle controls, 43 original source-integrity controls, repository links,
PQ integration consistency, distributed source inventory, migration checks,
complete locked Cargo graphs, workspace formatting and:

```sh
cargo clippy --workspace --all-targets --all-features --locked -j 2 -- -D warnings
```

The complete graphs have 185 default and 190 all-feature nodes, with 28
workspace members. Cargo.lock remains 42,397 bytes, SHA256
`6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f`.
The fixed Rust 1.95 binaries and independently bootstrapped HIA compiler were
identified before execution. Only the ordinary unchanged dependency cache was
reused for the workspace Clippy run; the pure gates built their own original
fixtures and actual native images. PQ consistency retains HOLD_NO_GO.

| Publication | Actual durable process | Full raw report SHA256 |
| --- | --- | --- |
| a7f7409 | `1a26d9e48de-10ced-11416` | `96a3d82f0d3b86488e9d174d9454ce64ed4cb12d38c1cd40e07a146853d654b1` |
| 96982fc | `1a26da888be-10ced-11525` | `9bb41fdfb7076339c5deb6af0fd8121f4ac40ea5a1cd9f9c281e9d44d5069923` |

Both used the configured ProfHepta channel and the existing
`feature/chain-hia-native` branch. Ordinary ancestry, exact candidate identity,
clean source, original pre-push dry run, actual fast-forward push and exact
remote HEAD were all read back. No merge, main activation or force push occurred.

## Preserved failures, incomplete runs and checkout recovery

The original local sparse-source refusal, initial regular observations, the
unfixed dcba large-gate failure and the interrupted root 32250ac attempt remain
historical observations. The unfixed large run returned 103 in its first
encoder comparison. The harness had closed the first sealed descriptor before
opening the second image, permitting reuse of the same `/proc/self/fd` name.
The exact 32250ac fix keeps both descriptors live and verifies independent
handles and entries. The HIA update bytes did not change. The interrupted root
attempt has no complete gate terminal and remains INCOMPLETE; this later fresh
96982fc execution supplies its own complete evidence.

[The historical run archive](parent-ingress-observations.tar.xz) retains 3,885 files from eight explicit original authoring/build/observation directories, including the initial source refusal, the regular-only PASS, the unfixed dcba FAIL and the root-written 32250ac INCOMPLETE receipt. Those source directories were read without modification. Each included file and the complete compressed archive were independently read back. The separate unpublished snapshot-factory study is outside this archive and receives no qualification claim here.

Two later checkout admissions also refused correctly. The first observed
34,610 missing tracked `evidence/` files in the owned CI worktree at E89; the
second observed 3,053 missing tracked `hia/qualification/` files after the
a7f7409 terminal source checks and publication. The heads and indexes were
unchanged, and neither refusal admitted execution on the incomplete tree.
The missing directories were restored only from the corresponding exact Git
HEAD blobs. Original status streams and restoration commands remain in the
archives. Their external deletion cause is unobserved.

The ingress test then used a separate complete checkout at
`/home/qq/chain-hia-ingress-pure-final-a7f/trillionnium-chain`, which remains
frozen at 96982fc. Independent final readback confirmed that complete checkout
clean after the durable terminal. Two read-only diagnostic launches with
unknown launch outcome remain historical UNKNOWN. Their management records
prove only future launch fences, not prior execution, prior effects or process
quiescence; see [the unchanged controller observations](checkout-runtime-observations.json).

## Hosted workflow status and remaining boundaries

[The recorded GitHub snapshots](hosted-observations.json) still show the
original 8fb owner diagnostic job 150908064411 in run 49059687440 and the 2fd
owner diagnostic job 150912985442 in run 49061210067 as queued. The 96982fc
native workflow 49066766724 is pending. These are observations at retrieval,
not hosted PASS claims. No additional workflow dispatch or ptrace retry was
used. The previously denied ptrace checks and other untouched source-guard
families retain their earlier status.

The pure ingress update does not implement the snapshot reader, error
lifecycle, CAS owner, Ack/Event/Progress sequencing, production three-entry
selection, complete Worker/Node or cross-target acceptance. The automatic
pure diagnostic result does not qualify its filesystem owner, mutex/cache
composition or resource-failure behavior. Full original retained capacities,
allocation/panic/unwind order, independent loader and global migration
requirements remain separately scoped.

## Archive inventory

Every archive was reopened after compression and every included member was
checked against its declared size and SHA256. The manifests explicitly list
retained build-cache, temporary and non-followed symlink locations. Cargo
target directories, temporary setup and non-followed symlinks are excluded at
explicitly recorded original locations; original executable identities remain
in the gate receipts. The
included actual native images, raw command streams, large compressed inputs,
ordinary corpus, source intervals, locked source proofs and small receipts
are preserved. These packages are observation archives, not complete runtime
filesystem images.

| Archive | Bytes | Entries including manifest | SHA256 |
| --- | ---: | ---: | --- |
| [Automatic v2 observations](automatic-v2-a7f7409-observations.tar.xz) | 9,818,052 | 577 | `c2c8ccd45d447f42aa9372c8d0d179b5811382f005dc5fff3a71fbcb1356c75b` |
| [Ingress observations](ingress-96982fc-observations.tar.xz) | 5,025,168 | 2,224 | `49193daa0e8fb807f3d7af41b0efeada5cf7415a9a8440598a58e8e920270004` |
| [Complete publication commands](publication-observations.tar.xz) | 7,624 | 89 | `86271e16a261aa33242990f9fbeb00c67b52306e1a8b497ca60db367b0dd2839` |
| [Original local observations](parent-ingress-observations.tar.xz) | 9,065,416 | 3,886 | `98e76d49dd1bb2296d04b801dd6050133ce4ba19ac13233067f2cf2c9f16bec0` |

[The machine-readable index](observations.json) binds the two tested commits,
independent readbacks, archive hashes, publication records and open boundaries.
