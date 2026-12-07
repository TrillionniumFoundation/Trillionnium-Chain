//! Same-UID development label custody joined to the actual private process path.
//! This owner grants no Hepta Evaluation right, independent future qualification,
//! adoption or settlement. Restoring every owner/host remains outside its scope.
use super::super::super::hepta_head_grading::{
    grade_with_retained_labels, validate_retained_labels, RetainedGradeCounts,
};
use super::*;
use std::os::unix::fs::{DirBuilderExt, MetadataExt, OpenOptionsExt};

const PANEL_PROFILE: &str = "trnm-hepta-head-retained-panel-owner-v1";
const PANEL_APP_ID: i64 = 0x4852_5031;
const PRIVATE_BYTES: usize = 8_388_608;
const PANEL_SQL: &str = "CREATE TABLE retained_panel(singleton INTEGER PRIMARY KEY CHECK(singleton=1),private BLOB NOT NULL CHECK(length(private) BETWEEN 1 AND 8388608),phase TEXT NOT NULL CHECK(phase IN ('ready','reserved','retired')),revoked INTEGER NOT NULL CHECK(revoked IN (0,1)),result BLOB CHECK(result IS NULL OR length(result) BETWEEN 1 AND 262144)) STRICT";

#[derive(Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Context {
    target: Configuration,
    operation_binding: Vec<u8>,
    contract: Vec<u8>,
    input: InputIdentity,
    installed_process_policy: Hash,
}
fn context(
    target: &HeadTarget,
    binding: &NativeTaskOperationBindingV2,
    terms: &FundedServiceContractV1,
    input: &TargetInput<'_>,
) -> Result<(Context, AdmittedPanelIdentity)> {
    let (original, rows) = input.identity()?;
    check_terms(&target.cfg, &original, terms, binding, rows)?;
    let admitted = admit_panel_identity(
        input.worker,
        input.worker_sha256,
        input.pair,
        input.parent,
        input.candidate,
    )?;
    let process =
        FixedProcessOwner::open(&target.root.join("process-owner"), target.cfg.target_id)?;
    Ok((
        Context {
            target: target.cfg.clone(),
            operation_binding: binding.encode().map_err(owner_error)?,
            contract: canonical(terms)?,
            input: original,
            installed_process_policy: process.policy_digest()?,
        },
        admitted,
    ))
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct PrivateRecord {
    profile: String,
    owner_id: Hash,
    context: Context,
    secret: Hash,
    labels: Vec<u8>,
    exposure: Vec<u8>,
}
fn panel_digest(parts: &[&[u8]]) -> Hash {
    let mut h = Sha256::new();
    h.update(b"trnm-hepta-head-retained-panel-commitment-v1\0");
    for part in parts {
        h.update((part.len() as u64).to_be_bytes());
        h.update(part);
    }
    h.finalize().into()
}
/// Public commitment data. It cannot construct a reservation or live grade.
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct PanelCommitment {
    profile: String,
    owner_id: Hash,
    context_sha256: Hash,
    hidden_labels_commitment: Hash,
}
impl PrivateRecord {
    fn commitment(&self) -> Result<PanelCommitment> {
        ensure(
            self.profile == PANEL_PROFILE
                && self.owner_id != [0; 32]
                && self.secret != [0; 32]
                && !self.labels.is_empty()
                && !self.exposure.is_empty()
                && self.labels.len() <= MAX_BYTES
                && self.exposure.len() <= MAX_BYTES,
            "HEAD_PANEL_PRIVATE_RECORD",
        )?;
        let context = canonical(&self.context)?;
        Ok(PanelCommitment {
            profile: PANEL_PROFILE.into(),
            owner_id: self.owner_id,
            context_sha256: sha(&context),
            hidden_labels_commitment: panel_digest(&[
                &self.owner_id,
                &context,
                &self.labels,
                &self.exposure,
                &self.secret,
            ]),
        })
    }
}
struct State {
    private: PrivateRecord,
    phase: String,
    revoked: bool,
    result: Option<Vec<u8>>,
}
fn panel_schema(db: &Connection) -> Result<()> {
    ensure(
        db.pragma_query_value(None, "application_id", |r| r.get::<_, i64>(0))? == PANEL_APP_ID
            && db.pragma_query_value(None, "user_version", |r| r.get::<_, i64>(0))? == 1,
        "HEAD_PANEL_SCHEMA",
    )?;
    let mut q = db.prepare(
        "SELECT name,sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_*' ORDER BY name",
    )?;
    let rows = q
        .query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?)))?
        .collect::<std::result::Result<Vec<_>, _>>()?;
    ensure(
        rows == vec![("retained_panel".into(), PANEL_SQL.into())],
        "HEAD_PANEL_SCHEMA",
    )
}
fn state(db: &Connection, expected: &PanelCommitment) -> Result<State> {
    panel_schema(db)?;
    ensure(
        db.query_row("SELECT count(*) FROM retained_panel", [], |r| {
            r.get::<_, i64>(0)
        })? == 1,
        "HEAD_PANEL_ROWS",
    )?;
    let (raw, phase, revoked, result): (Vec<u8>, String, i64, Option<Vec<u8>>) = db.query_row(
        "SELECT substr(private,1,8388609),phase,revoked,substr(result,1,262145) FROM retained_panel WHERE singleton=1",
        [], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)))?;
    let private: PrivateRecord = decode(&raw, PRIVATE_BYTES)?;
    ensure(
        private.commitment()? == *expected,
        "HEAD_PANEL_COMMITMENT_CHANGED",
    )?;
    ensure(
        matches!(revoked, 0 | 1)
            && matches!(phase.as_str(), "ready" | "reserved" | "retired")
            && (result.is_some() == (phase == "retired"))
            && result
                .as_ref()
                .is_none_or(|r| !r.is_empty() && r.len() <= EVENT_BYTES),
        "HEAD_PANEL_STATE",
    )?;
    Ok(State {
        private,
        phase,
        revoked: revoked == 1,
        result,
    })
}
fn active(db: &Connection, expected: &PanelCommitment, phase: &str) -> Result<State> {
    let s = state(db, expected)?;
    ensure(!s.revoked, "HEAD_PANEL_REVOKED")?;
    ensure(s.phase == phase, "HEAD_PANEL_ALREADY_CONSUMED_OR_UNCERTAIN")?;
    Ok(s)
}
fn connect_panel(root: &Path) -> Result<Connection> {
    ensure(
        root.is_absolute() && fs::canonicalize(root)? == root,
        "HEAD_PANEL_ROOT",
    )?;
    let m = fs::symlink_metadata(root)?;
    ensure(
        m.is_dir() && !m.file_type().is_symlink() && m.mode() & 0o077 == 0,
        "HEAD_PANEL_PRIVATE_ROOT",
    )?;
    for suffix in ["", "-journal", "-wal", "-shm"] {
        match fs::symlink_metadata(root.join(format!("panel.sqlite{suffix}"))) {
            Ok(m) => ensure(
                m.is_file()
                    && !m.file_type().is_symlink()
                    && m.nlink() == 1
                    && m.mode() & 0o077 == 0,
                "HEAD_PANEL_PRIVATE_FILE",
            )?,
            Err(e) if e.kind() == std::io::ErrorKind::NotFound && !suffix.is_empty() => (),
            Err(e) => return Err(e.into()),
        }
    }
    let db = Connection::open_with_flags(
        root.join("panel.sqlite"),
        OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
    )?;
    db.busy_timeout(Duration::from_secs(5))?;
    db.pragma_update(None, "trusted_schema", false)?;
    db.pragma_update(None, "synchronous", "FULL")?;
    Ok(db)
}
/// A local same-UID owner. There is no caller-provided verifier or success flag.
pub struct RetainedPanelOwner {
    db: Connection,
    commitment: PanelCommitment,
}
#[derive(Debug, Serialize)]
pub struct PanelStatus {
    commitment: PanelCommitment,
    phase: String,
    revoked: bool,
    historical_result_sha256: Option<Hash>,
}
impl RetainedPanelOwner {
    pub fn create(
        root: &Path,
        target: &HeadTarget,
        binding: &NativeTaskOperationBindingV2,
        terms: &FundedServiceContractV1,
        input: &TargetInput<'_>,
        labels: &[u8],
        exposure: &[u8],
    ) -> Result<Self> {
        ensure(
            !target
                .history(None)?
                .state
                .records
                .contains_key(&binding.operation),
            "HEAD_PANEL_PRECOMMIT_AFTER_INTENT",
        )?;
        let (context, identity) = context(target, binding, terms, input)?;
        validate_retained_labels(&identity, labels, exposure)?;
        let mut owner_id = [0; 32];
        let mut secret = [0; 32];
        getrandom::getrandom(&mut owner_id).map_err(|_| "HEAD_PANEL_OS_RANDOM")?;
        getrandom::getrandom(&mut secret).map_err(|_| "HEAD_PANEL_OS_RANDOM")?;
        let private = PrivateRecord {
            profile: PANEL_PROFILE.into(),
            owner_id,
            context,
            secret,
            labels: labels.to_owned(),
            exposure: exposure.to_owned(),
        };
        let commitment = private.commitment()?;
        let raw = canonical(&private)?;
        ensure(raw.len() <= PRIVATE_BYTES, "HEAD_PANEL_PRIVATE_BOUND")?;
        ensure(
            root.is_absolute()
                && fs::canonicalize(root.parent().ok_or("HEAD_PANEL_ROOT")?)?
                    == root.parent().ok_or("HEAD_PANEL_ROOT")?,
            "HEAD_PANEL_ROOT",
        )?;
        fs::DirBuilder::new().mode(0o700).create(root)?;
        fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC)
            .open(root.join("panel.sqlite"))?
            .sync_all()?;
        let mut db = connect_panel(root)?;
        let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
        tx.execute_batch(PANEL_SQL)?;
        tx.execute(
            "INSERT INTO retained_panel VALUES(1,?1,'ready',0,NULL)",
            [raw],
        )?;
        tx.pragma_update(None, "application_id", PANEL_APP_ID)?;
        tx.pragma_update(None, "user_version", 1)?;
        state(&tx, &commitment)?;
        tx.commit()?;
        db.pragma_update(None, "journal_mode", "WAL")?;
        fs::File::open(root)?.sync_all()?;
        fs::File::open(root.parent().ok_or("HEAD_PANEL_ROOT")?)?.sync_all()?;
        Ok(Self { db, commitment })
    }
    pub fn open_existing(root: &Path, commitment: PanelCommitment) -> Result<Self> {
        let db = connect_panel(root)?;
        ensure(
            db.pragma_query_value(None, "journal_mode", |r| r.get::<_, String>(0))? == "wal",
            "HEAD_PANEL_JOURNAL_MODE",
        )?;
        state(&db, &commitment)?;
        Ok(Self { db, commitment })
    }
    pub fn commitment(&self) -> PanelCommitment {
        self.commitment.clone()
    }
    pub fn status(&self) -> Result<PanelStatus> {
        let s = state(&self.db, &self.commitment)?;
        Ok(PanelStatus {
            commitment: self.commitment.clone(),
            phase: s.phase,
            revoked: s.revoked,
            historical_result_sha256: s.result.as_deref().map(sha),
        })
    }
    pub fn revoke(&mut self) -> Result<()> {
        let tx = self
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        state(&tx, &self.commitment)?;
        ensure(
            tx.execute("UPDATE retained_panel SET revoked=1 WHERE singleton=1", [])? == 1,
            "HEAD_PANEL_WRITE",
        )?;
        tx.commit()?;
        Ok(())
    }
    /// Reserves before Target Intent. Dropping or crashing cannot free this panel.
    /// The returned private borrow cannot be reopened from a receipt or SQLite.
    pub fn reserve<'panel>(
        &'panel mut self,
        target: &HeadTarget,
        binding: &NativeTaskOperationBindingV2,
        terms: &FundedServiceContractV1,
        input: &TargetInput<'_>,
    ) -> Result<PanelReservation<'panel>> {
        let (context, _) = context(target, binding, terms, input)?;
        let tx = self
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let s = active(&tx, &self.commitment, "ready")?;
        ensure(s.private.context == context, "HEAD_PANEL_EXECUTION_BINDING")?;
        ensure(tx.execute("UPDATE retained_panel SET phase='reserved' WHERE singleton=1 AND phase='ready' AND revoked=0", [])? == 1,
            "HEAD_PANEL_WRITE")?;
        tx.commit()?;
        Ok(PanelReservation { panel: self })
    }
}
pub struct PanelReservation<'panel> {
    panel: &'panel mut RetainedPanelOwner,
}
pub struct PendingPanelAttempt<'panel, 'target, 'input> {
    panel: &'panel mut RetainedPanelOwner,
    pending: PendingOwnedAttempt<'target, 'input>,
}
pub struct ComputedPanelAttempt<'panel, 'target> {
    panel: &'panel mut RetainedPanelOwner,
    computed: ComputedOwnedAttempt<'target>,
}
pub struct PersistedPanelAttempt<'panel> {
    panel: &'panel mut RetainedPanelOwner,
    completed: PersistedOwnedAttempt,
}
impl<'panel> PanelReservation<'panel> {
    pub fn begin<'target, 'input>(
        self,
        target: &'target mut HeadTarget,
        node: &mut Node,
        operations: &mut NativeTaskOperationStoreV2,
        binding: &NativeTaskOperationBindingV2,
        terms: &FundedServiceContractV1,
        input: &TargetInput<'input>,
    ) -> Result<PendingPanelAttempt<'panel, 'target, 'input>> {
        let (context, _) = context(target, binding, terms, input)?;
        let s = active(&self.panel.db, &self.panel.commitment, "reserved")?;
        ensure(s.private.context == context, "HEAD_PANEL_EXECUTION_BINDING")?;
        match target.begin_owned(node, operations, binding, terms, input)? {
            OwnedDispatch::Pending(pending) => Ok(PendingPanelAttempt {
                panel: self.panel,
                pending,
            }),
            OwnedDispatch::Historical(_) => Err("HEAD_PANEL_TARGET_ALREADY_CONSUMED".into()),
        }
    }
}
impl<'panel, 'target> PendingPanelAttempt<'panel, 'target, '_> {
    pub fn compute(self) -> Result<ComputedPanelAttempt<'panel, 'target>> {
        active(&self.panel.db, &self.panel.commitment, "reserved")?;
        Ok(ComputedPanelAttempt {
            panel: self.panel,
            computed: self.pending.compute()?,
        })
    }
}
impl<'panel> ComputedPanelAttempt<'panel, '_> {
    pub fn persist(self) -> Result<PersistedPanelAttempt<'panel>> {
        // Retain actual computation/refusal even if a concurrent owner revoked.
        Ok(PersistedPanelAttempt {
            panel: self.panel,
            completed: self.computed.persist()?,
        })
    }
}
/// Public historical facts, never a grant or a constructor for private phases.
#[derive(Debug, Serialize)]
#[serde(tag = "outcome", rename_all = "snake_case")]
pub enum RetainedPanelObservation {
    DeclaredCounts {
        commitment: PanelCommitment,
        counts: RetainedGradeCounts,
        process: Box<ProcessObservation>,
        target_checkpoint: TargetCheckpoint,
    },
    NumericalRefusal {
        commitment: PanelCommitment,
        error_sha256: Hash,
        process: Box<ProcessObservation>,
        target_checkpoint: TargetCheckpoint,
    },
}
pub struct GradedPanelAttempt<'panel> {
    panel: &'panel mut RetainedPanelOwner,
    observation: RetainedPanelObservation,
    retained_sha256: Hash,
}
impl<'panel> PersistedPanelAttempt<'panel> {
    pub fn grade(self) -> Result<GradedPanelAttempt<'panel>> {
        let tx = self
            .panel
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let s = active(&tx, &self.panel.commitment, "reserved")?;
        // This private phase, not OwnedTargetExecution::Fresh or a prediction
        // supplied by another path, is the only entry to the retained labels.
        let (prediction, refusal, process) = self.completed.live.consume();
        let commitment = self.panel.commitment.clone();
        let target_checkpoint = self.completed.checkpoint;
        let observation = match (prediction, refusal) {
            (Some(prediction), None) => RetainedPanelObservation::DeclaredCounts {
                commitment,
                counts: grade_with_retained_labels(
                    &prediction,
                    &s.private.labels,
                    sha(&s.private.labels),
                    &s.private.exposure,
                    sha(&s.private.exposure),
                )?
                .retained_counts(),
                process: Box::new(process),
                target_checkpoint,
            },
            (None, Some(error_sha256)) => RetainedPanelObservation::NumericalRefusal {
                commitment,
                error_sha256,
                process: Box::new(process),
                target_checkpoint,
            },
            _ => return Err("HEAD_PANEL_PRIVATE_OUTCOME".into()),
        };
        let raw = canonical(&observation)?;
        ensure(
            !raw.is_empty() && raw.len() <= EVENT_BYTES,
            "HEAD_PANEL_RESULT_BOUND",
        )?;
        let retained_sha256 = sha(&raw);
        ensure(tx.execute("UPDATE retained_panel SET phase='retired',result=?1 WHERE singleton=1 AND phase='reserved' AND revoked=0", [raw])? == 1,
            "HEAD_PANEL_WRITE")?;
        active(&tx, &self.panel.commitment, "retired")?;
        tx.commit()?;
        Ok(GradedPanelAttempt {
            panel: self.panel,
            observation,
            retained_sha256,
        })
    }
}
impl GradedPanelAttempt<'_> {
    /// The final local revocation/readback linearization point. Later revocation
    /// cannot erase disclosed counts. Cold recovery exposes only historical status.
    pub fn release(self) -> Result<RetainedPanelObservation> {
        let tx = self
            .panel
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let s = active(&tx, &self.panel.commitment, "retired")?;
        ensure(
            s.result.as_deref().map(sha) == Some(self.retained_sha256),
            "HEAD_PANEL_RESULT_CHANGED",
        )?;
        tx.commit()?;
        Ok(self.observation)
    }
}
