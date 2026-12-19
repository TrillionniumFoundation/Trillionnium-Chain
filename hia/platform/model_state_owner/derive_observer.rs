// Test-only observation appended as a child of the complete original module.
// The original derive implementation, canonical encoder and model are unchanged.
pub(crate) fn candidate(
    state: &crate::pon_executor::State,
    cfg: &crate::pon_executor::Config,
    witness: &trnm_protocol::integer_evolution_v3::EvolutionWitnessV3,
) -> crate::pon_executor::Result<Vec<u8>> {
    Ok(super::derive(&mut super::ReadState(state), cfg, witness)?.model.encode())
}

// Keep the actual generic FactorState caller so original View::get/scan owns
// its observations. This only exposes private result fields for comparison.
pub(crate) fn from_factor_state(
    state: &mut impl crate::integer_factor_candidate_v2::FactorState,
    cfg: &crate::pon_executor::Config,
    witness: &trnm_protocol::integer_evolution_v3::EvolutionWitnessV3,
) -> crate::pon_executor::Result<(Vec<u8>, trnm_protocol::pon_wire::Hash)> {
    let derived = super::derive(state, cfg, witness)?;
    Ok((derived.model.encode(), derived.update))
}
