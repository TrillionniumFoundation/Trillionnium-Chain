//! Cold-reconstructible signed identity ABI for the independent dual profile.
//!
//! This copies already admitted features. It does not execute a language model,
//! authenticate an observation, or align two models' hidden coordinates.
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CELL_HEAD_DUAL_FEATURE_INPUT_RECIPE_V1;
use crate::CellHeadArtifactV1;
use crate::CellHeadDualActionErrorV1;
use crate::CellHeadDualFeatureSpecV1;
use crate::FrozenCellHeadDualActionV1;
use crate::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;

pub const CELL_HEAD_DUAL_IDENTITY_PROFILE_V1: &str = "cell-head-dual-signed-identity-q24-v1";

/// Exact signed Q24 coordinates, bounded to 1..4096. A new recipe is explicit:
/// neither the old unsigned activation ABI nor an opaque driver is relabelled.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualIdentityEncoderV1 {
    encoder_digest: Digest32,
    recipe_digest: Digest32,
    generation: Generation,
    input_width: usize,
}
impl CellHeadDualIdentityEncoderV1 {
    pub fn new(
        source_profile_digest: Digest32,
        generation: Generation,
        input_width: usize,
    ) -> Result<Self, SharedEncoderError> {
        if source_profile_digest.is_zero() {
            return Err(SharedEncoderError::EmptyDigest("dual source profile"));
        }
        if !(1..=4096).contains(&input_width) {
            return Err(SharedEncoderError::InvalidFeatureWidth(input_width));
        }
        let mut abi = b"hepta.cell-head-dual-identity.feature-space.v1\0".to_vec();
        abi.extend_from_slice(CELL_HEAD_DUAL_IDENTITY_PROFILE_V1.as_bytes());
        abi.push(0);
        abi.extend_from_slice(CELL_HEAD_DUAL_FEATURE_INPUT_RECIPE_V1.as_bytes());
        abi.push(0);
        abi.extend_from_slice(source_profile_digest.as_array());
        abi.extend_from_slice(&(input_width as u64).to_le_bytes());
        let encoder_digest = Digest32::of_bytes(&abi);
        let mut recipe = b"hepta.cell-head-dual-identity.bound-recipe.v1\0".to_vec();
        recipe.extend_from_slice(encoder_digest.as_array());
        recipe.extend_from_slice(&generation.get().to_le_bytes());
        Ok(Self {
            encoder_digest,
            recipe_digest: Digest32::of_bytes(&recipe),
            generation,
            input_width,
        })
    }
    /// Static coordinate ABI; matching content does not grant source rights.
    pub fn encoder_digest(&self) -> Digest32 {
        self.encoder_digest
    }
    /// The bound instance additionally identifies the feature generation.
    pub fn recipe_digest(&self) -> Digest32 {
        self.recipe_digest
    }
    pub fn into_owner(self) -> Result<SharedEncoderOwnerV1<Self>, SharedEncoderError> {
        SharedEncoderOwnerV1::new(self.encoder_digest, self.generation, self)
    }
}
impl SharedEncoderDriver for CellHeadDualIdentityEncoderV1 {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        if request.encoder_digest != self.encoder_digest
            || request.generation != self.generation
            || request.input_features_q24.len() != self.input_width
            || request
                .input_features_q24
                .iter()
                .any(|value| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(value))
            || request.input_digest
                != canonical_shared_encoder_input_digest_v1(&request.input_features_q24)
        {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let values = request.input_features_q24.clone();
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: self.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
            feature_vector_q24: values,
        })
    }
}
impl FrozenCellHeadDualActionV1<CellHeadDualIdentityEncoderV1> {
    /// Cold reconstruction is allowed only for this exact deterministic ABI.
    /// Source authentication and durable dispatch remain enclosing host duties.
    pub fn from_signed_identity_bytes(
        bytes: &[u8],
        spec: CellHeadDualFeatureSpecV1,
    ) -> Result<Self, CellHeadDualActionErrorV1> {
        if bytes.len() > MAX_CELL_HEAD_ARTIFACT_BYTES_V1
            || !(1..=4096).contains(&spec.feature_input_width)
            || spec.artifact_digest.is_zero()
            || spec.source_profile_digest.is_zero()
            || Digest32::of_bytes(bytes) != spec.artifact_digest
        {
            return Err(CellHeadDualActionErrorV1::Binding);
        }
        let artifact =
            CellHeadArtifactV1::from_bytes(bytes).map_err(CellHeadDualActionErrorV1::Artifact)?;
        let encoder = CellHeadDualIdentityEncoderV1::new(
            spec.source_profile_digest,
            artifact.head().generation(),
            spec.feature_input_width,
        )
        .and_then(CellHeadDualIdentityEncoderV1::into_owner)
        .map_err(CellHeadDualActionErrorV1::Encoder)?;
        Self::from_bytes(bytes, spec, encoder)
    }
}
