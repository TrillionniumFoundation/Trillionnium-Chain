//! Prior commitments for the explicit, read-only native Task development bridge.
//! None contains a future native parent or bound Cell contract, so reservation
//! does not require a hash fixed point. These identities confer no authority.
use super::*;

pub const PROFILE: &str = "pon-native-cell-task-computation-dev-v1";
pub const CLAIM_SCHEMA: &str = "pon-native-cell-task-computation-dev-v1/claim";

/// Deterministically derived from bounded, validated canonical owner bytes.
/// Public inspection supports building the original contract before reserving
/// it; there is no Deserialize implementation, authorization or execution flag.
#[derive(Clone, Debug, Serialize, PartialEq, Eq)]
pub struct NativeCellTaskCommitmentsV1 {
    request: Hash,
    model: Hash,
    input: Hash,
    output_spec: Hash,
    qualified_work: Hash,
    evaluation_protocol: Hash,
}

impl NativeCellTaskCommitmentsV1 {
    pub fn request(&self) -> Hash {
        self.request
    }
    pub fn model(&self) -> Hash {
        self.model
    }
    pub fn input(&self) -> Hash {
        self.input
    }
    pub fn output_spec(&self) -> Hash {
        self.output_spec
    }
    pub fn qualified_work(&self) -> Hash {
        self.qualified_work
    }
    pub fn evaluation_protocol(&self) -> Hash {
        self.evaluation_protocol
    }
}

fn commitments(admission: &OwnerAdmission, request: Hash) -> Result<NativeCellTaskCommitmentsV1> {
    Ok(NativeCellTaskCommitmentsV1 {
        request,
        model: digest(&admission.before.model_artifact)?,
        // Ordered complete tuples retain ID, origin, exact lower-case UTF-8
        // content hex and label. They authenticate none of those declarations.
        input: hash(
            b"pon-native-cell-task-computation-dev-v1/input",
            &[&canonical(&admission.inputs)?],
        ),
        output_spec: hash(
            b"pon-native-cell-task-computation-dev-v1/output-spec",
            &[&canonical(&json!({
                "cell_profile":super::PROFILE,"claim_schema":CLAIM_SCHEMA,
                "result":["output","after_state","after_model","segment_root"]
            }))?],
        ),
        qualified_work: hash(
            b"pon-native-cell-task-computation-dev-v1/qualified-work",
            &[&canonical(&json!({
                "cell_profile":super::PROFILE,"work_target":admission.work_target,
                "full_w1_proofs":5,"verification":"full-replay"
            }))?],
        ),
        evaluation_protocol: hash(
            b"pon-native-cell-task-computation-dev-v1/evaluation-protocol",
            &[&canonical(&json!({
                "cell_profile":super::PROFILE,"input_profile":INPUT_PROFILE,
                "policy":admission.policy
            }))?],
        ),
    })
}

/// Compute only prior byte commitments, without accessing a Node or reserving
/// anything. The later Node path compares these to its original full contract.
pub fn owner_commitments(owner_raw: &[u8]) -> Result<NativeCellTaskCommitmentsV1> {
    let admission: OwnerAdmission = decode(owner_raw, ADMISSION_LIMIT)?;
    validate_admission(&admission)?;
    commitments(&admission, Sha256::digest(owner_raw).into())
}

impl ExpectedCellTask {
    pub(crate) fn native_task_commitments(&self) -> Result<NativeCellTaskCommitmentsV1> {
        commitments(&self.admission, self.owner_admission_sha256)
    }

    // Called only after the concrete Node verifies the actual journal and its
    // original reservation/begin pins. No caller-selected context API exists.
    pub(crate) fn with_native_task_context(mut self, context: Hash) -> Self {
        self.contract_id = hash(
            b"pon-native-cell-task-computation-dev-v1/contract",
            &[&self.contract_id, &context],
        );
        self.claim_schema = CLAIM_SCHEMA;
        self
    }

    pub(crate) fn native_task_live_window(&self) -> (u64, u64) {
        (
            self.admission.issued_at_unix_seconds,
            self.admission.deadline_unix_seconds,
        )
    }
}
