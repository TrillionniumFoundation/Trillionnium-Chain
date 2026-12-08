// Test-only observation appended as a child of the complete original module.
// The original derive implementation, canonical encoder and model are unchanged.
pub(crate) fn candidate(
    state: &crate::pon_executor::State,
    cfg: &crate::pon_executor::Config,
    witness: &trnm_protocol::integer_evolution_v3::EvolutionWitnessV3,
) -> crate::pon_executor::Result<Vec<u8>> {
    Ok(super::derive(&mut super::ReadState(state), cfg, witness)?.model.encode())
}
