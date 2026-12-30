//! Bounded historical result retention in the original Node WAL owner.
//! This namespace adds no journal event, current-use token or accounting right.
use super::*;
use crate::pft_native_loader_v1::task_history::{
    NativePftRecordedTaskOutcomeV1, NativePftTaskHistoricalResultV1, NativePftTaskResultViewV1,
};

mod decode;
mod versioned_v2;

const RESULT_PREFIX: &str = "pon-native-pft-task-result-history-v1:claim:";
const RESULT_HEAD: &str = "pon-native-pft-task-result-history-v1:head";
const RESULT_LIMIT: usize = 128;
type RawResults = BTreeMap<Hash, Vec<u8>>;

fn result_head(results: &RawResults) -> Option<Hash> {
    if results.is_empty() {
        return None;
    }
    let mut bytes = Vec::new();
    for (claim, raw) in results {
        bytes.extend_from_slice(claim);
        bytes.extend_from_slice(&(raw.len() as u32).to_le_bytes());
        bytes.extend_from_slice(raw);
    }
    Some(hash(
        b"pon-native-pft-task-result-history-set-v1",
        &[&bytes],
    ))
}

impl Node {
    fn read_native_pft_result_bytes_v1(&self) -> Result<RawResults> {
        let mut query = self.db.prepare(
            "SELECT typeof(key),length(CAST(key AS BLOB)),substr(CAST(key AS BLOB),1,?3),typeof(value),length(value),substr(value,1,?1) FROM metadata WHERE CAST(key AS TEXT) GLOB 'pon-native-pft-task-result-history-v1:*' ORDER BY key LIMIT ?2",
        )?;
        let rows = query
            .query_map(
                params![
                    MAX_OBSERVATION_PREIMAGE_BYTES + 1,
                    RESULT_LIMIT + 2,
                    RESULT_PREFIX.len() + 65
                ],
                |row| {
                    Ok((
                        row.get::<_, String>(0)?,
                        row.get::<_, usize>(1)?,
                        row.get::<_, Vec<u8>>(2)?,
                        row.get::<_, String>(3)?,
                        row.get::<_, usize>(4)?,
                        row.get::<_, Vec<u8>>(5)?,
                    ))
                },
            )?
            .collect::<std::result::Result<Vec<_>, _>>()?;
        ensure(rows.len() <= RESULT_LIMIT + 1, "PFT_RESULT_RECORD_LIMIT")?;
        let mut results = RawResults::new();
        let mut retained_head = None;
        for (key_kind, key_length, key_raw, kind, length, raw) in rows {
            ensure(
                key_kind == "text"
                    && key_length <= RESULT_PREFIX.len() + 64
                    && key_raw.len() == key_length
                    && key_raw.is_ascii(),
                "PFT_RESULT_KEY",
            )?;
            let key = String::from_utf8(key_raw).map_err(|_| "PFT_RESULT_KEY")?;
            ensure(
                kind == "blob" && length <= MAX_OBSERVATION_PREIMAGE_BYTES && raw.len() == length,
                "PFT_RESULT_BYTES",
            )?;
            if key == RESULT_HEAD {
                retained_head = Some(raw.as_slice().try_into().map_err(|_| "PFT_RESULT_HEAD")?);
                continue;
            }
            let decoded = decode::decode(&raw)?;
            let claim = decoded.binding.claim;
            ensure(
                key == format!("{RESULT_PREFIX}{}", hex::encode(claim)),
                "PFT_RESULT_CLAIM",
            )?;
            ensure(results.insert(claim, raw).is_none(), "PFT_RESULT_DUPLICATE")?;
        }
        ensure(retained_head == result_head(&results), "PFT_RESULT_HEAD")?;
        Ok(results)
    }

    fn audit_native_pft_result_v1(
        &self,
        decoded: decode::Decoded,
        pins: &BTreeMap<Hash, Pin>,
        records: &[Record],
    ) -> Result<NativePftTaskHistoricalResultV1> {
        let binding = &decoded.binding;
        let pin = pins.get(&binding.task).ok_or("PFT_RESULT_PIN_REQUIRED")?;
        ensure(
            pin.version == 2
                && pin.binding()?.as_ref() == Some(binding)
                && pin.started_at.as_ref() == Some(&decoded.begin),
            "PFT_RESULT_ORIGINAL_BEGIN",
        )?;
        self.check_task_operation_anchor_v1(&decoded.begin)?;
        let state = self.state_at(decoded.begin.block)?;
        let row = state
            .get(&NativeFundingSourceV1::Task(binding.task).key())
            .ok_or("PFT_RESULT_SOURCE_ABSENT")?;
        let contract = funded_service_v1::read_contract(binding.task, row, &self.settings.app)?
            .ok_or("TASK_OPERATION_CONTRACT_REQUIRED")?;
        ensure(
            contract.terms == decoded.contract
                && contract.contract_digest == binding.contract_digest
                && contract.payer == pin.payer
                && row == &decoded.source_row
                && row["status"] == "reserved"
                && row["remaining"] == contract.terms.budget
                && contract.delivered_output.is_none()
                && decoded.begin.height < contract.terms.delivery_deadline,
            "PFT_RESULT_HISTORICAL_SOURCE",
        )?;
        let binding_id = binding.id().map_err(budget_error)?;
        ensure(
            records.iter().any(|record| {
                let observed = &record.observation;
                observed.claim == binding.claim
                    && observed.task == binding.task
                    && observed.binding == binding_id
                    && observed.anchor == decoded.begin
                    && observed.checkpoint.native(&observed.anchor) == decoded.checkpoint
            }),
            "PFT_RESULT_RECONCILED_PREFIX",
        )?;
        Ok(NativePftTaskHistoricalResultV1 {
            binding: decoded.binding,
            contract: decoded.contract,
            payer: contract.payer,
            begin: decoded.begin.native(),
            checkpoint: decoded.checkpoint,
            request: decoded.request,
            selection_revision: decoded.selection_revision,
            model_generation: decoded.model_generation,
            shape: decoded.shape,
            output: decoded.output,
            preimage: decoded.preimage,
        })
    }

    fn audit_native_pft_results_v1(
        &self,
        pins: &BTreeMap<Hash, Pin>,
        records: &[Record],
    ) -> Result<(RawResults, BTreeMap<Hash, NativePftTaskHistoricalResultV1>)> {
        let raw = self.read_joint_pft_result_bytes_v2()?;
        self.validate_native_pft_target_intents_v1(pins)?;
        let mut checked = BTreeMap::new();
        for (claim, bytes) in &raw {
            checked.insert(
                *claim,
                self.audit_native_pft_result_v1(decode::decode(bytes)?, pins, records)?,
            );
        }
        Ok((raw, checked))
    }

    // Called by the original cold-open pin audit. Never call ready/public query:
    // those methods are not an independent owner and may recurse during open.
    pub(in crate::store::task_operation_v2) fn validate_native_pft_task_results_v1(
        &self,
        pins: &BTreeMap<Hash, Pin>,
    ) -> Result<()> {
        let records = self.read_task_operation_reconciliations_v2(pins)?;
        self.audit_native_pft_results_v1(pins, &records)
            .map(|_| ())
            .map_err(Error::local_integrity)
    }

    /// Read retained historical data, never a current execution permission.
    ///
    /// All result rows and their head are checked in one Node read transaction.
    /// After releasing it, the original journal is separately audited against
    /// both retained Node reconciliation and the result's original prefix. The
    /// original operation audit can open its own payment read transaction.
    /// This is not an atomic snapshot across those owners. None means only that
    /// this Node snapshot retains no result, not that no computation occurred.
    pub fn query_native_pft_task_result_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        claim: Hash,
    ) -> Result<NativePftTaskResultViewV1> {
        self.ready()?;
        let tx = rusqlite::Transaction::new_unchecked(
            &self.db,
            rusqlite::TransactionBehavior::Deferred,
        )?;
        self.storage_context()?;
        let active = self.active()?;
        let pins = self.task_operation_pins_v1()?;
        self.validate_task_operation_history_in_snapshot_v1(&pins)?;
        let records = self
            .read_task_operation_reconciliations_v2(&pins)
            .map_err(Error::local_integrity)?;
        let (raw, mut checked) = self
            .audit_native_pft_results_v1(&pins, &records)
            .map_err(Error::local_integrity)?;
        let result = checked.remove(&claim);
        let latest = records
            .last()
            .map(|r| r.observation.checkpoint.native(&r.observation.anchor));
        let view = NativePftTaskResultViewV1 {
            record_count: raw.len(),
            result_head: self.joint_pft_result_view_head_v2()?,
            native_head: active.0,
            native_generation: active.1,
            result: result.map(Box::new),
        };
        self.namespace()?;
        tx.commit()?;
        self.namespace()?;
        if let Some(result) = view.result.as_deref() {
            let current = journal
                .verify_checkpoint(&result.checkpoint)
                .map_err(budget_error)?;
            let (snapshot, after) = journal
                .snapshot_after_checkpoint(claim, latest.as_ref())
                .map_err(budget_error)?;
            ensure(after == current, "PFT_RESULT_JOURNAL_CHANGED")?;
            self.verify_operation_snapshot_v2(&snapshot, &pins)?;
            let begun = snapshot.begun.as_ref().ok_or("PFT_RESULT_JOURNAL_BEGIN")?;
            ensure(
                snapshot.binding == result.binding
                    && begun.new_execution
                    && begun.contract.anchor == result.begin,
                "PFT_RESULT_JOURNAL_BINDING",
            )?;
        } else if let Some(checkpoint) = &latest {
            journal
                .verify_checkpoint(checkpoint)
                .map_err(budget_error)?;
        } else {
            journal.checkpoint().map_err(budget_error)?;
        }
        self.namespace()?;
        self.storage_context()?;
        Ok(view)
    }

    // The original funding reader starts its own Deferred transaction. The
    // result writer already holds the original Node Immediate transaction, so
    // use that reader's unchanged read_active/record primitives in this snapshot.
    // Native task Pins already restrict this composition to these two backends.
    pub(super) fn check_pft_result_write_fence_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        before: &PftTaskFence,
    ) -> Result<()> {
        ensure(
            !self.db.is_autocommit(),
            "PFT_RESULT_WRITE_TRANSACTION_REQUIRED",
        )?;
        ensure(
            matches!(
                self.state_backend,
                StateBackend::Legacy | StateBackend::AuthenticatedV1
            ),
            "PFT_RESULT_BACKEND",
        )?;
        self.check_native_money_observation_epoch(before.epoch)?;
        self.namespace()?;
        self.storage_context()?;
        let (block, generation, state) = self.read_active()?;
        ensure(
            (block, generation) == (before.epoch.0, before.epoch.1),
            "STALE_VIEW",
        )?;
        let record = self.record(block)?;
        let source = NativeFundingObservationV1 {
            anchor: NativeBudgetAnchorV1 {
                network: self.settings.network(),
                parameters: self.settings.parameters(),
                genesis: self.settings.genesis(),
                block,
                state_root: record.root,
                height: record.height,
                generation,
            },
            source: before.source.source,
            row: state.get(&before.source.source.key()).cloned(),
        };
        ensure(
            source.anchor == before.source.anchor && source.row == before.source.row,
            "PFT_TASK_SOURCE_CHANGED",
        )?;
        let pins = self.task_operation_pins_v1()?;
        self.validate_task_operation_history_in_snapshot_v1(&pins)?;
        ensure(
            pins == before.pins
                && self.read_task_operation_reconciliations_v2(&pins)? == before.records,
            "PFT_TASK_OWNER_CHANGED",
        )?;
        ensure(
            journal
                .verify_checkpoint(&before.checkpoint)
                .map_err(budget_error)?
                == before.checkpoint,
            "PFT_TASK_JOURNAL_CHANGED",
        )?;
        self.namespace()?;
        self.storage_context()?;
        self.check_native_money_observation_epoch(before.epoch)
    }

    // Only the original opaque New-path value reaches this writer. The original
    // observation is rederived from checked owner material, not accepted as an
    // arbitrary caller blob or reconstructed current-use token.
    pub(super) fn retain_native_pft_task_result_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        output: &NativePftTaskReadoutV1,
    ) -> Result<Box<NativePftTaskHistoricalResultV1>> {
        self.retain_native_pft_task_result_in_namespace_v2(journal, output, false)
    }

    pub(super) fn retain_native_pft_target_result_v2(
        &self,
        journal: &NativeTaskOperationStoreV2,
        output: &NativePftTaskReadoutV1,
    ) -> Result<Box<NativePftTaskHistoricalResultV1>> {
        self.retain_native_pft_task_result_in_namespace_v2(journal, output, true)
    }

    fn retain_native_pft_task_result_in_namespace_v2(
        &self,
        journal: &NativeTaskOperationStoreV2,
        output: &NativePftTaskReadoutV1,
        target_bound: bool,
    ) -> Result<Box<NativePftTaskHistoricalResultV1>> {
        let source =
            self.read_pft_task_source_v1(journal, output.binding.claim, &output.request)?;
        let begun = source
            .snapshot
            .begun
            .as_ref()
            .ok_or("PFT_RESULT_JOURNAL_BEGIN")?;
        ensure(
            source.snapshot.binding == output.binding
                && source.contract == output.contract
                && source.payer == output.payer
                && source.fence.checkpoint == output.checkpoint
                && begun.new_execution
                && begun.contract.anchor == output.begin
                && source.fence.epoch.0 == output.begin.block
                && source.fence.epoch.1 == output.begin.generation
                && source.snapshot.costs.is_none()
                && source.snapshot.completion.is_none()
                && source.snapshot.delivery.is_none()
                && source.snapshot.payment.is_none(),
            "PFT_RESULT_COMPUTED_OWNER",
        )?;
        ensure(
            observation_preimage(
                &output.binding,
                &output.contract,
                output.begin,
                &output.checkpoint,
                &output.request,
                &output.readout,
                &source.fence.source,
            )? == output.preimage,
            "PFT_RESULT_COMPUTED_BYTES",
        )?;
        let expected = self.audit_native_pft_result_v1(
            decode::decode(&output.preimage)?,
            &source.fence.pins,
            &source.fence.records,
        )?;
        let (all_before, _) =
            self.audit_native_pft_results_v1(&source.fence.pins, &source.fence.records)?;
        let bound_before = self.read_bound_pft_result_bytes_v2()?;
        let before = if target_bound {
            bound_before.results.clone()
        } else {
            self.read_native_pft_result_bytes_v1()?
        };
        if let Some(retained) = all_before.get(&output.binding.claim) {
            ensure(retained == &output.preimage, "PFT_RESULT_CLAIM_CONFLICT")?;
            ensure(
                !target_bound || bound_before.results.contains_key(&output.binding.claim),
                "PFT_RESULT_LEGACY_NOT_DELIVERABLE",
            )?;
            self.storage_context()?;
            self.namespace()?;
            return Ok(Box::new(expected));
        }
        ensure(all_before.len() < RESULT_LIMIT, "PFT_RESULT_RECORD_LIMIT")?;
        let mut next = before.clone();
        next.insert(output.binding.claim, output.preimage.clone());
        let mut all_next = all_before.clone();
        all_next.insert(output.binding.claim, output.preimage.clone());
        let (prefix, head_key) = if target_bound {
            (versioned_v2::PREFIX, versioned_v2::HEAD)
        } else {
            (RESULT_PREFIX, RESULT_HEAD)
        };
        let key = format!("{prefix}{}", hex::encode(output.binding.claim));
        let storage_head = |rows: &RawResults| {
            if target_bound {
                versioned_v2::head(rows, bound_before.witness)
            } else {
                result_head(rows)
            }
        };
        let next_head = storage_head(&next).ok_or("PFT_RESULT_HEAD")?;
        self.atomic(|| {
            self.storage_context()?;
            self.check_pft_result_write_fence_v1(journal, &source.fence)?;
            let (actual, _) =
                self.audit_native_pft_results_v1(&source.fence.pins, &source.fence.records)?;
            ensure(actual == all_before, "PFT_RESULT_STALE")?;
            ensure(
                !target_bound || self.read_bound_pft_result_bytes_v2()? == bound_before,
                "PFT_RESULT_STALE",
            )?;
            let changed = self.db.execute(
                "INSERT INTO metadata(key,value) VALUES(?1,?2)",
                params![key, &output.preimage],
            )?;
            ensure(changed == 1, "PFT_RESULT_WRITE")?;
            let changed = if let Some(old) = storage_head(&before) {
                self.db.execute(
                    "UPDATE metadata SET value=?1 WHERE key=?2 AND value=?3",
                    params![next_head.as_slice(), head_key, old.as_slice()],
                )?
            } else {
                self.db.execute(
                    "INSERT INTO metadata(key,value) VALUES(?1,?2)",
                    params![head_key, next_head.as_slice()],
                )?
            };
            let (readback, _) =
                self.audit_native_pft_results_v1(&source.fence.pins, &source.fence.records)?;
            ensure(changed == 1 && readback == all_next, "PFT_RESULT_WRITE")?;
            #[cfg(all(test, unix))]
            result_crash_cut("before-commit")?;
            Ok(())
        })?;
        #[cfg(all(test, unix))]
        result_crash_cut("after-commit")?;
        // An uncertain post-commit failure is resolved by historical query, never
        // by deleting Begin or dispatching the same claim again.
        let recovered = self
            .query_native_pft_task_result_v1(journal, output.binding.claim)?
            .into_result()
            .ok_or("PFT_RESULT_POST_COMMIT_ABSENT")?;
        ensure(
            recovered.preimage == output.preimage,
            "PFT_RESULT_POST_COMMIT_CHANGED",
        )?;
        Ok(recovered)
    }

    /// Original New -> actual PFT -> local durable history before return.
    ///
    /// A historical hit validates the exact request and supplied candidate/input
    /// bytes and returns Recovered without consulting the live choice or invoking
    /// check_current. It grants no use permission. A changed request cannot be
    /// silently treated as an old result. With no result, the original execution
    /// owner remains authoritative: an earlier Begin returns NoDispatch/Pending.
    /// Errors after Begin are not abort/completion records. There is no requeue,
    /// cost, Complete, delivery or payment command in this path.
    #[allow(clippy::too_many_arguments)]
    pub fn execute_selected_pft_task_recorded_v1(
        &mut self,
        journal: &mut NativeTaskOperationStoreV2,
        claim: Hash,
        request: &NativePftTaskRequestV1,
        choice: PftAdoptionUseV1<'_>,
        candidate: &[u8],
        features: &[u8],
        check_current: impl FnMut() -> bool,
    ) -> Result<NativePftRecordedTaskOutcomeV1> {
        let view = self.query_native_pft_task_result_v1(journal, claim)?;
        if let Some(result) = view.into_result() {
            ensure(
                result.binding.claim == claim && result.request.preimage() == request.preimage(),
                "PFT_RESULT_REQUEST_MISMATCH",
            )?;
            loader::load_pinned_pft(candidate, features, request.expectations())
                .map_err(|error| Error::from(format!("PFT_RESULT_INPUT:{error:?}")))?;
            return Ok(NativePftRecordedTaskOutcomeV1::Recovered(result));
        }
        match self.execute_selected_pft_task_v1(
            journal,
            claim,
            request,
            choice,
            candidate,
            features,
            check_current,
        )? {
            NativePftTaskOutcomeV1::NoDispatch(replay) => {
                Ok(NativePftRecordedTaskOutcomeV1::NoDispatch(replay))
            }
            NativePftTaskOutcomeV1::Computed(output) => Ok(NativePftRecordedTaskOutcomeV1::Stored(
                self.retain_native_pft_task_result_v1(journal, &output)?,
            )),
        }
    }
}

// A real subprocess pauses on a pipe/socket only in test builds. The production
// transaction/commit path and owner lease are unchanged.
#[cfg(all(test, unix))]
fn result_crash_cut(point: &str) -> Result<()> {
    use std::{
        io::{Read, Write},
        os::unix::net::UnixStream,
        time::Duration,
    };
    if std::env::var("TRNM_PFT_RESULT_CRASH_CUT").ok().as_deref() != Some(point) {
        return Ok(());
    }
    let path = std::env::var_os("TRNM_PFT_RESULT_CONTROL").ok_or("PFT_RESULT_TEST_CONTROL")?;
    let mut stream = UnixStream::connect(path)?;
    stream.set_read_timeout(Some(Duration::from_secs(15)))?;
    stream.write_all(if point == "before-commit" { b"B" } else { b"A" })?;
    let mut release = [0];
    stream.read_exact(&mut release)?;
    ensure(release == *b"R", "PFT_RESULT_TEST_RELEASE")
}

#[cfg(all(test, unix))]
pub(super) fn retain_for_test(
    node: &Node,
    journal: &NativeTaskOperationStoreV2,
    output: &NativePftTaskReadoutV1,
) -> Result<Box<NativePftTaskHistoricalResultV1>> {
    node.retain_native_pft_task_result_v1(journal, output)
}
#[cfg(all(test, unix))]
pub(super) fn head_for_test(raw: &BTreeMap<Hash, Vec<u8>>) -> Option<Hash> {
    result_head(raw)
}
