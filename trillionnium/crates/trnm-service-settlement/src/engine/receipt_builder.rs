//! Unsigned receipt construction using the unchanged M12 accounting rules.
use super::*;

/// Complete only the derived cumulative fields of an explicitly empty draft.
/// No signature is invented and this function changes no durable state.
pub(crate) fn prepare(
    trust: &ConsumptionSettlementFreshGenesisTrustBundleV1,
    state: &ConsumptionSettlementKernelStateV1,
    order_height: u64,
    draft: &ConsumptionReceiptBodyV1,
) -> ConsumptionSettlementResultV1<ConsumptionReceiptBodyV1> {
    if !draft.cumulative_usage.is_empty()
        || draft.cumulative_usage_root != Hash32V1([0; 32])
        || draft.cumulative_charge != 0
    {
        return Err(error(
            ConsumptionSettlementErrorCodeV1::NonCanonical,
            "unsigned receipt draft must leave cumulative fields empty",
        ));
    }
    if state.rollup.is_some() || state.settlement.is_some() {
        return Err(error(
            ConsumptionSettlementErrorCodeV1::InvalidTransition,
            "receipt construction is closed after rollup creation",
        ));
    }
    validate_common_body(trust, draft)?;
    if draft.period_end_height != order_height
        || draft.period_start_height == 0
        || draft.period_start_height > draft.period_end_height
    {
        return Err(error(
            ConsumptionSettlementErrorCodeV1::InvalidBounds,
            "receipt period is not bound to execution height",
        ));
    }
    if !trust
        .accepted_evidence_certificates
        .contains(&draft.evidence_certificate_id)
    {
        return Err(error(
            ConsumptionSettlementErrorCodeV1::Unauthorized,
            "evidence certificate is outside the local trust bundle",
        ));
    }
    validate_usage(&draft.usage)?;
    let expected_sequence = u64::try_from(state.receipts.len())
        .ok()
        .and_then(|count| count.checked_add(1))
        .ok_or_else(|| {
            error(
                ConsumptionSettlementErrorCodeV1::ArithmeticOverflow,
                "receipt sequence overflow",
            )
        })?;
    if state.receipts.len() >= MAX_RECEIPTS_V1 || draft.sequence != expected_sequence {
        return Err(error(
            ConsumptionSettlementErrorCodeV1::SequenceGap,
            "receipt sequence is not the exact successor",
        ));
    }
    let prior = state.receipts.last();
    match prior {
        None if draft.prior_receipt_id.is_some() => {
            return Err(error(
                ConsumptionSettlementErrorCodeV1::SequenceGap,
                "sequence one must have no prior receipt",
            ));
        }
        Some(prior)
            if draft.prior_receipt_id != Some(prior.receipt_id)
                || Some(draft.period_start_height)
                    != prior.receipt.body.period_end_height.checked_add(1) =>
        {
            return Err(error(
                ConsumptionSettlementErrorCodeV1::SequenceGap,
                "receipt prior identity or period is not contiguous",
            ));
        }
        _ => {}
    }
    let cumulative = derive_cumulative_usage(prior, &draft.usage)?;
    let charge = prior
        .map_or(0, |prior| prior.receipt.body.cumulative_charge)
        .checked_add(price_usage(trust, &draft.usage)?)
        .ok_or_else(|| {
            error(
                ConsumptionSettlementErrorCodeV1::ArithmeticOverflow,
                "cumulative charge overflow",
            )
        })?;
    if charge > trust.escrow_funding {
        return Err(error(
            ConsumptionSettlementErrorCodeV1::InsufficientFunds,
            "receipt cumulative charge exceeds escrow",
        ));
    }
    let mut body = draft.clone();
    body.cumulative_usage_root = digest_value(
        "trnm.portable.v2.consumption-cumulative-usage-root.v1",
        &cumulative,
    )?;
    body.cumulative_usage = cumulative;
    body.cumulative_charge = charge;
    Ok(body)
}
