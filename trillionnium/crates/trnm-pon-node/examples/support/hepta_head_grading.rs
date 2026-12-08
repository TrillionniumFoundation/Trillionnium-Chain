//! Label-separated paired action grading for the native Hepta head family.
//!
//! This computes declared-panel observations only. Retained digests are data
//! commitments; they authenticate no source, publication owner, independent
//! grader, arrival time, current permission or once-only execution.
//! The worker entry takes no labels. The grader accepts only the opaque result
//! made by that entry, never a caller-deserialized prediction or success flag.
use super::hepta_cell_head_v1::{admit_pair, HeadPairMetadata, MAX_BYTES};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeSet;
use trnm_pon_node::Result;

pub const WORKER_PROFILE: &str = "trnm-hepta-head-panel-input-v1";
pub const GRADER_PROFILE: &str = "trnm-hepta-head-retained-labels-v1";
pub const EXPOSURE_PROFILE: &str = "trnm-hepta-head-known-inputs-v1";
const RULE: &str = "argmax-lowest-unless-abstain-v1";
pub const UNIQUE_WORKER_PROFILE: &str = "trnm-hepta-head-unique-maximum-panel-input-v1";
pub const UNIQUE_GRADER_PROFILE: &str = "trnm-hepta-head-unique-maximum-retained-labels-v1";
pub const UNIQUE_RULE: &str = "cell-head-action-unique-maximum-or-uncertainty-abstain-v1";

#[path = "hepta_head_action_contract.rs"]
mod action_contract;
use action_contract::ActionContract;

#[derive(Clone, Copy, Debug, Serialize, Deserialize, Eq, PartialEq)]
#[serde(rename_all = "snake_case")]
enum Panel {
    Future,
    Retention,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Assignment {
    panel: Panel,
    request_ids: Vec<String>,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct WorkerRequest {
    profile: String,
    pair_contract_sha256: [u8; 32],
    panels: Vec<Assignment>,
}
#[derive(Clone, Debug, Serialize, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
struct PairIdentity {
    pair_contract_sha256: [u8; 32],
    parent_sha256: [u8; 32],
    candidate_sha256: [u8; 32],
    parent_generation: u64,
    candidate_generation: u64,
    parent_binding_digest: [u8; 32],
    candidate_binding_digest: [u8; 32],
    candidate_ids: Vec<String>,
    input_context_digest: [u8; 32],
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct LabelRow {
    panel: Panel,
    request_id: String,
    input_digest: [u8; 32],
    expected_action_id: String,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct GraderPlan {
    profile: String,
    worker_request_sha256: [u8; 32],
    pair: PairIdentity,
    known_inputs_sha256: [u8; 32],
    action_rule: String,
    rows: Vec<LabelRow>,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Exposure {
    profile: String,
    input_context_digest: [u8; 32],
    known_input_digests: Vec<[u8; 32]>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Numerical {
    logits_q24: Vec<i64>,
    value_q24: i64,
    uncertainty_q24: i64,
    abstain: bool,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct NativeRow {
    request_id: String,
    parent: Numerical,
    candidate: Numerical,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct NativeReport {
    profile: String,
    contract_sha256: [u8; 32],
    parent_sha256: [u8; 32],
    candidate_sha256: [u8; 32],
    parent_binding_digest: [u8; 32],
    candidate_binding_digest: [u8; 32],
    candidate_ids: Vec<String>,
    rows: Vec<NativeRow>,
}
#[derive(Debug, Serialize)]
struct PredictionRow {
    panel: Panel,
    request_id: String,
    input_digest: [u8; 32],
    parent_action_id: Option<String>,
    candidate_action_id: Option<String>,
}
/// Opaque computation output. No Deserialize and no authority/eligibility flags.
#[derive(Debug, Serialize)]
pub struct PanelPrediction {
    profile: &'static str,
    worker_request_sha256: [u8; 32],
    pair: PairIdentity,
    action_rule: &'static str,
    rows: Vec<PredictionRow>,
}
#[derive(Debug, Default, Serialize, PartialEq, Eq)]
struct Counts {
    neither: u64,
    parent_only: u64,
    candidate_only: u64,
    both: u64,
}
impl Counts {
    fn add(&mut self, parent: bool, candidate: bool) {
        match (parent, candidate) {
            (false, false) => self.neither += 1,
            (true, false) => self.parent_only += 1,
            (false, true) => self.candidate_only += 1,
            (true, true) => self.both += 1,
        }
    }
}
/// Declared labels can produce a numeric gain. That is never a usefulness token.
#[derive(Debug, Serialize)]
pub struct GradeObservation {
    profile: &'static str,
    worker_request_sha256: [u8; 32],
    grader_plan_sha256: [u8; 32],
    known_inputs_sha256: [u8; 32],
    pair: PairIdentity,
    action_rule: &'static str,
    future: Counts,
    retention: Counts,
    future_success_count_delta: i64,
    old_parent_successes_preserved: bool,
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
fn decode<T: DeserializeOwned + Serialize>(raw: &[u8], pin: [u8; 32]) -> Result<T> {
    ensure(
        !raw.is_empty() && raw.len() <= MAX_BYTES && sha(raw) == pin,
        "DENSE_EVAL_RETAINED_BYTES",
    )?;
    let value: T = serde_json::from_slice(raw)?;
    ensure(
        serde_json::to_vec(&value)? == raw,
        "DENSE_EVAL_CANONICAL_BYTES",
    )?;
    Ok(value)
}
fn context(source: [u8; 32], encoder: [u8; 32], width: u64) -> [u8; 32] {
    let mut h = Sha256::new();
    h.update(b"trnm-hepta-head-q24-input-context-v1\0");
    h.update(source);
    h.update(encoder);
    h.update(width.to_be_bytes());
    h.finalize().into()
}
fn input_digest(context: [u8; 32], input: &[i64]) -> [u8; 32] {
    let mut h = Sha256::new();
    h.update(b"trnm-hepta-head-q24-input-v1\0");
    h.update(context);
    h.update((input.len() as u64).to_be_bytes());
    for value in input {
        h.update(value.to_be_bytes());
    }
    h.finalize().into()
}
fn selected(
    output: &Numerical,
    candidates: &[String],
    contract: ActionContract,
) -> Result<Option<String>> {
    ensure(
        !output.logits_q24.is_empty() && output.logits_q24.len() == candidates.len(),
        "DENSE_EVAL_ACTION_WIDTH",
    )?;
    if output.abstain {
        return Ok(None);
    }
    let mut best = 0;
    for index in 1..output.logits_q24.len() {
        if output.logits_q24[index] > output.logits_q24[best] {
            best = index;
        }
    }
    if contract == ActionContract::UniqueMaximum
        && output
            .logits_q24
            .iter()
            .filter(|&&value| value == output.logits_q24[best])
            .count()
            != 1
    {
        return Ok(None);
    }
    Ok(Some(candidates[best].clone()))
}

/// Canonical data admission only; this type carries no owner permission.
pub struct AdmittedPanelRequest {
    request: WorkerRequest,
}
impl AdmittedPanelRequest {
    pub(super) fn uses_unique_maximum(&self) -> bool {
        self.request.profile == UNIQUE_WORKER_PROFILE
    }
    pub fn row_count(&self) -> usize {
        self.request
            .panels
            .iter()
            .map(|p| p.request_ids.len())
            .sum()
    }
}
pub fn admit_panel_request(
    request_raw: &[u8],
    retained_request_sha256: [u8; 32],
) -> Result<AdmittedPanelRequest> {
    let request: WorkerRequest = decode(request_raw, retained_request_sha256)?;
    ActionContract::for_worker(&request.profile)?;
    ensure(
        request.panels.len() == 2
            && request.panels[0].panel == Panel::Future
            && request.panels[1].panel == Panel::Retention
            && request
                .panels
                .iter()
                .all(|p| (1..=64).contains(&p.request_ids.len()))
            && request
                .panels
                .iter()
                .map(|p| p.request_ids.len())
                .sum::<usize>()
                <= 64,
        "DENSE_EVAL_PANEL_SCHEDULE",
    )?;
    Ok(AdmittedPanelRequest { request })
}

/// Frozen input identity only: no outcomes, labels, live execution or permission.
#[derive(Debug, Serialize)]
struct PanelInputIdentityRow {
    panel: Panel,
    request_id: String,
    input_digest: [u8; 32],
}

/// This opaque value is deliberately distinct from PanelPrediction. Admission
/// checks the exact codec and panel identities without running a Q24 dot product.
#[derive(Debug, Serialize)]
pub struct AdmittedPanelIdentity {
    profile: &'static str,
    worker_request_sha256: [u8; 32],
    pair: PairIdentity,
    action_rule: &'static str,
    rows: Vec<PanelInputIdentityRow>,
}
impl AdmittedPanelIdentity {
    pub fn uses_unique_maximum(&self) -> bool {
        self.action_rule == UNIQUE_RULE
    }
    pub fn row_count(&self) -> usize {
        self.rows.len()
    }
}

fn panel_identity(
    admitted: AdmittedPanelRequest,
    retained_request_sha256: [u8; 32],
    metadata: HeadPairMetadata,
) -> Result<AdmittedPanelIdentity> {
    let declared_rows = admitted.row_count();
    let request = admitted.request;
    let contract = ActionContract::for_worker(&request.profile)?;
    contract.check_pair(metadata.uses_unique_maximum())?;
    ensure(
        request.pair_contract_sha256 == metadata.contract_sha256,
        "DENSE_EVAL_NATIVE_IDENTITY",
    )?;
    let input_context = context(
        metadata.source_profile_digest,
        metadata.encoder_digest,
        metadata.input_width as u64,
    );
    let schedule: Vec<_> = request
        .panels
        .iter()
        .flat_map(|panel| panel.request_ids.iter().map(move |id| (panel.panel, id)))
        .collect();
    ensure(
        declared_rows == schedule.len() && schedule.len() == metadata.rows.len(),
        "DENSE_EVAL_ROW_COUNT",
    )?;
    let mut seen_inputs = BTreeSet::new();
    let mut rows = Vec::with_capacity(metadata.rows.len());
    for ((panel, id), input) in schedule.iter().zip(&metadata.rows) {
        ensure(*id == &input.request_id, "DENSE_EVAL_ROW_ORDER")?;
        let fingerprint = input_digest(input_context, &input.input_q24);
        ensure(
            seen_inputs.insert(fingerprint),
            "DENSE_EVAL_REPEATED_EFFECTIVE_INPUT",
        )?;
        rows.push(PanelInputIdentityRow {
            panel: *panel,
            request_id: input.request_id.clone(),
            input_digest: fingerprint,
        });
    }
    Ok(AdmittedPanelIdentity {
        profile: contract.identity_profile(),
        worker_request_sha256: retained_request_sha256,
        pair: PairIdentity {
            pair_contract_sha256: metadata.contract_sha256,
            parent_sha256: metadata.parent_sha256,
            candidate_sha256: metadata.candidate_sha256,
            parent_generation: metadata.parent_generation,
            candidate_generation: metadata.candidate_generation,
            parent_binding_digest: metadata.parent_binding_digest,
            candidate_binding_digest: metadata.candidate_binding_digest,
            candidate_ids: metadata.candidate_ids,
            input_context_digest: input_context,
        },
        action_rule: contract.rule(),
        rows,
    })
}

/// Metadata-only admission for a future concrete owned-process join. This type
/// cannot be graded and can never stand in for a fresh PanelPrediction. Valid
/// input/parameter ranges may still produce a rejected numerical output.
pub fn admit_panel_identity(
    request_raw: &[u8],
    retained_request_sha256: [u8; 32],
    pair_contract_raw: &[u8],
    parent_raw: &[u8],
    candidate_raw: &[u8],
) -> Result<AdmittedPanelIdentity> {
    let admitted = admit_panel_request(request_raw, retained_request_sha256)?;
    let pair = admit_pair(
        pair_contract_raw,
        admitted.request.pair_contract_sha256,
        parent_raw,
        candidate_raw,
    )?;
    panel_identity(admitted, retained_request_sha256, pair.metadata())
}

/// Worker-side input has artifacts, features, ordered actions and panel/row IDs.
/// No retained labels, outcome scores or claimed permissions are accepted.
/// Exactly one explicit evaluation follows the original codec's admission.
pub fn evaluate_panel(
    request_raw: &[u8],
    retained_request_sha256: [u8; 32],
    pair_contract_raw: &[u8],
    parent_raw: &[u8],
    candidate_raw: &[u8],
) -> Result<PanelPrediction> {
    let admitted = admit_panel_request(request_raw, retained_request_sha256)?;
    let pair = admit_pair(
        pair_contract_raw,
        admitted.request.pair_contract_sha256,
        parent_raw,
        candidate_raw,
    )?;
    let expected_report_profile = pair.result_profile();
    let identity = panel_identity(admitted, retained_request_sha256, pair.metadata())?;
    let contract = ActionContract::for_identity(identity.profile, identity.action_rule)?;
    // Only serialization of the opaque, freshly computed core result enters
    // this projection. No externally supplied prediction JSON is accepted.
    let report: NativeReport = serde_json::from_value(serde_json::to_value(pair.evaluate()?)?)?;
    ensure(
        report.profile == expected_report_profile
            && report.contract_sha256 == identity.pair.pair_contract_sha256
            && report.parent_sha256 == identity.pair.parent_sha256
            && report.candidate_sha256 == identity.pair.candidate_sha256
            && report.parent_binding_digest == identity.pair.parent_binding_digest
            && report.candidate_binding_digest == identity.pair.candidate_binding_digest
            && report.candidate_ids == identity.pair.candidate_ids,
        "DENSE_EVAL_NATIVE_PROFILE",
    )?;
    ensure(
        report.rows.len() == identity.rows.len(),
        "DENSE_EVAL_ROW_COUNT",
    )?;
    let mut rows = Vec::with_capacity(report.rows.len());
    for (expected, output) in identity.rows.iter().zip(&report.rows) {
        ensure(
            expected.request_id == output.request_id,
            "DENSE_EVAL_ROW_ORDER",
        )?;
        ensure(
            output.parent.value_q24 == output.candidate.value_q24
                && output.parent.uncertainty_q24 == output.candidate.uncertainty_q24,
            "DENSE_EVAL_FROZEN_AUXILIARY",
        )?;
        rows.push(PredictionRow {
            panel: expected.panel,
            request_id: expected.request_id.clone(),
            input_digest: expected.input_digest,
            parent_action_id: selected(&output.parent, &report.candidate_ids, contract)?,
            candidate_action_id: selected(&output.candidate, &report.candidate_ids, contract)?,
        });
    }
    Ok(PanelPrediction {
        profile: contract.prediction_profile(),
        worker_request_sha256: retained_request_sha256,
        pair: identity.pair,
        action_rule: contract.rule(),
        rows,
    })
}

/// Grader-side entry. The caller must independently retain the label and
/// exposure pins. This validates their data relationship, not who retained
/// them or whether the known-exposure record is complete. No owner hook exists.
fn checked_label_plan(
    identity: &AdmittedPanelIdentity,
    plan_raw: &[u8],
    retained_plan_sha256: [u8; 32],
    exposure_raw: &[u8],
    retained_exposure_sha256: [u8; 32],
) -> Result<GraderPlan> {
    let contract = ActionContract::for_identity(identity.profile, identity.action_rule)?;
    let plan: GraderPlan = decode(plan_raw, retained_plan_sha256)?;
    let exposure: Exposure = decode(exposure_raw, retained_exposure_sha256)?;
    ensure(
        plan.profile == contract.grader_profile() && exposure.profile == EXPOSURE_PROFILE,
        "DENSE_EVAL_GRADER_PROFILE",
    )?;
    ensure(
        plan.worker_request_sha256 == identity.worker_request_sha256
            && plan.pair == identity.pair
            && plan.action_rule == contract.rule()
            && plan.known_inputs_sha256 == retained_exposure_sha256
            && exposure.input_context_digest == identity.pair.input_context_digest,
        "DENSE_EVAL_FROZEN_GRADER_IDENTITY",
    )?;
    ensure(
        (1..=4096).contains(&exposure.known_input_digests.len())
            && exposure.known_input_digests.iter().all(|x| *x != [0; 32])
            && exposure.known_input_digests.windows(2).all(|p| p[0] < p[1]),
        "DENSE_EVAL_EXPOSURE_SET",
    )?;
    ensure(
        plan.rows.len() == identity.rows.len(),
        "DENSE_EVAL_GRADER_ROWS",
    )?;
    for (label, observed) in plan.rows.iter().zip(&identity.rows) {
        ensure(
            label.panel == observed.panel
                && label.request_id == observed.request_id
                && label.input_digest == observed.input_digest,
            "DENSE_EVAL_GRADER_ROW_BINDING",
        )?;
        ensure(
            identity
                .pair
                .candidate_ids
                .contains(&label.expected_action_id),
            "DENSE_EVAL_LABEL_ACTION",
        )?;
        if observed.panel == Panel::Future {
            ensure(
                exposure
                    .known_input_digests
                    .binary_search(&observed.input_digest)
                    .is_err(),
                "DENSE_EVAL_KNOWN_FUTURE_INPUT",
            )?;
        }
    }
    Ok(plan)
}

/// Metadata-only validation before a panel commitment or target Intent.
/// This constructs no prediction and performs no model calculation.
pub(crate) fn validate_retained_labels(
    identity: &AdmittedPanelIdentity,
    plan_raw: &[u8],
    exposure_raw: &[u8],
) -> Result<()> {
    checked_label_plan(
        identity,
        plan_raw,
        sha(plan_raw),
        exposure_raw,
        sha(exposure_raw),
    )?;
    Ok(())
}

/// Counts disclosed only after the new retained owner durably retires its panel.
/// Neither the low-entropy plan hash nor the private exposure hash is published.
#[derive(Debug, Serialize)]
pub struct RetainedGradeCounts {
    future: Counts,
    retention: Counts,
    future_success_count_delta: i64,
    old_parent_successes_preserved: bool,
}
impl GradeObservation {
    pub(crate) fn retained_counts(self) -> RetainedGradeCounts {
        RetainedGradeCounts {
            future: self.future,
            retention: self.retention,
            future_success_count_delta: self.future_success_count_delta,
            old_parent_successes_preserved: self.old_parent_successes_preserved,
        }
    }
}

pub fn grade_with_retained_labels(
    prediction: &PanelPrediction,
    plan_raw: &[u8],
    retained_plan_sha256: [u8; 32],
    exposure_raw: &[u8],
    retained_exposure_sha256: [u8; 32],
) -> Result<GradeObservation> {
    let contract = ActionContract::for_prediction(prediction.profile, prediction.action_rule)?;
    let identity = AdmittedPanelIdentity {
        profile: contract.identity_profile(),
        worker_request_sha256: prediction.worker_request_sha256,
        pair: prediction.pair.clone(),
        action_rule: prediction.action_rule,
        rows: prediction
            .rows
            .iter()
            .map(|row| PanelInputIdentityRow {
                panel: row.panel,
                request_id: row.request_id.clone(),
                input_digest: row.input_digest,
            })
            .collect(),
    };
    let plan = checked_label_plan(
        &identity,
        plan_raw,
        retained_plan_sha256,
        exposure_raw,
        retained_exposure_sha256,
    )?;
    let mut future = Counts::default();
    let mut retention = Counts::default();
    for (label, observed) in plan.rows.iter().zip(&prediction.rows) {
        let counts = if observed.panel == Panel::Future {
            &mut future
        } else {
            &mut retention
        };
        counts.add(
            observed.parent_action_id.as_ref() == Some(&label.expected_action_id),
            observed.candidate_action_id.as_ref() == Some(&label.expected_action_id),
        );
    }
    // Same paired count/retention semantics as dev_circuit_evaluation.py;
    // this action-family calculation does not enter that runtime's schema.
    let delta = future.candidate_only as i64 - future.parent_only as i64;
    let preserved = retention.both > 0 && retention.parent_only == 0;
    Ok(GradeObservation {
        profile: contract.grade_profile(),
        worker_request_sha256: prediction.worker_request_sha256,
        grader_plan_sha256: retained_plan_sha256,
        known_inputs_sha256: retained_exposure_sha256,
        pair: prediction.pair.clone(),
        action_rule: contract.rule(),
        future,
        retention,
        future_success_count_delta: delta,
        old_parent_successes_preserved: preserved,
    })
}
#[path = "hepta_head_process_entry.rs"]
pub mod process_entry;
#[cfg(target_os = "linux")]
#[path = "hepta_head_process_owner.rs"]
#[allow(
    dead_code,
    reason = "Shared grading examples compile without the concrete target route; the target example exercises this module."
)]
pub(crate) mod process_owner;
#[cfg(target_os = "linux")]
pub use process_owner::{ProcessLimits, ProcessObservation};

#[cfg(test)]
#[path = "hepta_head_grading_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "hepta_head_unique_maximum_tests.rs"]
mod unique_maximum_tests;
