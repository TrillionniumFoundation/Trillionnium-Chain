//! Data-only replay of the exact Hepta `cell-head-affine-q24-v1` artifact.
//!
//! The upstream codec, digest and toward-zero arithmetic are preserved. This is
//! not the int257 Cell, ILM2, a training proof, a checkpoint or a payment receipt.
//! A caller-retained contract SHA pins bytes; it authenticates no owner. No
//! result can construct a VerifiedCell, grant FinalUse or enter settlement.
//! Historical donor fixtures and their original replay tests remain on the
//! unmerged donor branch. Current authored numeric controls are separate.

use serde::{de::DeserializeOwned, Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeSet;
use trnm_pon_node::Result;

pub const ARTIFACT_PROFILE: &str = "cell-head-affine-q24-v1";
pub const PAIR_PROFILE: &str = "trnm-hepta-cell-head-pair-replay-v1";
/// Independent signed-identity producer ABI. The unsigned V1 domain is unchanged.
pub const SIGNED_DUAL_PAIR_PROFILE: &str = "trnm-hepta-cell-head-signed-dual-pair-replay-v1";
/// Explicit signed-dual family whose action projection requires a unique maximum.
pub const SIGNED_DUAL_UNIQUE_PAIR_PROFILE: &str =
    "trnm-hepta-cell-head-signed-dual-unique-maximum-pair-replay-v1";
pub const MAX_BYTES: usize = 1_048_576;
const MAX_ROWS: usize = 64;
const Q24: i128 = 1 << 24;
const BOUND: i64 = 8 * (1 << 24);
const ACTION_PROFILE: &str = "cell-action-head-affine-q24-toward-zero-v1";
const INPUT_RECIPE: &str = "witnessed-cell-sparse-activation-q24-v1";

#[path = "hepta_cell_head_signed_dual.rs"]
mod signed_dual;

/// Field order is the original Hepta WireHead order, not sorted-key JSON.
#[derive(Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Head {
    profile: String,
    cell_id: String,
    generation: u64,
    encoder_digest: [u8; 32],
    head_digest: [u8; 32],
    input_width: usize,
    action_width: usize,
    weights_q24: Vec<i64>,
    bias_q24: Vec<i64>,
    abstain_threshold_q24: i64,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    request_id: String,
    input_q24: Vec<i64>,
}

/// Descriptive input only. Binding digests must be frozen independently of a
/// producer's claim; even an exact match carries no permission or provenance.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Contract {
    profile: String,
    parent_sha256: [u8; 32],
    candidate_sha256: [u8; 32],
    source_profile_digest: [u8; 32],
    parent_binding_digest: [u8; 32],
    candidate_binding_digest: [u8; 32],
    candidate_ids: Vec<String>,
    rows: Vec<Row>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct NumericalOutput {
    logits_q24: Vec<i64>,
    value_q24: i64,
    uncertainty_q24: i64,
    abstain: bool,
}

#[derive(Debug, Serialize)]
struct ReplayedRow {
    request_id: String,
    parent: NumericalOutput,
    candidate: NumericalOutput,
}

/// Not deserializable and contains no authority, eligibility or payment fields.
/// Serialization is a historical numerical observation, never an owner token.
#[derive(Debug, Serialize)]
pub struct ReplayReport {
    profile: &'static str,
    contract_sha256: [u8; 32],
    parent_sha256: [u8; 32],
    candidate_sha256: [u8; 32],
    parent_binding_digest: [u8; 32],
    candidate_binding_digest: [u8; 32],
    candidate_ids: Vec<String>,
    rows: Vec<ReplayedRow>,
}

/// Checked pair metadata contains no numerical output or authority. Calling
/// admission never evaluates a matrix row and cannot certify output bounds.
#[derive(Clone, Debug, Serialize)]
pub struct HeadInputMetadata {
    pub(super) request_id: String,
    pub(super) input_q24: Vec<i64>,
}
#[derive(Clone, Debug, Serialize)]
pub struct HeadPairMetadata {
    profile: &'static str,
    pub(super) contract_sha256: [u8; 32],
    pub(super) parent_sha256: [u8; 32],
    pub(super) candidate_sha256: [u8; 32],
    pub(super) parent_generation: u64,
    pub(super) candidate_generation: u64,
    pub(super) parent_binding_digest: [u8; 32],
    pub(super) candidate_binding_digest: [u8; 32],
    pub(super) candidate_ids: Vec<String>,
    pub(super) source_profile_digest: [u8; 32],
    pub(super) encoder_digest: [u8; 32],
    pub(super) input_width: usize,
    pub(super) rows: Vec<HeadInputMetadata>,
}
impl HeadPairMetadata {
    pub(super) fn uses_unique_maximum(&self) -> bool {
        self.profile == "trnm-hepta-signed-dual-unique-maximum-head-pair-metadata-v1"
    }
}

/// Data admission only. Private parameters cannot be replaced after validation.
/// No Deserialize, current owner permission, numerical success or useful-work
/// eligibility is represented by this type.
pub struct AdmittedHeadPair {
    contract: Contract,
    parent: Head,
    candidate: Head,
    contract_sha256: [u8; 32],
}
impl AdmittedHeadPair {
    pub(super) fn result_profile(&self) -> &'static str {
        if self.contract.profile == SIGNED_DUAL_UNIQUE_PAIR_PROFILE {
            "trnm-hepta-cell-head-signed-dual-unique-maximum-pair-replay-v1/result"
        } else if self.contract.profile == SIGNED_DUAL_PAIR_PROFILE {
            "trnm-hepta-cell-head-signed-dual-pair-replay-v1/result"
        } else {
            "trnm-hepta-cell-head-pair-replay-v1/result"
        }
    }

    pub fn metadata(&self) -> HeadPairMetadata {
        HeadPairMetadata {
            profile: if self.contract.profile == SIGNED_DUAL_UNIQUE_PAIR_PROFILE {
                "trnm-hepta-signed-dual-unique-maximum-head-pair-metadata-v1"
            } else if self.contract.profile == SIGNED_DUAL_PAIR_PROFILE {
                "trnm-hepta-signed-dual-head-pair-metadata-v1"
            } else {
                "trnm-hepta-head-pair-metadata-v1"
            },
            contract_sha256: self.contract_sha256,
            parent_sha256: self.contract.parent_sha256,
            candidate_sha256: self.contract.candidate_sha256,
            parent_generation: self.parent.generation,
            candidate_generation: self.candidate.generation,
            parent_binding_digest: self.contract.parent_binding_digest,
            candidate_binding_digest: self.contract.candidate_binding_digest,
            candidate_ids: self.contract.candidate_ids.clone(),
            source_profile_digest: self.contract.source_profile_digest,
            encoder_digest: self.parent.encoder_digest,
            input_width: self.parent.input_width,
            rows: self
                .contract
                .rows
                .iter()
                .map(|row| HeadInputMetadata {
                    request_id: row.request_id.clone(),
                    input_q24: row.input_q24.clone(),
                })
                .collect(),
        }
    }

    /// The numerical work is explicit and remains subject to every original
    /// arithmetic/output invariant. Metadata admission alone does not run this.
    pub fn evaluate(&self) -> Result<ReplayReport> {
        let contract = &self.contract;
        let parent = &self.parent;
        let candidate = &self.candidate;
        let rows = contract
            .rows
            .iter()
            .map(|row| {
                Ok(ReplayedRow {
                    request_id: row.request_id.clone(),
                    parent: evaluate(parent, &row.input_q24)?,
                    candidate: evaluate(candidate, &row.input_q24)?,
                })
            })
            .collect::<Result<Vec<_>>>()?;
        Ok(ReplayReport {
            profile: self.result_profile(),
            contract_sha256: self.contract_sha256,
            parent_sha256: contract.parent_sha256,
            candidate_sha256: contract.candidate_sha256,
            parent_binding_digest: contract.parent_binding_digest,
            candidate_binding_digest: contract.candidate_binding_digest,
            candidate_ids: contract.candidate_ids.clone(),
            rows,
        })
    }
}

fn sha(raw: &[u8]) -> [u8; 32] {
    Sha256::digest(raw).into()
}

fn ensure(ok: bool, message: &'static str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(message.into())
    }
}

fn decode<T: DeserializeOwned + Serialize>(raw: &[u8]) -> Result<T> {
    ensure(!raw.is_empty() && raw.len() <= MAX_BYTES, "HEAD_BYTES")?;
    let value: T = serde_json::from_slice(raw)?;
    ensure(serde_json::to_vec(&value)? == raw, "HEAD_CANONICAL_BYTES")?;
    Ok(value)
}

fn stable_id(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 128
        && value
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"._-:".contains(&b))
}

fn vector_digest(digest: &mut Sha256, values: &[i64]) {
    digest.update((values.len() as u64).to_be_bytes());
    for value in values {
        digest.update(value.to_be_bytes());
    }
}

fn head_digest(head: &Head) -> [u8; 32] {
    let mut digest = Sha256::new();
    digest.update(b"hepta.neuron.cell-head.v1");
    digest.update((head.cell_id.len() as u64).to_be_bytes());
    digest.update(head.cell_id.as_bytes());
    digest.update(head.generation.to_be_bytes());
    digest.update(head.encoder_digest);
    digest.update((head.input_width as u64).to_be_bytes());
    digest.update((head.action_width as u64).to_be_bytes());
    digest.update(head.abstain_threshold_q24.to_be_bytes());
    vector_digest(&mut digest, &head.weights_q24);
    vector_digest(&mut digest, &head.bias_q24);
    digest.finalize().into()
}

fn model(raw: &[u8]) -> Result<Head> {
    let head: Head = decode(raw)?;
    ensure(head.profile == ARTIFACT_PROFILE, "HEAD_PROFILE")?;
    ensure(
        stable_id(&head.cell_id) && head.generation > 0,
        "HEAD_IDENTITY",
    )?;
    ensure(
        head.encoder_digest != [0; 32] && head.head_digest != [0; 32],
        "HEAD_EMPTY_DIGEST",
    )?;
    ensure(
        (1..=4096).contains(&head.input_width) && (1..=16).contains(&head.action_width),
        "HEAD_SHAPE",
    )?;
    let rows = head.action_width + 2;
    let parameters = rows * head.input_width; // bounded before multiplication
    ensure(
        parameters <= 262_144
            && head.weights_q24.len() == parameters
            && head.bias_q24.len() == rows,
        "HEAD_SHAPE",
    )?;
    ensure(
        head.weights_q24
            .iter()
            .chain(&head.bias_q24)
            .all(|n| (-BOUND..=BOUND).contains(n))
            && (0..=BOUND).contains(&head.abstain_threshold_q24),
        "HEAD_PARAMETER_RANGE",
    )?;
    ensure(
        head_digest(&head) == head.head_digest,
        "HEAD_PARAMETER_DIGEST",
    )?;
    Ok(head)
}

fn identity_encoder(source: [u8; 32], width: usize) -> [u8; 32] {
    let mut digest = Sha256::new();
    digest.update(b"hepta.cell-activation-identity.feature-space.v1\0");
    digest.update(b"cell-activation-identity-q24-v1\0");
    digest.update(INPUT_RECIPE.as_bytes());
    digest.update([0]);
    digest.update(source);
    digest.update((width as u64).to_le_bytes());
    digest.finalize().into()
}

fn binding(head: &Head, artifact: [u8; 32], contract: &Contract) -> Result<[u8; 32]> {
    if matches!(
        contract.profile.as_str(),
        SIGNED_DUAL_PAIR_PROFILE | SIGNED_DUAL_UNIQUE_PAIR_PROFILE
    ) {
        return signed_dual::binding(head, artifact, contract);
    }
    // Exact upstream CellActionHeadBindingV1::for_head tuple and row order.
    Ok(sha(&serde_json::to_vec(&(
        ACTION_PROFILE,
        INPUT_RECIPE,
        artifact,
        contract.source_profile_digest,
        head.input_width,
        &contract.candidate_ids,
        &head.cell_id,
        head.generation,
        head.generation,
        head.encoder_digest,
        head.head_digest,
        head.input_width,
    ))?))
}

fn evaluate(head: &Head, input: &[i64]) -> Result<NumericalOutput> {
    let mut scores = Vec::with_capacity(head.action_width + 2);
    for (row, &bias) in head.bias_q24.iter().enumerate() {
        let mut sum = i128::from(bias).checked_mul(Q24).ok_or("HEAD_ARITHMETIC")?;
        for (&feature, &weight) in input
            .iter()
            .zip(&head.weights_q24[row * head.input_width..(row + 1) * head.input_width])
        {
            let product = i128::from(feature)
                .checked_mul(i128::from(weight))
                .ok_or("HEAD_ARITHMETIC")?;
            sum = sum.checked_add(product).ok_or("HEAD_ARITHMETIC")?;
        }
        // Signed Rust integer division rounds toward zero, as in Hepta.
        let score = i64::try_from(sum / Q24).map_err(|_| "HEAD_ARITHMETIC")?;
        ensure((-BOUND..=BOUND).contains(&score), "HEAD_OUTPUT_RANGE")?;
        scores.push(score);
    }
    let value_q24 = scores[head.action_width];
    let uncertainty_q24 = scores[head.action_width + 1];
    ensure(uncertainty_q24 >= 0, "HEAD_OUTPUT_RANGE")?;
    Ok(NumericalOutput {
        logits_q24: scores[..head.action_width].to_vec(),
        value_q24,
        uncertainty_q24,
        abstain: uncertainty_q24 > head.abstain_threshold_q24,
    })
}

/// Admit an action-only, consecutive-generation pair under frozen identity
/// coordinates. The contract pin must come from the caller's retained input,
/// not from the candidate being checked. This verifies content and metadata;
/// it does not prove how training produced the candidate, source consent, a
/// chain parent, CURRENT, independent utility, checkpoint adoption or FinalUse.
pub fn admit_pair(
    contract_raw: &[u8],
    retained_contract_sha256: [u8; 32],
    parent_raw: &[u8],
    candidate_raw: &[u8],
) -> Result<AdmittedHeadPair> {
    ensure(
        !contract_raw.is_empty()
            && contract_raw.len() <= MAX_BYTES
            && sha(contract_raw) == retained_contract_sha256,
        "HEAD_CONTRACT_SHA256",
    )?;
    let contract: Contract = decode(contract_raw)?;
    ensure(
        matches!(
            contract.profile.as_str(),
            PAIR_PROFILE | SIGNED_DUAL_PAIR_PROFILE | SIGNED_DUAL_UNIQUE_PAIR_PROFILE
        ),
        "HEAD_PAIR_PROFILE",
    )?;
    let signed_dual = matches!(
        contract.profile.as_str(),
        SIGNED_DUAL_PAIR_PROFILE | SIGNED_DUAL_UNIQUE_PAIR_PROFILE
    );
    ensure(
        !parent_raw.is_empty()
            && parent_raw.len() <= MAX_BYTES
            && !candidate_raw.is_empty()
            && candidate_raw.len() <= MAX_BYTES
            && sha(parent_raw) == contract.parent_sha256
            && sha(candidate_raw) == contract.candidate_sha256,
        "HEAD_ARTIFACT_SHA256",
    )?;
    let parent = model(parent_raw)?;
    let candidate = model(candidate_raw)?;
    ensure(
        parent.cell_id == candidate.cell_id
            && parent.generation.checked_add(1) == Some(candidate.generation)
            && parent.encoder_digest == candidate.encoder_digest
            && parent.input_width == candidate.input_width
            && parent.action_width == candidate.action_width,
        "HEAD_PARENT_RELATION",
    )?;
    let frozen_start = parent.action_width * parent.input_width;
    ensure(
        parent.weights_q24[frozen_start..] == candidate.weights_q24[frozen_start..]
            && parent.bias_q24[parent.action_width..]
                == candidate.bias_q24[candidate.action_width..]
            && parent.abstain_threshold_q24 == candidate.abstain_threshold_q24,
        "HEAD_FROZEN_AUXILIARY",
    )?;
    let width_allowed = if signed_dual {
        (1..=4096).contains(&parent.input_width)
    } else {
        (5..=256).contains(&parent.input_width)
    };
    let expected_encoder = if signed_dual {
        signed_dual::identity_encoder(contract.source_profile_digest, parent.input_width)
    } else {
        identity_encoder(contract.source_profile_digest, parent.input_width)
    };
    ensure(
        contract.source_profile_digest != [0; 32]
            && width_allowed
            && contract.candidate_ids.len() == parent.action_width
            && contract.candidate_ids.iter().all(|s| stable_id(s))
            && contract.candidate_ids.iter().collect::<BTreeSet<_>>().len()
                == contract.candidate_ids.len()
            && expected_encoder == parent.encoder_digest,
        "HEAD_IDENTITY_COORDINATES",
    )?;
    ensure(
        binding(&parent, contract.parent_sha256, &contract)? == contract.parent_binding_digest
            && binding(&candidate, contract.candidate_sha256, &contract)?
                == contract.candidate_binding_digest,
        "HEAD_ORDERED_BINDING",
    )?;
    ensure((1..=MAX_ROWS).contains(&contract.rows.len()), "HEAD_ROWS")?;
    let mut ids = BTreeSet::new();
    for row in &contract.rows {
        ensure(
            stable_id(&row.request_id)
                && ids.insert(&row.request_id)
                && row.input_q24.len() == parent.input_width
                && row.input_q24.iter().all(|n| {
                    if signed_dual {
                        (-BOUND..=BOUND).contains(n)
                    } else {
                        (0..=BOUND).contains(n)
                    }
                }),
            "HEAD_INPUT",
        )?;
    }
    Ok(AdmittedHeadPair {
        contract,
        parent,
        candidate,
        contract_sha256: retained_contract_sha256,
    })
}

/// Original replay entry and numerical result wire remain unchanged.
pub fn replay_pair(
    contract_raw: &[u8],
    retained_contract_sha256: [u8; 32],
    parent_raw: &[u8],
    candidate_raw: &[u8],
) -> Result<ReplayReport> {
    admit_pair(
        contract_raw,
        retained_contract_sha256,
        parent_raw,
        candidate_raw,
    )?
    .evaluate()
}

// Historical producer fixture-bound donor tests remain on the original branch.
// Current authored controls are in tests/hepta_cell_head_fresh_current.rs.

// Recovered ordinary codec/shape/binding controls use only authored current
// inputs, not the retired historical producer fixtures.
#[cfg(test)]
#[path = "hepta_cell_head_current_security_tests.rs"]
mod current_security_tests;
