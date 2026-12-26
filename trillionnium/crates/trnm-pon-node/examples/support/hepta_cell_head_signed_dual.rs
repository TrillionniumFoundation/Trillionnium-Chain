//! Data-only mapping of the independently named upstream signed dual identity ABI.
//! Matching coordinates and artifact bindings grant no source or owner authority.
use super::{sha, Contract, Head, Result, Sha256};
use sha2::Digest;

const IDENTITY_PROFILE: &str = "cell-head-dual-signed-identity-q24-v1";
const INPUT_RECIPE: &str = "owner-supplied-signed-q24-identity-features-v1";
const BINDING_PROFILE: &str = "cell-head-dual-owner-identity-feature-binding-v1";

pub(super) fn identity_encoder(source: [u8; 32], width: usize) -> [u8; 32] {
    let mut digest = Sha256::new();
    digest.update(b"hepta.cell-head-dual-identity.feature-space.v1\0");
    digest.update(IDENTITY_PROFILE.as_bytes());
    digest.update([0]);
    digest.update(INPUT_RECIPE.as_bytes());
    digest.update([0]);
    digest.update(source);
    digest.update((width as u64).to_le_bytes());
    digest.finalize().into()
}

pub(super) fn binding(head: &Head, artifact: [u8; 32], contract: &Contract) -> Result<[u8; 32]> {
    // Exact CellHeadDualFeatureBindingV1::for_parent tuple: eleven fields.
    // The old sparse ActionHead tuple has twelve and remains a different ABI.
    Ok(sha(&serde_json::to_vec(&(
        BINDING_PROFILE,
        INPUT_RECIPE,
        artifact,
        contract.source_profile_digest,
        head.input_width,
        &contract.candidate_ids,
        &head.cell_id,
        head.generation,
        head.encoder_digest,
        head.head_digest,
        head.input_width,
    ))?))
}
