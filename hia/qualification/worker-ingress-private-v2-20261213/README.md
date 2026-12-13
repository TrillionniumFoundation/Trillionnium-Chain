# Worker ingress consumer and private automatic v2 qualification

This record separates completed source-bound observations from open runtime and
retirement obligations. Passing a pure component, static library, or source pack
does not qualify the complete Worker, Node, consensus, or chain.

## Exact implementation intervals

| Commit | Change |
| --- | --- |
| `cc7cbf3f4c723bb881038554785fe3f701144258` | Preserve automatic-v2 and ingress success/failure observations in the existing Worker CI group. |
| `ffeeae9ad6f5354a777470509c4e6dea50819c4a` | Wire genuine HIA ingress mutation into the ordinary Worker and implement automatic-v2 owned diagnostics. |
| `d2de7e45588d84ba578d341eca3c53f19f5fd764` | Carry the complete ingress source closure in the distributed Worker source pack. |
| `384eae91288214a649e5d92f13d5d232560f858d` | Package the complete shared private owner as one reproducible static archive. |

The frozen original Worker remains
`906e6320803fc3218f0f3b87de4d1c714873b2c4`, with Rust tree
`738781c06b435f19267409b39bbda6eefcc90ca3`. Its 383 unit tests and two integration
suites of five tests each are retained. The Cargo workspace still has 26 original
packages and two migration auxiliaries. The lockfile SHA-256 remains
`6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f`.

## Ingress mutation in the ordinary Worker

The existing candidate feature plus
`TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE=selfhost` selects the genuine HIA
mutation between the original snapshot and CAS operations on x86-64 GNU/Linux.
The unselected build retains the original Rust implementation; unsupported or
inconsistent selections fail at build time. There is no runtime retry through
another implementation.

The bridge carries all 22 fields, complete integer widths, all Option values,
nested provenance, UTF-8, embedded NUL, and distinct absent versus empty strings.
It preserves first-error ordering, updates all matching records, and does not
save on a no-match result. The original 1,068-byte mutation body is retained
under the unselected configuration. Output is measured before allocation and
publication, and the complete native return word is checked.

The static archive is 117,982 bytes, SHA-256
`b77dffad88636f3be907bf7f4be9dc8a082034e1771024cfdc5159707fd3975d`.
Its complete 117,106-byte HIA text has SHA-256
`16c077c1b23793652ba26bcffc29d8b2bb1348bf43a21f3214771f6f20a08b54`.
The ordinary and test Worker images were checked against the entire text, not
only a symbol or entry prefix. The native mutation imports no host callbacks.

Fresh pure-component qualification on the committed `ffeeae9` source passed
both existing unittest methods, including:

- 4,105 original-Rust/native comparisons and 1,285 actual HIA encoder cases;
- 12,223 capacity, 2,708 private-input, and 1,032 workspace controls;
- all seven original request-status tests;
- eight large cases, including 100,000 records and boundaries around 64 MiB.

The separate four-profile **build, roster, and final-image gate** passed on that
same source. It retained 571 exact source inputs and all original tests:

| Profile | Discovered unit tests | Integration rosters |
| --- | ---: | --- |
| Default | 390 | 5 + 5 |
| Feature present, native profile unselected | 390 | 5 + 5 |
| Ingress | 396 | 5 + 5 |
| Ingress + Log + Ack + TaskLock | 410 | 5 + 5 |

These counts are discovery/build observations, not a claim that this gate ran
every test. Five new semantic tests executed successfully in the original
executor. The sixth actual-flush test failed before entering the ingress
operation because the unchanged descendant cleanup could not read its procfs
thread-children entry. The failure is retained. The unchanged complete runtime
suite is a separate observation; it must be recorded before claiming runtime
qualification of these four profiles.

## Automatic v2 owner and diagnostic ownership

The versioned `WPAUTO02` owner returns a separate immutable `WARDS002` mapping
for diagnostic data. Result words 35–38 describe move-only ownership. Explicit
release clears the ownership words only after successful unmapping, preserves
them when the OS rejects release, and accepts repeated release of an empty
value. Automatic v1, raw manual, typed manual, and automatic v2 use the same
context, mutex, File image, and statx cache.

Fresh committed-source allowed-scope observations passed 421 ordinary pairs,
42 actual I/O-fault pairs, 13 full-capacity pairs, and nine diagnostic-history
pairs: 485 pairs total. All 81 complete owned diagnostic payloads matched.
C11/C++17 at O0/O2 passed four lifetime clients and four 18-call reuse clients.
Manual-first and automatic-first real mutex waits and explicit clock refusal
also passed. All 356 source inputs were unchanged.

The dynamic owner is 1,378,752 bytes, SHA-256
`67b553e01c9b106bbe979de71f081fbf550db9ea2c6775a4edc88f799b9e784b`.
The allowed-scope proof is 1,720,214 bytes, SHA-256
`fd876d26bfb6d92fef9b934d2407b13ba9a1d08e93a9ff9c21863778ef76dccd`.
Its status is `PASS_FOR_RECORDED_SCOPE`, not complete filesystem qualification.

The unchanged six-test owner gate remains **OPEN**: the original named-inode
observation was refused with `PTRACE_SEIZE` / `EPERM`. That denied operation was
not retried on another host, and no privilege or timeout change was made.

## Complete private-owner static archive

The [static owner](../../platform/worker_private_automatic_submission_v2/STATIC_OWNER.md)
adds packaging and ordinary direct consumers. It preserves 16 genuine object
members, 11 complete HIA code bodies, six unchanged public entry points, and
exactly four runtime imports: `__errno_location`, `calloc`, `clock_gettime`, and
`free`. Only two nonpublic clock names change in static object copies; strict
object checks preserve instruction, constant, and relocation bytes. An actual
partial link with the frozen Ack archive passes.

The archive is 1,381,714 bytes, SHA-256
`324523d0509ea25ad66e270d12ab53cf6b37333e31cd0c53cb482aceef9a50e7`.
Two archive constructions are identical. Eight direct-static/dynamic pairs
cover C11/C++17 at O0/O2, the original 24-call reusable fixture, and owned
diagnostic lifetime/release. Eight final static ELF images each contain all 11
complete HIA bodies and one shared context/cache. Comparisons include complete
stdout, retained filesystem bytes, diagnostic payloads, and stable result words;
cross-process device, inode, and address identities are explicitly excluded.

Changed-HIA-byte, missing-section-plan, and duplicate-owner controls all reject
the invalid artifact before execution. Final r3 qualification and independent
readback after commit passed. The 360-input source map is identical after
integration onto `d2de7e4`; the four added implementation files are unchanged.
The r3 proof is 383,891 bytes, SHA-256
`58eb8215f0b0db4c7a83cc3dfffe7500f5150abecd3efacd18008c1ac7ce2a75`.
The [qualification summary](owner-static-qualification-summary.json) and
[complete 360-source identity map](owner-static-qualified-sources-360.json.gz)
retain the exact artifact and source bindings.

The initial r1 lifetime-client compilation failure is retained. Its correction
only added the existing automatic-v1 header declaration. Successful r2 is also
retained; r3 uses the precise payload-and-stable-words comparison description.
This static gate does not use ptrace or qualify original-Rust semantics again.
It does not select a Worker private-submission profile.

## Actual distributed-source consumer

The source inventory grows from 1,978 to 1,992 rows. Every original row remains
byte-identical; no source is removed. The new `--with-ingress` gate genuinely
compiles the `include_bytes!` extractor, writes a 37,108,540-byte source pack
without `.git`, builds the combined Worker, recovers the native archive object
from that pack, and compares all 117,106 bytes in the final Worker image.

The original 29 default and 37 Log source controls are retained. Combined mode
has 41 controls, with four additional ingress controls. Only two reviewed
current-source blob identities in the PQ corpus changed alongside the source
inventory; all acceptance flags and unrelated corpus entries remain unchanged.

The exact committed `d2de7e4` complete gate passed on AI395 in 17.89 seconds.
All tracked source and the commit/tree remained unchanged. Earlier observations
remain separate: the cloud committed-source extractor was terminated by signal
9, and the first remote attempt failed because `TRNM_HIA_RUSTC` was absent.
The successful run used the pinned original rustc and its own compiler scratch
directory, without changing any test or deadline.

## Repository and workspace gates

Exact `d2de7e4` source passed the full default and all-feature Cargo graphs:
28 workspace packages, respectively 185/190 dependency nodes and 421/441 edges.
Workspace formatting and all-target/all-feature strict Clippy passed. The
successful Clippy process took 28.306 seconds with the original 240-second
command limit and two build jobs. Earlier cloud signal-9 and remote temporary
filesystem quota failures remain recorded.

The [raw global receipts](d2de-global-guards-v1.tar.xz) and
[command summary](global-guards-summary.json) bind commit
`d2de7e45588d84ba578d341eca3c53f19f5fd764` and tree
`a5ef642469f8cd50b933376c94f8cda9f4289b3d`. The nine-command gate passed raw source
checks before and after, repository/Markdown validation, current PQ corpus
validation, and 242 regression tests: 113 PQ, 28 project-boundary, 43 source
integrity, and 58 repository tests. It read 47,646 tracked entries and
7,795,796,729 source bytes, 10,581 local Markdown links, and 1,645 Rust files.
The 2,613 exact PQ blobs and six upstream heads still yield `HOLD_NO_GO`.
These results do not assert that queued hosted workflows have completed.

After static-owner integration, exact `384eae9` also passed complete raw-source
checks before and after, migration inventory validation, and repository/Markdown
checks. The [committed-source receipts](static384-global-guards-v1.tar.xz) bind
tree `b265e07f496e5c6404f42783e76886a9c401437d`, 47,650 tracked entries, and
7,795,847,067 source bytes. The Rust source tree is unchanged from `d2de7e4`;
the prior Cargo and strict-Clippy results describe that identical Rust tree.

## Remaining obligations

The migration inventory remains 558 kernels, 188 foundations, and 991 HIA
source files. All 26 original Rust packages remain, with zero accepted
retirements. The nine global gates remain OPEN: system I/O, persistent Node,
cryptography, Node integration, service budget, cross-target support, actual
model loop, consensus research, and retirement.

In particular, an ordinary Worker private caller still requires a complete
typed/error/ownership bridge and explicit source-version integration. The typed
manual entry lives in `main.rs`, whose complete bytes are bound by all three
frozen TaskLock/Ack/Log manifests. A new cfg splice cannot silently change those
existing identities. Original allocation, clock panic, mutex poisoning, unwind,
and source-location obligations must be qualified independently. The original
stack cannot be removed and no production activation is accepted.
