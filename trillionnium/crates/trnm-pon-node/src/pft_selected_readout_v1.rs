//! Compute a pinned PFT readout while the original selected-owner fence is held.
//! The caller retains its real input, permission, resource and FinalUse owners.
//! Exact retained TAS1 is checked at entry and before returning numerical output.
//! Another owner of copied history can advance the custodian while this SQLite
//! file is reserved. These two checks do not prove continuous global freshness
//! or authorize any subsequent physical effect.

use crate::cell_adoption_floor_v1::{CellAdoptionFloorBindingErrorV1, PftAdoptionUseV1};
use crate::{pft_native_loader_v1 as loader, pft_readout_f64_v1 as core};
use sha2::{Digest, Sha256};
use trnm_data_availability::cell::{CellErrorV1, CellFileRoleV1};

pub const PROFILE: &str = "trnm.pft.selected-research-readout.v1";
const CANDIDATE_PATH: &str = "pft/online-candidate.json";
const MAX_CANDIDATE_BYTES: usize = 16 * 1024 * 1024;

#[derive(Debug)]
pub enum PftSelectedReadoutErrorV1 {
    Owner(CellErrorV1),
    RecoveryFloor(CellAdoptionFloorBindingErrorV1),
    Profile,
    Payload,
    ModelIdentity,
    Loader(loader::NativePftErrorV1),
    Numeric(core::PftErrorV1),
}

/// Maximum retained weight payload, excluding fixed-size descriptor metadata.
/// Parsing and per-request tensors retain the original loader bounds.
pub const MAX_RESIDENT_PFT_WEIGHT_BYTES: usize = 1024 * 32 * 8;

/// A single immutable parsed model for repeated selected-owner calls.
/// No input, request, owner snapshot, execution identity or live check is cached.
/// Every refusal clears the entry; switching models drops the old entry before
/// loading its replacement. This is a memory optimization, never permission.
pub struct PftResidentSelectedReadoutV1 {
    maximum_weight_bytes: usize,
    model: Option<loader::ResidentPftModelV1>,
}

impl PftResidentSelectedReadoutV1 {
    pub fn new(maximum_weight_bytes: usize) -> Result<Self, PftSelectedReadoutErrorV1> {
        if !(8..=MAX_RESIDENT_PFT_WEIGHT_BYTES).contains(&maximum_weight_bytes) {
            return Err(PftSelectedReadoutErrorV1::Numeric(
                core::PftErrorV1::Capacity,
            ));
        }
        Ok(Self {
            maximum_weight_bytes,
            model: None,
        })
    }

    pub fn retained_weight_bytes(&self) -> usize {
        self.model.as_ref().map_or(0, |model| model.weight_bytes())
    }

    pub fn clear(&mut self) {
        self.model = None;
    }

    /// Compute with fresh actual selected metadata under the original SQLite
    /// writer reservation. Complete candidate bytes are hashed on every call;
    /// paths, file times and caller-owned labels cannot create a cache hit.
    /// Every feature packet is parsed and checked against this call's complete
    /// expectations, and every original arithmetic checkpoint remains live.
    pub fn predict_selected(
        &mut self,
        choice: PftAdoptionUseV1<'_>,
        candidate: &[u8],
        features: &[u8],
        expected: &loader::PftNativeExpectationsV1,
        mut check_current: impl FnMut() -> bool,
    ) -> Result<PftSelectedReadoutV1, PftSelectedReadoutErrorV1> {
        use PftSelectedReadoutErrorV1 as Error;
        let PftAdoptionUseV1 {
            selection: choice,
            recovery,
        } = choice;
        let result = (|| {
            let commitment =
                choice
                    .snapshot
                    .selected()
                    .ok_or(Error::Owner(CellErrorV1::Invalid(
                        "PFT no selected version",
                    )))?;
            let revision = choice.snapshot.revision();
            choice
                .owner
                .with_selected_manifest_guard(
                    choice.snapshot,
                    commitment,
                    choice.execution,
                    |selected| {
                        let mut compute = || -> Result<PftSelectedReadoutV1, Error> {
                            recovery
                                .require_current(choice.snapshot)
                                .map_err(Error::RecoveryFloor)?;
                            if !check_current() {
                                return Err(Error::Numeric(core::PftErrorV1::ResourceBoundary));
                            }
                            let closure = selected.model().closure();
                            let context = closure.release().context();
                            let files = closure.files();
                            if context.family != core::FAMILY
                                || closure.loader_profile() != loader_profile_digest()
                                || context.tokenizer
                                    != crate::pft_selected_inspection_v1::no_tokenizer_digest()
                                || files.len() != 1
                                || closure.roots() != [0]
                                || files[0].path != CANDIDATE_PATH
                                || files[0].role != CellFileRoleV1::Base
                                || !files[0].dependencies.is_empty()
                            {
                                return Err(Error::Profile);
                            }
                            let file = &files[0];
                            if candidate.is_empty()
                                || candidate.len() > MAX_CANDIDATE_BYTES
                                || candidate.len() as u64 != file.payload_bytes
                            {
                                return Err(Error::Payload);
                            }
                            if <[u8; 32]>::from(Sha256::digest(candidate)) != file.payload_sha256 {
                                return Err(Error::Loader(loader::NativePftErrorV1::Pin));
                            }
                            if expected.model.candidate_sha256 != file.payload_sha256
                                || expected.model.contract_sha256 != context.layout
                                || expected.parent_model_sha256 != context.base
                            {
                                return Err(Error::ModelIdentity);
                            }
                            if !(1..=1024).contains(&expected.model.dimension)
                                || !(1..=32).contains(&expected.model.outputs)
                                || expected.model.dimension as usize
                                    * expected.model.outputs as usize
                                    * 8
                                    > self.maximum_weight_bytes
                            {
                                return Err(Error::Numeric(core::PftErrorV1::Capacity));
                            }
                            if !self
                                .model
                                .as_ref()
                                .is_some_and(|model| model.matches(expected))
                            {
                                // At most one resident allocation: no old/new overlap.
                                self.model = None;
                                self.model = Some(
                                    loader::load_resident_pft_model(candidate, expected)
                                        .map_err(Error::Loader)?,
                                );
                            }
                            if !check_current() {
                                return Err(Error::Numeric(core::PftErrorV1::ResourceBoundary));
                            }
                            let model = self.model.as_ref().ok_or(Error::ModelIdentity)?;
                            let input = model
                                .prepare_input(features, expected)
                                .map_err(Error::Loader)?;
                            let prediction = model
                                .predict_checked(&input, &mut check_current)
                                .map_err(Error::Numeric)?;
                            recovery
                                .require_current(choice.snapshot)
                                .map_err(Error::RecoveryFloor)?;
                            // Custodian I/O may outlive the original resource/permission guard.
                            if !check_current() {
                                return Err(Error::Numeric(core::PftErrorV1::ResourceBoundary));
                            }

                            Ok(PftSelectedReadoutV1 {
                                version: selected.commitment(),
                                revision,
                                generation: closure.selected_generation(),
                                model: expected.model.clone(),
                                input: expected.input.clone(),
                                prediction,
                            })
                        };
                        Ok(compute())
                    },
                )
                .map_err(Error::Owner)?
        })();
        if result.is_err() {
            self.clear();
        }
        result
    }
}

/// Numerical observation bound to one current selection and one pinned input.
/// This value carries no model handle, current permission or settlement right.
pub struct PftSelectedReadoutV1 {
    version: [u8; 64],
    revision: u64,
    generation: u64,
    model: core::PftModelDescriptorV1,
    input: core::PftInputDescriptorV1,
    prediction: core::PftPredictionV1,
}

impl PftSelectedReadoutV1 {
    pub fn version_commitment(&self) -> [u8; 64] {
        self.version
    }
    pub fn selection_revision(&self) -> u64 {
        self.revision
    }
    pub fn model_generation(&self) -> u64 {
        self.generation
    }
    pub fn model_descriptor(&self) -> &core::PftModelDescriptorV1 {
        &self.model
    }
    pub fn input_descriptor(&self) -> &core::PftInputDescriptorV1 {
        &self.input
    }
    pub fn prediction(&self) -> &core::PftPredictionV1 {
        &self.prediction
    }
}

/// A fresh TCD1 profile, distinct from metadata-only inspection and int257.
pub fn loader_profile_digest() -> [u8; 32] {
    let mut hash = Sha256::new();
    for component in [PROFILE, core::FAMILY, loader::PROFILE, core::PROFILE] {
        hash.update(component.as_bytes());
        hash.update([0]);
    }
    hash.finalize().into()
}

/// Read actual catalog metadata, check complete immutable candidate/input bytes,
/// then compute under the same SQLite writer fence. No selected model can be
/// substituted by the caller's comparison packet. A cooperating adopt/rollback
/// cannot run between the owner check and the final numeric checkpoint.
///
/// `check_current` must consult the caller's existing live execution/resource
/// guard. It is checked before parsing, between bounded arithmetic blocks and
/// before returning. This callback does not authenticate its own caller, impose
/// a CPU quota, preempt parsing, or create permission. The caller must keep its
/// original FinalUse guard around any subsequent external effect. Returned
/// metadata is an observation and can become stale after this call.
pub fn predict_selected_pft(
    choice: PftAdoptionUseV1<'_>,
    candidate: &[u8],
    features: &[u8],
    expected: &loader::PftNativeExpectationsV1,
    mut check_current: impl FnMut() -> bool,
) -> Result<PftSelectedReadoutV1, PftSelectedReadoutErrorV1> {
    use PftSelectedReadoutErrorV1 as Error;
    let PftAdoptionUseV1 {
        selection: choice,
        recovery,
    } = choice;
    let commitment = choice
        .snapshot
        .selected()
        .ok_or(Error::Owner(CellErrorV1::Invalid(
            "PFT no selected version",
        )))?;
    let revision = choice.snapshot.revision();
    choice
        .owner
        .with_selected_manifest_guard(choice.snapshot, commitment, choice.execution, |selected| {
            let mut compute = || -> Result<PftSelectedReadoutV1, Error> {
                recovery
                    .require_current(choice.snapshot)
                    .map_err(Error::RecoveryFloor)?;
                if !check_current() {
                    return Err(Error::Numeric(core::PftErrorV1::ResourceBoundary));
                }
                let closure = selected.model().closure();
                let context = closure.release().context();
                let files = closure.files();
                if context.family != core::FAMILY
                    || closure.loader_profile() != loader_profile_digest()
                    || context.tokenizer != crate::pft_selected_inspection_v1::no_tokenizer_digest()
                    || files.len() != 1
                    || closure.roots() != [0]
                    || files[0].path != CANDIDATE_PATH
                    || files[0].role != CellFileRoleV1::Base
                    || !files[0].dependencies.is_empty()
                {
                    return Err(Error::Profile);
                }
                let file = &files[0];
                if candidate.is_empty()
                    || candidate.len() > MAX_CANDIDATE_BYTES
                    || candidate.len() as u64 != file.payload_bytes
                {
                    return Err(Error::Payload);
                }
                let model = loader::inspect_selected_candidate(
                    candidate,
                    file.payload_sha256,
                    context.layout,
                    context.base,
                )
                .map_err(Error::Loader)?;
                if expected.model != model {
                    return Err(Error::ModelIdentity);
                }
                if !check_current() {
                    return Err(Error::Numeric(core::PftErrorV1::ResourceBoundary));
                }
                let loaded = loader::load_pinned_pft(candidate, features, expected)
                    .map_err(Error::Loader)?;
                let prediction = loaded
                    .predict_checked(&mut check_current)
                    .map_err(Error::Numeric)?;
                recovery
                    .require_current(choice.snapshot)
                    .map_err(Error::RecoveryFloor)?;
                // Custodian I/O may outlive the original resource/permission guard.
                if !check_current() {
                    return Err(Error::Numeric(core::PftErrorV1::ResourceBoundary));
                }

                Ok(PftSelectedReadoutV1 {
                    version: selected.commitment(),
                    revision,
                    generation: closure.selected_generation(),
                    model,
                    input: loaded.expectations().input.clone(),
                    prediction,
                })
            };
            Ok(compute())
        })
        .map_err(Error::Owner)?
}

// Historical fixture-bound donor tests remain on the original branch.
// Current authored-input tests are in pft_fresh_current_tests.
