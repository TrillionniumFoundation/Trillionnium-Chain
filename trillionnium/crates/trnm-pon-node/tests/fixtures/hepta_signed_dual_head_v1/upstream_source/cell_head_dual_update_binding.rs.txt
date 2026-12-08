//! Signed identity-feature bridge for dual updates, distinct from sparse actions.
//! This describes actual owner batches; it never authenticates teacher targets.
use crate::CellExecutionError as E;
use crate::CellHeadArtifactV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

pub const CELL_HEAD_DUAL_FEATURE_BINDING_PROFILE_V1: &str =
    "cell-head-dual-owner-identity-feature-binding-v1";
pub const CELL_HEAD_DUAL_FEATURE_INPUT_RECIPE_V1: &str =
    "owner-supplied-signed-q24-identity-features-v1";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualFeatureSpecV1 {
    pub artifact_digest: Digest32,
    pub source_profile_digest: Digest32,
    /// The actual original Encoder input equals its complete output row.
    pub feature_input_width: usize,
    pub candidate_ids: Vec<StableId>,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualFeatureBindingV1 {
    pub spec: CellHeadDualFeatureSpecV1,
    pub head_cell_id: StableId,
    pub head_generation: Generation,
    pub feature_generation: Generation,
    pub feature_space_digest: Digest32,
    pub head_digest: Digest32,
    pub feature_width: usize,
    pub binding_digest: Digest32,
}
impl CellHeadDualFeatureBindingV1 {
    /// Actual artifact binding only; source rights and original row provenance
    /// remain external. This type cannot enter the old sparse ActionHead port.
    pub fn for_parent(
        spec: CellHeadDualFeatureSpecV1,
        parent: &CellHeadArtifactV1,
    ) -> Result<Self, E> {
        let head = parent.head();
        let bytes = parent.to_bytes().map_err(|_| E::InvalidInput)?;
        if spec.artifact_digest.is_zero()
            || spec.source_profile_digest.is_zero()
            || spec.artifact_digest != Digest32::of_bytes(&bytes)
            || !(1..=4096).contains(&spec.feature_input_width)
            || spec.feature_input_width != head.input_width()
            || spec.candidate_ids.len() != head.action_width()
            || !(1..=16).contains(&spec.candidate_ids.len())
            || spec
                .candidate_ids
                .iter()
                .enumerate()
                .any(|(i, id)| spec.candidate_ids[..i].contains(id))
        {
            return Err(E::IncompatibleBundle);
        }
        let bytes = super::material::encode(
            &(
                CELL_HEAD_DUAL_FEATURE_BINDING_PROFILE_V1,
                CELL_HEAD_DUAL_FEATURE_INPUT_RECIPE_V1,
                spec.artifact_digest.into_array(),
                spec.source_profile_digest.into_array(),
                spec.feature_input_width,
                spec.candidate_ids
                    .iter()
                    .map(StableId::as_str)
                    .collect::<Vec<_>>(),
                head.cell_id().as_str(),
                head.generation().get(),
                head.encoder_digest().into_array(),
                head.head_digest().into_array(),
                head.input_width(),
            ),
            /*maximum*/ 8192,
        )?;
        Ok(Self {
            spec,
            head_cell_id: head.cell_id().clone(),
            head_generation: head.generation(),
            feature_generation: head.generation(),
            feature_space_digest: head.encoder_digest(),
            head_digest: head.head_digest(),
            feature_width: head.input_width(),
            binding_digest: Digest32::of_bytes(&bytes),
        })
    }
    pub(crate) fn validate_parent(&self, parent: &CellHeadArtifactV1) -> Result<(), E> {
        if *self != Self::for_parent(self.spec.clone(), parent)? {
            return Err(E::IncompatibleBundle);
        }
        Ok(())
    }
}
