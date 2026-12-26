//! Versioned research profile for the upstream 3.2.0 repair family.
//! Fixed proof-system pins identify the construction, not production authority.
use anyhow::{ensure, Context, Result};
use risc0_zkvm::{sha::Digestible, Receipt, SuccinctReceiptVerifierParameters, VerifierContext};

pub const PROFILE_ID: &str = "trnm-w1-risc0-3.2.0-poseidon2-join-v3";
pub const SDK_VERSION: &str = "3.2.0";
pub const HASH_SUITE: &str = "poseidon2";
pub const CONTROL_ID: &str = "0806a4232e95bb395fab8472fde2293dac64a1347eeb1a74e3a70972e74d6a31";
pub const CONTROL_ROOT: &str = "361e9e5b78c94f38bce5bb51b4c8c0464ade2e6b1a57500bb857a33443d0d775";
pub const PARAMETERS: &str = "d6f799c1857ba2e9471f6eaae59ddea2e2763c2cc9489429ae4ef10b073dd5c2";
pub const CONTROL_MERKLE_DEPTH: usize = 8;

pub fn context() -> Result<VerifierContext> {
    ensure!(
        risc0_zkvm::get_version()?.to_string() == SDK_VERSION,
        "SDK version differs from migration profile"
    );
    let parameters = SuccinctReceiptVerifierParameters::default();
    ensure!(
        parameters.digest().to_string() == PARAMETERS,
        "compiled verifier parameters differ from migration profile"
    );
    ensure!(
        parameters.control_root.to_string() == CONTROL_ROOT
            && parameters.inner_control_root.is_none(),
        "compiled control root differs from migration profile"
    );
    let mut suites = VerifierContext::default_hash_suites();
    suites.retain(|name, _| name == HASH_SUITE);
    ensure!(suites.len() == 1, "migration hash suite unavailable");
    Ok(VerifierContext::empty()
        .with_suites(suites)
        .with_succinct_verifier_parameters(parameters))
}

pub fn verify(receipt: &Receipt) -> Result<()> {
    let inner = receipt
        .inner
        .succinct()
        .context("recursive STARK required")?;
    ensure!(
        inner.hashfn == HASH_SUITE,
        "hash suite differs from migration profile"
    );
    ensure!(
        inner.control_id.to_string() == CONTROL_ID,
        "final recursion program differs from migration profile"
    );
    ensure!(
        inner.verifier_parameters.to_string() == PARAMETERS
            && receipt.metadata.verifier_parameters.to_string() == PARAMETERS,
        "receipt parameters differ from migration profile"
    );
    let context = context()?;
    let proof = &inner.control_inclusion_proof;
    ensure!(
        proof.digests.len() == CONTROL_MERKLE_DEPTH && proof.index < (1u32 << CONTROL_MERKLE_DEPTH),
        "control inclusion shape differs from migration profile"
    );
    let suite = context
        .suites
        .get(HASH_SUITE)
        .context("migration hash suite")?;
    ensure!(
        suite.hashfn.is_digest_valid(&inner.control_id)
            && proof
                .digests
                .iter()
                .all(|digest| suite.hashfn.is_digest_valid(digest)),
        "noncanonical control inclusion digest"
    );
    receipt
        .verify_with_context(&context, super::image::IMAGE_ID)
        .context("complete retained guest claim")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn compiled_profile_binds_the_current_control_root() {
        let context = context().unwrap();
        assert_eq!(context.suites.keys().collect::<Vec<_>>(), vec![HASH_SUITE]);
        assert!(context.segment_verifier_parameters.is_none());
        assert!(context.groth16_verifier_parameters.is_none());
        assert!(!context.dev_mode());
        assert_eq!(
            context
                .succinct_verifier_parameters
                .unwrap()
                .digest()
                .to_string(),
            PARAMETERS
        );
    }
}
