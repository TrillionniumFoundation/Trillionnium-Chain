//! Experimental selected PFT readout -> existing M12 receipt construction.
//!
//! This profile counts actually computed output rows. It does not measure CPU,
//! independent model quality, consumer delivery, FinalUse or payment eligibility.
//! The task owner separately supplies its TCV/input pins and the original M12
//! order. A readout is historical after its selection guard ends; later adoption
//! does not change the version this task used. No production/CLI route is enabled.

use sha2::{Digest, Sha256};
use trnm_data_availability::cell::CellVersionCommitmentV1;
use trnm_service_settlement::{
    consumption_receipt_id_v1, ConsumptionCommittedExecutionContextV1, ConsumptionReceiptBodyV1,
    ConsumptionReceiptV1, ConsumptionSettlementCommandV1, ConsumptionSettlementErrorV1,
    ConsumptionSettlementFreshReadbackV1, ConsumptionSettlementOutcomeV1,
    ConsumptionSettlementResultV1, ConsumptionSettlementStoreV1, Hash32V1, ResourceUsageV1,
};

use crate::{
    pft_readout_f64_v1::PftInputDescriptorV1, pft_selected_readout_v1::PftSelectedReadoutV1,
};

pub const PFT_OUTPUT_ROW_RESOURCE_CLASS_V1: u16 = 0x5046;
pub const PFT_OUTPUT_ROW_UNIT_V1: u16 = 1;
pub const PFT_OUTPUT_ROW_METER_V1: &[u8] = b"trnm.pft.completed-output-rows.v1";
const DOMAIN: &[u8] = b"trnm.pft.selected-consumption-measurement.v1\0";
pub const MAX_PFT_CONSUMPTION_PREIMAGE_BYTES_V1: usize = 70 * 1024;

#[derive(Debug)]
pub enum PftConsumptionBindingErrorV1 {
    VersionPin,
    InputPin,
    UsageProfile,
    DraftFields,
    SignerBodyChanged,
    StoreMismatch,
    MeasurementMismatch,
    PreimageCapacity,
    Settlement(ConsumptionSettlementErrorV1),
}

impl From<ConsumptionSettlementErrorV1> for PftConsumptionBindingErrorV1 {
    fn from(value: ConsumptionSettlementErrorV1) -> Self {
        Self::Settlement(value)
    }
}

/// Independently retained task-owner comparison inputs, not another manifest or
/// an authority token. The existing complete TCV commitment is reused unchanged.
pub struct PftConsumptionPinsV1<'a> {
    pub version: CellVersionCommitmentV1,
    pub input: &'a PftInputDescriptorV1,
}

/// An unsigned body built from an actual opaque readout and the original M12
/// owner's fresh snapshot. Its existence reserves no sequence, budget or funds.
pub struct PreparedPftConsumptionReceiptV1 {
    readout: PftSelectedReadoutV1,
    body: ConsumptionReceiptBodyV1,
    preimage: Vec<u8>,
    store_id: Hash32V1,
    execution: ConsumptionCommittedExecutionContextV1,
}

/// Exact signed bytes ready for the original M12 admission path. This is not an
/// accepted receipt. Retain this object/its original signed bytes on any uncertain
/// commit; admit borrows it so an exact retry never recomputes or re-signs a task.
pub struct PftBoundConsumptionReceiptV1 {
    readout: PftSelectedReadoutV1,
    receipt: ConsumptionReceiptV1,
    preimage: Vec<u8>,
    store_id: Hash32V1,
    execution: ConsumptionCommittedExecutionContextV1,
}

/// The one permitted resource entry for this experimental profile. Zero is an
/// unsigned measurement placeholder; prepare replaces it before signing. The
/// resource identity is the exact complete TCV, not just a mutable model name.
pub fn selected_pft_output_rows_v1(readout: &PftSelectedReadoutV1) -> ResourceUsageV1 {
    ResourceUsageV1 {
        resource_class: PFT_OUTPUT_ROW_RESOURCE_CLASS_V1,
        resource_id: readout.version_commitment().to_vec(),
        meter_id: PFT_OUTPUT_ROW_METER_V1.to_vec(),
        meter_version: 1,
        amount: u128::from(readout.prediction().shape()[0]),
        unit: PFT_OUTPUT_ROW_UNIT_V1,
        measurement_commitment: Hash32V1([0; 32]),
    }
}

impl PreparedPftConsumptionReceiptV1 {
    /// Construct an unsigned existing-schema M12 receipt. A complete actual
    /// readout is required; a caller-authored digest or parsed JSON cannot create
    /// PftSelectedReadoutV1. The original execution/resource owner remains the
    /// authority for obtaining that readout and for any later external effect.
    ///
    /// The draft must contain exactly the derived output-row entry, the same
    /// top-level meter, and empty cumulative fields. Existing M12 computes the
    /// cumulative roots and charge using its own current state and price table.
    pub fn prepare(
        readout: PftSelectedReadoutV1,
        pins: PftConsumptionPinsV1<'_>,
        store: &ConsumptionSettlementStoreV1,
        parent: &ConsumptionSettlementFreshReadbackV1,
        execution: &ConsumptionCommittedExecutionContextV1,
        mut draft: ConsumptionReceiptBodyV1,
    ) -> Result<Self, PftConsumptionBindingErrorV1> {
        if pins.version != readout.version_commitment() {
            return Err(PftConsumptionBindingErrorV1::VersionPin);
        }
        if pins.input != readout.input_descriptor() {
            return Err(PftConsumptionBindingErrorV1::InputPin);
        }
        if draft.usage != [selected_pft_output_rows_v1(&readout)]
            || draft.meter_id != PFT_OUTPUT_ROW_METER_V1
            || draft.meter_version != 1
        {
            return Err(PftConsumptionBindingErrorV1::UsageProfile);
        }
        if !draft.cumulative_usage.is_empty()
            || draft.cumulative_usage_root != Hash32V1([0; 32])
            || draft.cumulative_charge != 0
            || draft.context.chain_id.is_empty()
            || draft.context.chain_id.len() > 128
        {
            return Err(PftConsumptionBindingErrorV1::DraftFields);
        }
        let preimage =
            selected_pft_measurement_preimage_v1(&readout, parent.store_id(), execution, &draft)?;
        draft.usage[0].measurement_commitment = Hash32V1(Sha256::digest(&preimage).into());
        let body = store.prepare_receipt_body_v1(parent, execution, &draft)?;
        Ok(Self {
            readout,
            body,
            preimage,
            store_id: parent.store_id(),
            execution: execution.clone(),
        })
    }

    /// Bounded canonical evidence bytes for the existing CAS owner to retain.
    /// Content addressing them proves byte identity, not availability or quality.
    pub fn measurement_preimage(&self) -> &[u8] {
        &self.preimage
    }

    pub fn body(&self) -> &ConsumptionReceiptBodyV1 {
        &self.body
    }

    pub fn readout(&self) -> &PftSelectedReadoutV1 {
        &self.readout
    }

    /// The M12 read snapshot has already been dropped. The real bilateral
    /// signing owner receives the completed body and must return it byte-exact.
    /// This method does not accept signatures on another body or validate a
    /// signature itself; the unchanged M12 admission verifier performs that.
    pub fn sign(
        self,
        signer: impl FnOnce(
            &ConsumptionReceiptBodyV1,
        ) -> ConsumptionSettlementResultV1<ConsumptionReceiptV1>,
    ) -> Result<PftBoundConsumptionReceiptV1, PftConsumptionBindingErrorV1> {
        let receipt = signer(&self.body)?;
        if receipt.body != self.body {
            return Err(PftConsumptionBindingErrorV1::SignerBodyChanged);
        }
        Ok(PftBoundConsumptionReceiptV1 {
            readout: self.readout,
            receipt,
            preimage: self.preimage,
            store_id: self.store_id,
            execution: self.execution,
        })
    }
}

impl PftBoundConsumptionReceiptV1 {
    pub fn measurement_preimage(&self) -> &[u8] {
        &self.preimage
    }

    pub fn receipt(&self) -> &ConsumptionReceiptV1 {
        &self.receipt
    }

    pub fn readout(&self) -> &PftSelectedReadoutV1 {
        &self.readout
    }

    pub fn execution(&self) -> &ConsumptionCommittedExecutionContextV1 {
        &self.execution
    }

    /// Admit only the original signed receipt and original order context. M12
    /// freshly rechecks signatures, full body, sequence and CAS, or reconciles an
    /// exact durable retry. No rollup or Settle command is constructed here.
    /// This neither reasserts that the old TCV is current nor grants FinalUse.
    pub fn admit(
        &self,
        store: &ConsumptionSettlementStoreV1,
    ) -> Result<ConsumptionSettlementOutcomeV1, PftConsumptionBindingErrorV1> {
        if store.fresh_readback()?.store_id() != self.store_id {
            return Err(PftConsumptionBindingErrorV1::StoreMismatch);
        }
        verify_selected_pft_measurement_v1(
            &self.readout,
            self.store_id,
            &self.execution,
            &self.receipt.body,
        )?;
        Ok(store.execute_committed_execution(
            &self.execution,
            &ConsumptionSettlementCommandV1::AdmitReceipt {
                receipt: self.receipt.clone(),
            },
        )?)
    }
}

/// Recheck measurement content against an actual readout and retained original
/// order context. This does not verify signatures, cumulative accounting,
/// independent evaluation, availability or current selection. The original M12
/// owner is still mandatory; historical preimages belong in the existing CAS.
pub fn verify_selected_pft_measurement_v1(
    readout: &PftSelectedReadoutV1,
    store_id: Hash32V1,
    execution: &ConsumptionCommittedExecutionContextV1,
    body: &ConsumptionReceiptBodyV1,
) -> Result<(), PftConsumptionBindingErrorV1> {
    let bytes = selected_pft_measurement_preimage_v1(readout, store_id, execution, body)?;
    if body.usage[0].measurement_commitment != Hash32V1(Sha256::digest(bytes).into()) {
        return Err(PftConsumptionBindingErrorV1::MeasurementMismatch);
    }
    Ok(())
}

/// Canonical, bounded measurement preimage for retention by the existing CAS.
/// This is an evidence byte string, not another manifest, owner or authority.
/// Its original order projection reuses the exact M12 receipt encoding with the
/// single measurement and derived cumulative fields cleared. The signed receipt
/// retains those original fields; M12 independently validates their derivations.
///
/// A copied preimage only establishes content consistency. Original model/input
/// packets, selection observations and consumer/evaluator provenance remain the
/// responsibility of their existing owners. No external-effect/gain claim follows.
pub fn selected_pft_measurement_preimage_v1(
    readout: &PftSelectedReadoutV1,
    store_id: Hash32V1,
    execution: &ConsumptionCommittedExecutionContextV1,
    body: &ConsumptionReceiptBodyV1,
) -> Result<Vec<u8>, PftConsumptionBindingErrorV1> {
    let expected = selected_pft_output_rows_v1(readout);
    if body.usage.len() != 1
        || body.meter_id != PFT_OUTPUT_ROW_METER_V1
        || body.meter_version != 1
        || body.cumulative_usage.len() > 1
        || body.context.chain_id.is_empty()
        || body.context.chain_id.len() > 128
        || body.context != execution.context
        || body.period_end_height != execution.order_height
    {
        return Err(PftConsumptionBindingErrorV1::UsageProfile);
    }
    let actual = &body.usage[0];
    if actual.resource_class != expected.resource_class
        || actual.resource_id != expected.resource_id
        || actual.meter_id != expected.meter_id
        || actual.meter_version != expected.meter_version
        || actual.amount != expected.amount
        || actual.unit != expected.unit
        || body.cumulative_usage.iter().any(|entry| {
            entry.resource_class != expected.resource_class
                || entry.resource_id != expected.resource_id
                || entry.meter_id != expected.meter_id
                || entry.meter_version != expected.meter_version
                || entry.unit != expected.unit
        })
    {
        return Err(PftConsumptionBindingErrorV1::UsageProfile);
    }
    // All variable-length copied fields were bounded above.
    let mut projection = body.clone();
    projection.usage[0].measurement_commitment = Hash32V1([0; 32]);
    projection.cumulative_usage.clear();
    projection.cumulative_usage_root = Hash32V1([0; 32]);
    projection.cumulative_charge = 0;
    let projection = consumption_receipt_id_v1(&projection)?;
    let mut bytes = Vec::with_capacity(MAX_PFT_CONSUMPTION_PREIMAGE_BYTES_V1);
    bytes.extend(DOMAIN);
    bytes.extend(projection.0);
    bytes.extend(store_id.0);
    bytes.extend(execution.expected_order_height.to_be_bytes());
    bytes.extend(execution.expected_order_block_id.0);
    bytes.extend(execution.order_height.to_be_bytes());
    bytes.extend(execution.order_block_id.0);
    bytes.extend(readout.version_commitment());
    bytes.extend(readout.selection_revision().to_be_bytes());
    bytes.extend(readout.model_generation().to_be_bytes());
    let model = readout.model_descriptor();
    for text in [&model.schema, &model.family, &model.numeric_profile] {
        bytes.extend((text.len() as u64).to_be_bytes());
        bytes.extend(text.as_bytes());
    }
    for pin in [
        model.candidate_sha256,
        model.contract_sha256,
        model.head,
        model.weight_sha256,
        model.feature_program_sha256,
        model.normalization_sha256,
        model.time_semantics_sha256,
    ] {
        bytes.extend(pin);
    }
    bytes.extend(model.dimension.to_be_bytes());
    bytes.extend(model.outputs.to_be_bytes());
    let input = readout.input_descriptor();
    bytes.extend((input.schema.len() as u64).to_be_bytes());
    bytes.extend(input.schema.as_bytes());
    for pin in [
        input.candidate_sha256,
        input.weight_sha256,
        input.contract_sha256,
        input.feature_program_sha256,
        input.normalization_sha256,
        input.time_semantics_sha256,
        input.request_id,
        input.source_sha256,
        input.row_ids_sha256,
        input.feature_packet_sha256,
    ] {
        bytes.extend(pin);
    }
    bytes.extend(input.rows.to_be_bytes());
    bytes.extend(input.dimension.to_be_bytes());
    for dimension in readout.prediction().shape() {
        bytes.extend(dimension.to_be_bytes());
    }
    bytes.extend(readout.prediction().to_le_bytes());
    if bytes.len() > MAX_PFT_CONSUMPTION_PREIMAGE_BYTES_V1 {
        return Err(PftConsumptionBindingErrorV1::PreimageCapacity);
    }
    Ok(bytes)
}
