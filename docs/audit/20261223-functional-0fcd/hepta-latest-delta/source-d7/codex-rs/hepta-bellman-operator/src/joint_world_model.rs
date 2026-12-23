//! Bounded empirical joint outcome/next-state law; no extrapolation or authority.
//!
//! Source rows have no innovation, duration or reset fields. This API does not
//! invent them, authenticate their owners, or implement an NDU/entropic solver.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::WorkControlV1;
use crate::WorldModelError;
use crate::WorldModelSampleV1;
use crate::push_id;
use crate::world_model::MAX_COMPATIBILITY_SAMPLES;

const MAX_JOINT_ATOMS: usize = 1_024;

/// Exact source membership of one empirical atom, sorted by sample ID.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct JointSampleSourceV1 {
    pub sample_id: StableId,
    pub evidence_digest: Digest32,
}

/// Only rows with the same next state AND exact outcome are merged.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct JointTransitionAtomV1 {
    pub next_state_id: StableId,
    pub outcome: FixedQ32,
    pub count: u32,
    /// Largest-remainder Q32 approximation; exact mass is count/sample_count.
    pub probability: ProbabilityQ32,
    pub sources: Vec<JointSampleSourceV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct Estimate {
    sample_count: u32,
    atoms: Vec<JointTransitionAtomV1>,
    digest: Digest32,
}

/// Immutable fitted model. Public predictions are detached inspection values.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct JointWorldModelV1 {
    model_id: StableId,
    dataset_digest: Digest32,
    model_digest: Digest32,
    estimates: BTreeMap<(StableId, StableId), Estimate>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct JointWorldModelPredictionV1 {
    pub model_id: StableId,
    pub dataset_digest: Digest32,
    pub model_digest: Digest32,
    pub state_id: StableId,
    pub action_id: StableId,
    pub sample_count: u32,
    pub atoms: Vec<JointTransitionAtomV1>,
    pub estimate_digest: Digest32,
    pub synthetic: bool,
    pub authority: AuthorityPosture,
}

type AtomSources = BTreeMap<(StableId, i64), Vec<JointSampleSourceV1>>;

/// Fit at most 16,384 distinct source rows and 1,024 joint atoms per pair.
/// Dataset/evidence digests preserve identity, not owner authentication.
pub fn fit_joint_transition_model(
    model_id: StableId,
    dataset_digest: Digest32,
    samples: Vec<WorldModelSampleV1>,
) -> Result<JointWorldModelV1, WorldModelError> {
    fit(model_id, dataset_digest, samples, None)
}

/// Same bounded fit with host deadline/cancellation and sample+group work units.
pub fn fit_joint_transition_model_controlled_v1(
    model_id: StableId,
    dataset_digest: Digest32,
    samples: Vec<WorldModelSampleV1>,
    control: &WorkControlV1,
) -> Result<JointWorldModelV1, WorldModelError> {
    fit(model_id, dataset_digest, samples, Some(control))
}

fn fit(
    model_id: StableId,
    dataset_digest: Digest32,
    mut samples: Vec<WorldModelSampleV1>,
    control: Option<&WorkControlV1>,
) -> Result<JointWorldModelV1, WorldModelError> {
    checkpoint(control, 0)?;
    if dataset_digest.is_zero() {
        return Err(WorldModelError::EmptyDigest("joint-world-model dataset"));
    }
    if samples.is_empty() {
        return Err(WorldModelError::EmptyDataset);
    }
    if samples.len() > MAX_COMPATIBILITY_SAMPLES {
        return Err(WorldModelError::SampleLimit);
    }
    samples.sort_by(|left, right| left.sample_id.cmp(&right.sample_id));
    if let Some(pair) = samples
        .windows(2)
        .find(|pair| pair[0].sample_id == pair[1].sample_id)
    {
        return Err(WorldModelError::DuplicateSample(
            pair[0].sample_id.to_string(),
        ));
    }
    let sample_count = samples.len();
    let mut seen_evidence = BTreeSet::new();
    let mut groups: BTreeMap<(StableId, StableId), AtomSources> = BTreeMap::new();
    for (index, sample) in samples.into_iter().enumerate() {
        checkpoint(control, index + 1)?;
        if sample.evidence_digest.is_zero() {
            return Err(WorldModelError::EmptyDigest(
                "joint-world-model sample evidence",
            ));
        }
        if !seen_evidence.insert(sample.evidence_digest) {
            return Err(WorldModelError::DuplicateEvidence);
        }
        if !(-FixedQ32::ONE.raw()..=FixedQ32::ONE.raw()).contains(&sample.outcome.raw()) {
            return Err(WorldModelError::InvalidOutcome);
        }
        let group = groups
            .entry((sample.state_id, sample.action_id))
            .or_default();
        group
            .entry((sample.next_state_id, sample.outcome.raw()))
            .or_default()
            .push(JointSampleSourceV1 {
                sample_id: sample.sample_id,
                evidence_digest: sample.evidence_digest,
            });
        if group.len() > MAX_JOINT_ATOMS {
            return Err(WorldModelError::BranchLimit);
        }
    }
    let mut model_bytes = b"hepta.bellman-operator.joint-world-model.v1".to_vec();
    push_id(&mut model_bytes, &model_id);
    model_bytes.extend_from_slice(dataset_digest.as_array());
    model_bytes.extend_from_slice(
        &u32::try_from(groups.len())
            .map_err(|_| WorldModelError::Arithmetic)?
            .to_be_bytes(),
    );
    let mut estimates = BTreeMap::new();
    for (index, ((state_id, action_id), sources)) in groups.into_iter().enumerate() {
        checkpoint(control, sample_count + index + 1)?;
        let total = u32::try_from(sources.values().map(Vec::len).sum::<usize>())
            .map_err(|_| WorldModelError::Arithmetic)?;
        let atoms = probabilities(total, sources)?;
        let mut bytes = b"hepta.bellman-operator.joint-estimate.v1".to_vec();
        push_id(&mut bytes, &state_id);
        push_id(&mut bytes, &action_id);
        bytes.extend_from_slice(&total.to_be_bytes());
        bytes.extend_from_slice(
            &u32::try_from(atoms.len())
                .map_err(|_| WorldModelError::Arithmetic)?
                .to_be_bytes(),
        );
        for atom in &atoms {
            push_id(&mut bytes, &atom.next_state_id);
            bytes.extend_from_slice(&atom.outcome.raw().to_be_bytes());
            bytes.extend_from_slice(&atom.count.to_be_bytes());
            bytes.extend_from_slice(&atom.probability.raw().to_be_bytes());
            for source in &atom.sources {
                push_id(&mut bytes, &source.sample_id);
                bytes.extend_from_slice(source.evidence_digest.as_array());
            }
        }
        let digest = Digest32::of_bytes(&bytes);
        model_bytes.extend_from_slice(digest.as_array());
        estimates.insert(
            (state_id, action_id),
            Estimate {
                sample_count: total,
                atoms,
                digest,
            },
        );
        checkpoint(control, sample_count + index + 1)?;
    }
    let model_digest = Digest32::of_bytes(&model_bytes);
    checkpoint(control, sample_count + estimates.len())?;
    Ok(JointWorldModelV1 {
        model_id,
        dataset_digest,
        model_digest,
        estimates,
    })
}

/// Return the supported empirical joint law; unknown state/action pairs abstain.
pub fn predict_joint_transition(
    model: &JointWorldModelV1,
    state_id: &StableId,
    action_id: &StableId,
) -> Result<JointWorldModelPredictionV1, WorldModelError> {
    let estimate = model
        .estimates
        .get(&(state_id.clone(), action_id.clone()))
        .ok_or(WorldModelError::UnsupportedStateAction)?;
    Ok(JointWorldModelPredictionV1 {
        model_id: model.model_id.clone(),
        dataset_digest: model.dataset_digest,
        model_digest: model.model_digest,
        state_id: state_id.clone(),
        action_id: action_id.clone(),
        sample_count: estimate.sample_count,
        atoms: estimate.atoms.clone(),
        estimate_digest: estimate.digest,
        synthetic: true,
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn checkpoint(control: Option<&WorkControlV1>, completed: usize) -> Result<(), WorldModelError> {
    if let Some(control) = control {
        control.checkpoint(u64::try_from(completed).map_err(|_| WorldModelError::Arithmetic)?)?;
    }
    Ok(())
}

fn probabilities(
    total: u32,
    sources: AtomSources,
) -> Result<Vec<JointTransitionAtomV1>, WorldModelError> {
    let scale = ProbabilityQ32::ONE.raw();
    let denominator = u64::from(total);
    let mut atoms = Vec::with_capacity(sources.len());
    let mut remainders = Vec::with_capacity(sources.len());
    let mut assigned = 0_u64;
    for ((next_state_id, outcome), sources) in sources {
        let count = u32::try_from(sources.len()).map_err(|_| WorldModelError::Arithmetic)?;
        let numerator = u64::from(count)
            .checked_mul(scale)
            .ok_or(WorldModelError::Arithmetic)?;
        let base = numerator
            .checked_div(denominator)
            .ok_or(WorldModelError::Arithmetic)?;
        assigned = assigned
            .checked_add(base)
            .ok_or(WorldModelError::Arithmetic)?;
        remainders.push((atoms.len(), numerator % denominator));
        atoms.push(JointTransitionAtomV1 {
            next_state_id,
            outcome: FixedQ32::from_raw(outcome),
            count,
            probability: ProbabilityQ32::from_raw(base).map_err(|_| WorldModelError::Arithmetic)?,
            sources,
        });
    }
    remainders.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
    let leftover = usize::try_from(
        scale
            .checked_sub(assigned)
            .ok_or(WorldModelError::Arithmetic)?,
    )
    .map_err(|_| WorldModelError::Arithmetic)?;
    if leftover > remainders.len() {
        return Err(WorldModelError::Arithmetic);
    }
    for (index, _) in remainders.into_iter().take(leftover) {
        let raw = atoms[index]
            .probability
            .raw()
            .checked_add(1)
            .ok_or(WorldModelError::Arithmetic)?;
        atoms[index].probability =
            ProbabilityQ32::from_raw(raw).map_err(|_| WorldModelError::Arithmetic)?;
    }
    if atoms.iter().map(|atom| atom.probability.raw()).sum::<u64>() != scale {
        return Err(WorldModelError::Arithmetic);
    }
    Ok(atoms)
}

#[cfg(test)]
#[path = "joint_world_model_tests.rs"]
mod tests;
