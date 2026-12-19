# Complete typed worker-journal components

Date: 2026-12-11. The integrated current-source Ubuntu 24.04 campaign passed all **172 tests**, with no errors, failures, or skipped tests. The exact 4,696 global source inputs, complete 4,700 declared input closure, and base commit remained unchanged before and after execution. This packet preserves that fresh integration result alongside the independently executed component handoffs and their prior failed attempts.

## Integrated current-source qualification

The [Ubuntu report](ubuntu-general-worker-report.json) and [outer receipt](ubuntu-general-worker-receipt.json) bind the fresh V6 run to Ubuntu 24.04 / glibc 2.39, Rust 1.95.0, and the unchanged pinned HIA compiler. The campaign consumed 1,174.319 seconds within its existing 1,200-second total budget; the general-worker command consumed 1,145.062 seconds. The outer process completed normally in 1,175.587 seconds, exit zero, without cancellation, retry, timeout, or truncated logs. The [authoritative runtime status](ubuntu-authoritative-process.json) records the durable terminal state.

The [global source map](ubuntu-source-before.json), [full declared source map](ubuntu-declared-source-before.json), and archived source copies preserve the actual qualified bytes. All 26 public headers are source-bound. The [16 metadata and ownership tests](root-checks-receipt.json), migration inventory, and expected retirement refusal also passed on the same frozen candidate. No original Rust implementation was modified or retired.

The [complete Ubuntu archive manifest](third-batch-ubuntu-general-worker-complete-evidence.manifest.json) binds every ordered part, all 283,462 logical members, raw commands, machine products, observations, original-policy builds, source copies, integration review, and root checks. Its combined archive is 272,921,848 bytes, SHA-256 `6092de1b50cebf49c68b358419de822a832a7b7a2fc036587850a128fc906304`; each stored part is at most 64 MiB. The producer and a [separate complete readback process](ubuntu-independent-readback.json) independently decoded every payload and resolved every internal hardlink to an earlier verified payload. Staging and extracted sources remain outside the repository.

Four V6 live permission fixtures have metadata-only records: two 21-byte mode-000 journal inputs and two 19-byte mode-0200 state inputs. Their exact paths, modes, inode/timestamps, owner proof SHA-256 values, and absence from each owner's actual retained-payload roster are checked. No declared retained evidence payload is omitted, no fixture permissions were changed, and no unreadable payload hash is invented. These are separate from the two historical WorkerState fixtures described below.

This result leaves about 25 seconds of total campaign headroom. Further components must address measured build or execution costs while preserving the fixed budget and complete test collection; this result does not authorize a wider timeout or omitted tests. Hosted CI was not executed by this local container run.

## Restored repository controls on the published base

The exact published base `c260bf5e6872ac4d2550ff88cbb583d1680880bb` was checked in a separate main-host checkout after restoring real Git blobs and all declared repository-evidence dependencies. All 1,836 tracked Markdown files were present, all 10,295 local link targets resolved, and the unmodified repository checker and all 58 repository tests passed. The [retained observations](repository-controls/receipt.json) and [complete observation archive](repository-controls/markdown-current-commit-controls-observations.manifest.json) preserve the earlier failed fetches, first missing-manifest failure, successful restoration maps, and raw checks.

This base result does not assert a fully hydrated checkout or the stricter whole-tree source-identity gate: 15,738 exact tracked files were materialized. Four reproducible Git transport packs are retained externally and are represented by exact identities and restore mappings rather than duplicated inside the observation archive. The base result is not silently relabelled as a qualification of later code.

## Concrete changes

The complete WorkerState parser is genuine HIA, replacing 27,984 bytes of business parser assembly with a 1,727-byte declared ABI bridge. The fixed compiler, its limits, the original Rust reference, and the ordinary public calling contract remain unchanged. The qualified parser object is composed with the existing HIA state advancement and actual writer.

Complete AckRecord and MessageIngressRecord parsers preserve the original derive's full-width integers, required/default/optional fields, field and sequence ordering, duplicate/unknown handling, deep ignored values, exact UTF-8/escape behavior, and error positions. Ingress includes all 22 outer fields and all five provenance fields; success returns a complete WJINGE01 record for the HIA encoder. These standalone parsers have no added 64 MiB or unknown-container-depth limit. Their raw journal caller still applies the original journal limits first.

The new Linux append owner preserves proposed-line CR/LF refusal and Value admission before filesystem effects, then admitted current-file reading and history validation, followed by count/byte capacity and append. In particular, a large valid proposed line does not receive an invented early capacity check. The complete concrete replacement owner encodes all MessageIngressRecord values before I/O, acquires the snapshot lock, reads the raw journal, compares its genuine HIA SHA-256, and invokes the actual atomic writer only on a match. Existing history is not JSON-decoded by replacement, matching the original operation.

The genuine HIA line planner preserves the exact original Rust lines/trim spans after reader UTF-8 admission. It removes LF and one preceding CR, skips Unicode whitespace-only lines, and preserves other bytes and physical line positions. It does not substitute a Value parser. The fixed HIA compiler has no offset/length buffer-subview instruction, so complete typed-read composition retains an explicit ABI subspan bridge as separate work.

## Independently executed qualification

| Component | Actual retained qualification | Scope |
| --- | --- | --- |
| WorkerState parser composition | 3 tests, 21.092 s; 29,546 parser pairs, 1,211 transaction pairs, 43 protocol pairs; separate 4 C11/C++17 processes and 68 calls | Original ordinary gates remain distinct from historical loader holds |
| Complete Ack decoder | 4 tests, 56.886 s; Direct 16,824 / Selfhost 16,832 original pairs, zero differences | Full u128, fields/options, ignored values, actual 64 MiB and 64 MiB + 1 |
| Complete ingress decoder | 4 tests, 67.081 s; Direct 17,861 / Selfhost 17,869 original pairs, zero differences | All 22 + 5 fields, full u128/i32, options/order/errors and large calls |
| Complete append owner | Ubuntu 5 tests, 44.079 s; 60 transactions, 38 protocol pairs, persistent six-request pair, 4 C/C++ processes / 20 calls | Host predecessor PASS and initial failed build remain retained |
| Complete ingress encoder | 5 tests, 19.603 s; 974 Direct/Selfhost observations | Real 100,000 records, exact 64 MiB output and corresponding refusals |
| Raw snapshot digest | 3 tests, 17.742 s; 534 observations | Real 64 MiB match/mismatch and atomic oversize refusal |
| Concrete replacement owner | Latest source-bound 5 tests, 35.572 s; 93 unchanged inputs, 48 functional pairs, persistent three-request pair, six framing/argument pairs, 4 C/C++ processes / 20 calls | All-field encoding, stale preservation, capacities, filesystem modes and inode effects |
| Admitted line planner | 4 tests, 18.088 s; 471 observations, Direct 233 / Selfhost 238 | All Rust Unicode whitespace, CRLF, actual 64 MiB and 100,000-record plans |

The original Rust comparators remain explicit evidence inputs. The replacement comparator retains the original locked workspace SHA-256 asm feature profile rather than changing the lock to satisfy a smaller fixture. The line planner uses the exact Rust standard-library lines and trim expressions as a byte-span observer; it does not claim to recompile the complete original journal by itself.

## Source integration and portability

The scoped source roster contains 91 paths and seven new includes keys. Full component manifests from isolated lanes are not copied over the integration manifest. Six existing append dependencies are compared byte-for-byte. The WorkerState changes require merging the already-qualified GNU assembler object-storage normalization with the new parser object composition. The only textual merge conflict is resolved by preserving both imports and both validation paths. No instruction, symbol, or relocation check is removed.

The append Ubuntu reference includes 824 bytes of zero file padding that normalize to the unchanged 62,632-byte HIA-emitted object. The same reviewed storage-only normalization remains in the writer and next-task reference construction. Raw assembled objects and their canonicalization receipts remain in the archives.

The migration registry is 546 kernels and 176 foundations, covering 961 HIA files. The seven new test evidence paths remain under the existing always-retained general-worker directory. The 37 CI groups, 20-minute general-worker budget, original Rust packages, and retirement refusal remain unchanged. Source capture explicitly includes the new encoder, digest and line-planner contracts and all new platform build interfaces.

## Complete evidence packets

[packets.json](packets.json) binds all copied files, ordered archive parts, handoff identities and explicit fixture exclusions. The per-component immutable seals and handoffs are:

- [WorkerState seal](state/sealed.json) and [handoff](state/handoff.json).
- [Ack decoder seal](ack/sealed.json) and [handoff](ack/handoff.json).
- [Ingress decoder seal](ingress/sealed.json) and [handoff](ingress/handoff.json).
- [Append seal](append/sealed.json) and [handoff](append/handoff.json).
- [Replacement and digest seal](replace/sealed.json) and [handoff](replace/handoff.json).
- [Ingress encoder seal](encode/sealed.json) and [handoff](encode/handoff.json).
- [Line planner seal](lines/sealed.json) and [handoff](lines/handoff.json).

Archive parts preserve the entire declared source/build/observation evidence, raw commands, actual machine objects and prior failed attempts. Each packet has independent complete archive readback evidence; integration copying verifies every copied file and the ordered combined stream identity. The large concatenated append archive is represented by its exact ordered bounded parts, without retaining a redundant over-limit Git blob.

Two live mode-0200 WorkerState permission-fixture payloads remain unreadable by the ordinary account. They are outside the owner's declared retained-payload roster. Their exact metadata and observed EACCES are preserved; the fixture files are not chmodded and no payload hash is invented. All other packets declare zero payload exclusions. Every declared retained evidence payload remains archived.

## Limits still open

These finite components do not claim complete chain or worker replacement. Reviewed OS/ABI assembly sequencing remains explicit. Full typed-journal-read composition and subsequent Worker/Node wiring continue separately. Generic arbitrary-T encoding/replacement, allocator/panic/unwind equivalence, independent historical dynamic-loader qualification, other targets, and stronger power-loss durability are not inferred from ordinary successful calls. All 26 original packages remain, zero retirements are accepted, and the nine project-wide gates remain open.
