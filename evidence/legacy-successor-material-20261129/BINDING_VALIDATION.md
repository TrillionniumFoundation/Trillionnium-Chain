# Current-source binding validation for the Legacy successor candidate

## Result and scope

The reviewed successor now has a complete 21-existing-path source delta against
`9c1d9e310caf7ce859b374965f4debcd83d78938`: the two fixed Rust component files and
19 narrow current-binding or documentation changes. Seven original current
readers return their original HOLD results. All 319 methods in the affected
original control suites pass without skips. The original inline-source guard
checks all 26 workflow literals, and the unchanged 1,767-path native inventory
passes its original `--check` entry.

These are source-consistency and component-control observations. Complete new
committed-tree CI, native host qualification, strict Clippy and the original
four-second confirmation outcome are not established by this packet. The
canonical-plan shell was also attempted and remains incomplete locally because
the sparse checkout lacks an original module specification; that failure is
retained rather than converted into a pass.

The production Git blob remains
`895a4a41f365496b2b9ff19f78702894208407fc`, and the final new-test Git blob remains
`3fb919ec4e391220a44138c013b56923f0158f4e`. The 309,539-byte component archive is
unchanged at SHA256
`1a218c087448ca303860918572f34007f03099526548fbdf24d08ac1aa3efd0f`.
This separate binding packet does not rewrite that earlier experiment's inputs,
failures, logs or qualification limits.

## Why a current binding update is required

The candidate changes `store.rs` from 394,623 bytes / SHA256
`9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820` to
394,856 bytes / SHA256
`0ea5d0a0029c1c687f2a5c40f1f6cdb4cfd8d66c8d68cbc917eaf7beed8ab4c2`.
Existing current manifests and their independent readers correctly reject an
unreviewed source change. The new Rust bytes paired with the original metadata
were actually run before rebinding. After restoring their required exact
original inputs, all eight selected entries refused the candidate:

| Original entry | Observed result with new Rust and old pin |
| --- | --- |
| PQ lifetime current reader | Exit 2; current correspondence source hash mismatch at `store.rs` |
| PQ current composition reader | Exit 2; the same child correspondence mismatch |
| Authority/effect register | Exit 2; source lock hash mismatch at `store.rs` |
| Hash-use contract | Exit 2; reviewed source bytes differ at `store.rs` |
| W1 lifetime current observation | Exit 2; original fixed byte-count check refuses the larger source |
| Joint consensus qualification | Exit 2; `SOURCE_DIGEST_MISMATCH` at `store.rs` |
| Current corpus correspondence | Exit 2; current source changed at `store.rs` |
| Inline workflow source guard | Exit 1; expected parent Git blob, observed fixed candidate Git blob |

These refusals belong to the deliberately unbound successor. They are not
evidence that the exact parent already had a source-binding defect.

The first invocation occurred before every sparse dependency was restored. It
also preserved missing-source refusals for authority/hash-use and missing-import
errors for joint consensus/inline checks. Those attempts remain in the packet
as input-restoration failures. They are not counted as source counterexamples.

## Exact change boundary

Six existing manifests change only the current store digest, its byte count
where represented, or the corresponding derived child identity. Their six
reader constants follow the independently reviewed resulting identities. Two
existing tests retain independent literal expectations; their literals are
updated without replacing assertions with implementation-derived values. One
existing workflow literal follows the unchanged candidate production blob.

| Manifest | Final complete-file SHA256 |
| --- | --- |
| `pq128-source-correspondence-current-v2.json` | `92457691050b3bb5f041b0dc47fb2b1462d8ae4016e082ec0205679da63343ef` |
| `pq128-lifetime-composition-current-v3.json` | `dbf88dde4be83c2be4c9ea5059a45e71ecc8af947ea7c32ddbe19b4307d795fa` |
| `pq-authority-effects-v1.json` | `4a7cef2cb4fe35062d7d009a03133b7d205a31c66ce5da3757349c08adbd9d28` |
| `hash-use-contract-v1.json` | `085d0a2a20754d5a709a1ff5c778b3abe1512261aa0c6498d4808842f32f878b` |
| `w1-lifetime-current-source-v2.json` | `1cab81227239ef7a11b0f7fbe6dc72734e24537b8a2132f3a913f24df1d261f7` |
| `joint-consensus-qualification-v1.json` | `edc085a9612eeb11b5704f2360c0355d652b8979786d1ae33c6cab3f5e2608ea` |

Root independently recreated all six projections from exact-parent Git objects
before implementation, and the complete-file hashes match. The implementation
then checked the same predeclared hashes without selecting new semantic values.

The sole plan and authority register receive dated records. Their complete
preceding text is retained byte-for-byte. Historical revision fields remain
historical review anchors; they are not relabelled as the new source commit.

The current corpus is derived last from the final source, reader, workflow and
documentation bytes. Its 2,613 frozen pins and 34 additions remain unchanged.
Fifteen existing replacement rows acquire new current identities. Four already
frozen paths enter the replacement set: the existing recent-batch workflow,
the existing W1 literal test and the two Rust files. This gives 57 replacements
within the unchanged 2,647-path declared union. No path is dropped, and none of
these four paths is misclassified as a new corpus addition.

- Current overlay file SHA256:
  `ecfb66d739d170e59d92f6566929f5e00fbff83bdc0ad00a729121a8e69b321b`.
- Canonical current Git-blob map SHA256:
  `e2c215e484197f1c09be1649bb0875c0d48164c703ebfba2e931d84fe14b7498`.
- Complete 21-path patch: 41,682 bytes, SHA256
  `a39a230bbab9d5c2542ecf0cb1017227cd9d9aca90335487b17514071827e8be`.
- Total existing-path delta: 291 insertions and 57 deletions, including the
  already-reviewed Rust component delta of 139 insertions and four deletions.

The overlay reader still enforces the original bounded source traversal,
canonical-provider checks, independently fixed map, exact replacement/addition
rosters and false/null qualification. Its own source identity remains subject to
the original independent committed-source CI mechanism.

## Original validation actually executed

| Existing control entry | Executed methods | Result |
| --- | ---: | --- |
| PQ lifetime current controls | 25 | PASS |
| Authority/effect register controls | 18 | PASS |
| W1 lifetime current observation controls | 14 | PASS |
| Hash-use contract controls | 33 | PASS |
| PQ current composition controls | 60 | PASS |
| Joint consensus qualification controls | 35 | PASS |
| Fixed current-corpus roster | 18 current + 113 frozen-source controls | `PASS_METADATA_ONLY` |
| Original `InlineSourcePinTests` class | 3 | PASS |
| Total | 319 | 319 passed; no skipped, expected-failure or unexpected-success result |

The fixed corpus roster retains SHA256
`f9ff508f211fd8e6e14c80428ec8d06eb1ccf56c4715f9d3b9c88cb9ce62f899`.
Its original runner compared registered, started and successful test identities
with the complete required roster. The 113-method frozen-source module completed
naturally in 244.411 seconds; no test or subtest was filtered to reduce it. That
duration is a validation observation, not a performance claim for the candidate.

The original negative controls still exercise source omission and mutation,
symlinks, descriptor and pathname races, changed files with restored timestamps,
self-repinned input, replacement/addition roster changes, qualification
promotion, historical/current namespace confusion and six-successor semantics.
Many are deliberate synthetic source-integrity fixtures from the existing
repository. They do not become native deployment or cryptographic evidence.

Separately, all seven real current readers exit zero while retaining HOLD and
their original scope/false/null values. The corpus reader actually reads all
2,647 declared paths. The unchanged native inventory reports PASS for its
original 1,767-path roster. Final original project preflight in both `--dev` and
`--audit` modes passes, as does `git diff --check`.

The first post-binding inline invocation passed the changed store pin and then
stopped on an absent exact-parent `test_work_query_bound.py` fixture. That source
was restored from its original Git blob without edits. The full original guard
then passes all 26 literal checks, and all three original inline controls pass.
The initial missing-fixture refusal is retained.

## Independent preservation verification

`binding-independent-preservation-receipt.json` records an additional read-only
comparison against the original Git objects, separate from the mutation script:

- Each of the six parsed manifests has exactly the approved changed JSON paths.
  Every other semantic, historical and qualification field is equal.
- Reversing only the reviewed literals in the six readers, two tests and one
  workflow reconstructs their original full bytes. Thus their original
  predicates, assertion bodies, branches and resource limits are preserved.
- Removing the four approved corpus-roster lines and reversing its two hashes
  reconstructs the original corpus reader bytes.
- The original frozen corpus, guard, guard tests, descriptor reader, fixed
  control roster and runner retain their complete original bytes.
- The older `w1-qrom-current-source-observation-v1` record and its reader remain
  unchanged. The original native inventory also remains byte-identical.
- Removing the new dated sections reconstructs both original documents.
- The diff contains exactly the approved 21 existing paths. The fixed Rust
  identities and original component archive are unchanged after the controls.

Restoration uses explicit requests for exact-parent Git blobs, not implicit lazy
fetch, a replacement branch, fabricated fixtures or a reduced source roster.
The main restoration receipt records 1,823 files / 195,310,322 bytes, in addition
to 19 previously verified exact-parent copies. Twenty-five narrowly required
extra manifest/import sources and one inline fixture are recorded separately.
Every restored file is checked against its exact-parent Git blob before use.

## Retained limitations and publication requirements

The original canonical-plan shell calls whole-repository `check_repository.py`,
then `test_repository.py`, then the formal reference tests. Its local attempt
stops at the first command with
`missing/escaping file docs/modules/M00_FOUNDATION_PROTOCOL_TECHNICAL_SPEC_V1.md`.
The later two commands therefore did not execute. No reader, frozen pin,
repository check, or missing-path requirement was weakened to conceal that
sparse-input limitation. Complete committed-source CI remains required.

The native component sequence remains exactly as previously reported: original
production plus fixture v1 gives 0/2, candidate production with the same v1 gives
1/2, and the corrected new cold-recovery tail gives 2/2. The unchanged original
cold-publication control passes. There was no byte-identical final-fixture
before run. The final native coverage is 27 distinct cases, and the original
SQLite loader-directory boundary still says UNQUALIFIED. Those local results
do not satisfy a complete qualified host gate.

The official original ARM64 pressure observation remains zero confirmations
within its unchanged four-second window under the original 0.25-core policy.
No new pressure run, training run, source activation, reward or foundation-model
qualification occurs in this work. The candidate mechanism avoids repeated
arithmetic in the component cases; that is not proof that it closes the original
service-level confirmation gate.

The new commit parent remains exact9c. The narrow stacked PR base is
`fix/chain-semantic-receipt-bindings-20261129-c157`, the existing #1035 head.
#1035 itself targets
`fix/chain-development-payment-bindings-20261129-255f`; those two base choices
are distinct. The final read confirms #1035 is open, draft and unmerged with the
same exact head. AGENTS requests the ProfHepta / HeptaRuntime local channel.
The parent explicitly authorized this preparation to continue through the
existing GitHub connector authenticated as ProfHepta after confirming that no
HeptaRuntime-specific GitHub tool is exposed here. The actual connector must not
be relabelled as that local channel. Only immutable blob objects may be prepared
by this agent; commit, ref and PR creation remain with root after final review.
No branch, commit or PR has been created remotely by this agent.

The earlier read-only binding review and proposed identities are preserved as
preparation evidence. This report records their later implementation and actual
validation; it does not silently reinterpret earlier pending statements as
already-passing results.
