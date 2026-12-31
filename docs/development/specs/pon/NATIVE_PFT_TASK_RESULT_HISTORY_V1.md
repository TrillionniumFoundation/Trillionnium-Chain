# Native PFT Historical Result Retention V1

Status: experimental local owner composition, not production qualification or a portable settlement protocol.

## Purpose and interfaces

The original native TSC1 task-to-PFT method returns an in-memory observation after the original Node/journal Begin. Lost output does not reset Begin or allow recomputation.

The recorded wrapper retains the existing observation bytes in the same Node WAL before returning Stored. It calls the unchanged execute_selected_pft_task_v1 and writes only after its actual Computed branch. No public importer can turn bytes/history into NativePftTaskReadoutV1 or a current grant. There are no new cost, Complete, delivery or payment commands. The original six journal events and Pin limits remain unchanged.

NativePftTaskHistoricalResultV1 contains checked historical binding, contract, payer, Begin, checkpoint, complete request, revision/generation, shape, output and unchanged preimage. Clone copies data only. NativePftTaskResultViewV1 contains a record count/head, captured native head/generation and optional result.

query_native_pft_task_result_v1 returns history. None means only no retained result in that audited snapshot, not proof that computation/commit never occurred. The recorded wrapper returns Stored, Recovered, or the original NoDispatch(Pending/Done). Errors are not terminal task failure.

A history hit still compares claim/original journal binding, complete request preimage and actual candidate/input through the original pinned loader. It does not consult live selection or call the resource callback. Retrieval grants no current selection, target, resource or FinalUse authority.

## Storage and strict content

The fresh namespace pon-native-pft-task-result-history-v1 has one row per claim and one complete sorted-set head. Both use the existing native.sqlite WAL, exclusive lease, namespace and atomic owner.

The limit is 128 records of at most 96 KiB each: at most 12 MiB observation payload, not physical SQLite/WAL space. Content remains the original trnm.pft.native-task-observation.v1 preimage, not a new manifest.

The decoder checks exact domains/profiles, complete version, all 26 pins/four dimensions, original canonical binding and bounded canonical JSON, checked lengths/caps, no trailing bytes, valid shape, exact output size, finite binary64 values, frozen task scope and evaluation cap. The Node separately checks actual original Pin/Begin, complete historical contract/source row, native context/anchor and exact retained reconciliation prefix. Decoding is content consistency, not numerical recomputation or authenticated execution proof.

Prefix detection uses CAST(key AS TEXT), then rejects non-text keys, invalid key encoding, non-blob/oversized values, unknown rows, missing/mismatching head and excess records. BLOB keys cannot silently become absence.

## Original owner transitions

The private writer re-reads original owner material and rebuilds the preimage. Within the original Immediate transaction, it checks actual State/anchor/pins/reconciliation/journal, writes content plus CAS head and fully reads back. It uses original read_active/record primitives because the public funding reader opens another transaction. Only the original Task Pin's Legacy/AuthenticatedV1 backends are supported; no Growth support is inferred.

The original delivery observer normally opens its own Deferred transaction. An explicit private snapshot reader shares its complete ancestry/transition and namespace/head checks while borrowing the result owner's already-open transaction. Normal callers retain the original transaction/rollback path. The borrowed path refuses without an existing transaction; it neither opens another owner nor skips delivered Tasks when another claim is computed.

Exact same-claim bytes are idempotent. Different bytes are refused without overwrite. Original namespace, storage-context, active-state and commit checks remain. Post-commit readback failure is uncertain acknowledgement, not permission to clear Begin.

Query audits all result content/head and schema/parameters/genesis in one Deferred Node snapshot. It releases that snapshot before original journal-prefix/snapshot and operation checks; a later original payment observer may open its own transaction. Namespace/storage context are checked at return. The returned Node view precedes the separate journal observation. Captured pins that conflict with later journal state must refuse under original rules. No cross-owner atomic snapshot or synchronous current grant is claimed.

| Cut or loss | Recovery |
| --- | --- |
| Native Begin consumed but journal Begin absent | Original reconciliation; no redispatch |
| Journal New or computation, before result COMMIT | Pending with no retained result; no automatic requeue |
| Successful result COMMIT, lost acknowledgement | Exact cold history; matching retry returns Recovered |
| Partial content/head loss or malformed content | Integrity refusal |
| Entire result namespace and head disappear | No retained result observed; existing Begin forbids redispatch, while original owners determine Pending, Done or refusal |
| All owners and recovery evidence roll back together | Unresolved common-rollback boundary |

The TCA1 selection floor does not protect this result namespace. No independent result-retention floor is added.

## Validation and remaining scope

Targeted controls use original signed TSC1/Node/journal, actual PFT and the real Unix floor process. They exercise cold exact retry, changed request/input refusal, original memory-only behavior, strict malformed records with matching internal head, BLOB-key/partial namespace damage, total namespace loss, storage-context changes and an older legitimate journal prefix.

The later-payment control uses the original authored NoGain/cost/target-receipt fixture and checks its existing declared native payment path. All physical-cost, authenticated-target, actual-use and learning-bonus flags remain false. This history API does not prove that a future Complete or payment authenticated these same numerical bytes. Additional controls compute a second real Task after the first has a delivery/payment pin, and compare ordinary and borrowed snapshot rejection on the same altered delivery expectations.

Real child processes pause before or after the original WAL COMMIT, then receive SIGKILL. An independent SQLite reader sees neither or both result rows. Cold owners must recover Pending before COMMIT or exact history after COMMIT, with no repeated computation/accounting. The control socket carries a phase byte only, never recovery output. Actual terminal outcomes and source/binary identities belong in separate acceptance evidence.

This is bounded local result/acknowledgement recovery only when R committed and remains retained. Pre-result Pending liveness, authorized abort/requeue, authenticated target receipt, independent physical costs, actual consumer use, evaluation/utility, distributed availability, settlement eligibility and common rollback remain separate work. No throughput, training-quality or consensus-security qualification follows.
