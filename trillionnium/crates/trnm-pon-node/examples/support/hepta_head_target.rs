//! Local target-owned once fence for declared native-head computation.
//!
//! The real Node and M12 owners are reused. This target owns a third journal;
//! restoring only Node/M12 never restores this journal. Same-host paths are not
//! independent administrators, and rollback of the target itself is outside
//! this boundary. No evaluation-purpose source/label lease or payment is made.
use super::hepta_cell_head_v1::MAX_BYTES;
use super::hepta_head_grading::{admit_panel_request, evaluate_panel, PanelPrediction};
use rusqlite::{params, Connection, OpenFlags, TransactionBehavior};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fs,
    path::{Path, PathBuf},
    time::Duration,
};
use trnm_pon_node::{Error, Node, Result};
use trnm_protocol::funded_service_task_v1::FundedServiceContractV1;
use trnm_service_settlement::native_budget::{
    task_operation_v2::{
        NativeTaskContractObservationV2, NativeTaskOperationBindingV2, NativeTaskOperationStoreV2,
        NativeTaskStatusV2,
    },
    NativeBudgetAnchorV1, NativeBudgetConfigV1, NativeBudgetReplayV1, NativeBudgetResourcesV1,
};
type Hash = [u8; 32];
const PROFILE: &str = "trnm-hepta-head-local-target-v1";
const UNIQUE_PROFILE: &str = "trnm-hepta-head-unique-maximum-local-target-v1";
const APP_ID: i64 = 0x4848_5431;
const EVENT_BYTES: usize = 262_144;
const META: &str = "CREATE TABLE head_target_meta(singleton INTEGER PRIMARY KEY CHECK(singleton=1),configuration BLOB NOT NULL,sequence INTEGER NOT NULL,root BLOB NOT NULL CHECK(length(root)=32)) STRICT";
const EVENTS: &str = "CREATE TABLE head_target_events(sequence INTEGER PRIMARY KEY,payload BLOB NOT NULL CHECK(length(payload) BETWEEN 1 AND 262144),root BLOB NOT NULL CHECK(length(root)=32)) STRICT";

fn ensure(ok: bool, code: &'static str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(code.into())
    }
}
fn owner_error(e: impl std::fmt::Display) -> Error {
    e.to_string().into()
}
fn sha(raw: &[u8]) -> Hash {
    Sha256::digest(raw).into()
}
fn digest(domain: &[u8], parts: &[&[u8]]) -> Hash {
    let mut h = Sha256::new();
    h.update(b"trnm-hepta-head-local-target-v1\0");
    h.update((domain.len() as u64).to_be_bytes());
    h.update(domain);
    for p in parts {
        h.update((p.len() as u64).to_be_bytes());
        h.update(p);
    }
    h.finalize().into()
}
fn canonical<T: Serialize>(v: &T) -> Result<Vec<u8>> {
    Ok(serde_json::to_vec(v)?)
}
fn decode<T: DeserializeOwned + Serialize>(raw: &[u8], max: usize) -> Result<T> {
    ensure(!raw.is_empty() && raw.len() <= max, "HEAD_TARGET_BYTES")?;
    let value: T = serde_json::from_slice(raw)?;
    ensure(canonical(&value)? == raw, "HEAD_TARGET_CANONICAL")?;
    Ok(value)
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Configuration {
    profile: String,
    target_id: Hash,
    network: Hash,
    parameters: Hash,
    genesis: Hash,
    max_records: u32,
}
impl Configuration {
    fn check(&self, cfg: &NativeBudgetConfigV1, expected: Hash) -> Result<()> {
        ensure(
            matches!(self.profile.as_str(), PROFILE | UNIQUE_PROFILE)
                && self.target_id == expected
                && expected != [0; 32]
                && self.network == cfg.network
                && self.parameters == cfg.parameters
                && self.genesis == cfg.genesis
                && self.max_records == cfg.max_records
                && (1..=64).contains(&self.max_records)
                && ![self.network, self.parameters, self.genesis].contains(&[0; 32]),
            "HEAD_TARGET_CONFIGURATION",
        )
    }
}
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct InputIdentity {
    worker: Hash,
    pair: Hash,
    parent: Hash,
    candidate: Hash,
}
/// Descriptive bytes, never an execution or evaluation-purpose capability.
pub struct TargetInput<'a> {
    pub worker: &'a [u8],
    pub worker_sha256: Hash,
    pub pair: &'a [u8],
    pub parent: &'a [u8],
    pub candidate: &'a [u8],
}
impl TargetInput<'_> {
    fn identity(&self) -> Result<(InputIdentity, u64)> {
        ensure(
            [self.worker, self.pair, self.parent, self.candidate]
                .iter()
                .all(|x| !x.is_empty() && x.len() <= MAX_BYTES)
                && sha(self.worker) == self.worker_sha256,
            "HEAD_TARGET_INPUT",
        )?;
        let admitted = admit_panel_request(self.worker, self.worker_sha256)?;
        Ok((
            InputIdentity {
                worker: self.worker_sha256,
                pair: sha(self.pair),
                parent: sha(self.parent),
                candidate: sha(self.candidate),
            },
            admitted.row_count() as u64,
        ))
    }
}
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Anchor {
    block: Hash,
    state_root: Hash,
    height: u64,
    generation: u64,
}
impl Anchor {
    fn from_native(value: NativeBudgetAnchorV1, cfg: &Configuration) -> Result<Self> {
        ensure(
            value.network == cfg.network
                && value.parameters == cfg.parameters
                && value.genesis == cfg.genesis
                && value.block != [0; 32]
                && value.state_root != [0; 32],
            "HEAD_TARGET_NODE_CONTEXT",
        )?;
        Ok(Self {
            block: value.block,
            state_root: value.state_root,
            height: value.height,
            generation: value.generation,
        })
    }
}
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Completion {
    Prediction { bytes: Vec<u8>, sha256: Hash },
    Refusal { error_sha256: Hash },
}
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Intent {
        binding: Vec<u8>,
        terms: Vec<u8>,
        input: InputIdentity,
        rows: u64,
    },
    Running {
        operation: Hash,
        anchor: Anchor,
    },
    Complete {
        operation: Hash,
        completion: Completion,
    },
}
#[derive(Clone, Debug, PartialEq, Eq)]
struct Record {
    binding: Vec<u8>,
    terms: Vec<u8>,
    input: InputIdentity,
    rows: u64,
    running: Option<Anchor>,
    completion: Option<Completion>,
}
#[derive(Clone, Debug, Default, PartialEq, Eq)]
struct State {
    records: BTreeMap<Hash, Record>,
}
fn scope(cfg: &Configuration, input: &InputIdentity) -> Result<Hash> {
    Ok(digest(b"invocation", &[&cfg.target_id, &canonical(input)?]))
}
fn output_spec(cfg: &Configuration) -> Hash {
    let profile: &[u8] = if cfg.profile == UNIQUE_PROFILE {
        b"trnm-hepta-head-unique-maximum-panel-prediction-v1"
    } else {
        b"trnm-hepta-head-panel-prediction-v1"
    };
    digest(b"output", &[profile])
}
fn work_kind() -> Hash {
    digest(b"work", &[b"unqualified-declared-panel-computation"])
}
fn check_terms(
    cfg: &Configuration,
    input: &InputIdentity,
    terms: &FundedServiceContractV1,
    binding: &NativeTaskOperationBindingV2,
    rows: u64,
) -> Result<()> {
    binding.validate().map_err(owner_error)?;
    ensure(
        (1..=64).contains(&rows)
            && terms.request == input.worker
            && terms.model == input.candidate
            && terms.input == input.pair
            && terms.output_spec == output_spec(cfg)
            && terms.qualified_work == work_kind()
            && terms.evaluation_protocol == scope(cfg, input)?
            && binding.target_scope == terms.evaluation_protocol
            && terms.provider == binding.beneficiary,
        "HEAD_TARGET_CONTRACT_INPUT",
    )?;
    // This checks declared shape/cap sanity, not measured CPU or physical cap enforcement.
    ensure(
        matches!(binding.resource_cap, NativeBudgetResourcesV1::Evaluation{
        evaluation_cpu_ns, evaluated_examples } if evaluation_cpu_ns>0 && evaluated_examples>=rows),
        "HEAD_TARGET_DECLARED_RESOURCE_CAP",
    )
}
impl State {
    fn apply(&mut self, event: &Event, cfg: &Configuration) -> Result<()> {
        match event {
            Event::Intent {
                binding,
                terms,
                input,
                rows,
            } => {
                let b = NativeTaskOperationBindingV2::decode(binding).map_err(owner_error)?;
                let t: FundedServiceContractV1 = decode(terms, 4096)?;
                check_terms(cfg, input, &t, &b, *rows)?;
                ensure(
                    self.records.len() < cfg.max_records as usize
                        && !self.records.contains_key(&b.operation),
                    "HEAD_TARGET_OPERATION_REUSE",
                )?;
                for old in self.records.values() {
                    let prior =
                        NativeTaskOperationBindingV2::decode(&old.binding).map_err(owner_error)?;
                    ensure(
                        prior.task != b.task
                            && prior.claim != b.claim
                            && old.input.worker != input.worker,
                        "HEAD_TARGET_TASK_CLAIM_OR_REQUEST_REUSE",
                    )?;
                }
                self.records.insert(
                    b.operation,
                    Record {
                        binding: binding.clone(),
                        terms: terms.clone(),
                        input: input.clone(),
                        rows: *rows,
                        running: None,
                        completion: None,
                    },
                );
            }
            Event::Running { operation, anchor } => {
                let r = self
                    .records
                    .get_mut(operation)
                    .ok_or("HEAD_TARGET_UNKNOWN_OPERATION")?;
                ensure(
                    r.running.is_none()
                        && r.completion.is_none()
                        && anchor.block != [0; 32]
                        && anchor.state_root != [0; 32],
                    "HEAD_TARGET_RUNNING_REPLAY",
                )?;
                r.running = Some(anchor.clone());
            }
            Event::Complete {
                operation,
                completion,
            } => {
                let r = self
                    .records
                    .get_mut(operation)
                    .ok_or("HEAD_TARGET_UNKNOWN_OPERATION")?;
                ensure(
                    r.running.is_some() && r.completion.is_none(),
                    "HEAD_TARGET_COMPLETION_REPLAY",
                )?;
                match completion {
                    Completion::Prediction { bytes, sha256 } => ensure(
                        !bytes.is_empty() && bytes.len() <= 65_536 && sha(bytes) == *sha256,
                        "HEAD_TARGET_PREDICTION_BYTES",
                    )?,
                    Completion::Refusal { error_sha256 } => {
                        ensure(*error_sha256 != [0; 32], "HEAD_TARGET_REFUSAL")?
                    }
                }
                r.completion = Some(completion.clone());
            }
        }
        Ok(())
    }
}
struct History {
    state: State,
    sequence: u64,
    root: Hash,
    prefixes: BTreeMap<u64, Hash>,
}
fn schema(db: &Connection) -> Result<()> {
    ensure(
        db.pragma_query_value(None, "application_id", |r| r.get::<_, i64>(0))? == APP_ID
            && db.pragma_query_value(None, "user_version", |r| r.get::<_, i64>(0))? == 1,
        "HEAD_TARGET_SCHEMA",
    )?;
    let mut q = db.prepare(
        "SELECT name,sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_*' ORDER BY name",
    )?;
    let rows = q
        .query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?)))?
        .collect::<std::result::Result<Vec<_>, _>>()?;
    ensure(
        rows == vec![
            ("head_target_events".into(), EVENTS.into()),
            ("head_target_meta".into(), META.into()),
        ],
        "HEAD_TARGET_SCHEMA",
    )
}
fn load(db: &Connection, cfg: &Configuration) -> Result<History> {
    schema(db)?;
    ensure(
        db.query_row("SELECT count(*) FROM head_target_meta", [], |r| {
            r.get::<_, u64>(0)
        })? == 1,
        "HEAD_TARGET_META",
    )?;
    let (configuration,sequence,root):(Vec<u8>,u64,Vec<u8>)=db.query_row(
        "SELECT substr(configuration,1,4097),sequence,substr(root,1,33) FROM head_target_meta WHERE singleton=1",
        [],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?)))?;
    ensure(
        configuration == canonical(cfg)?
            && root.len() == 32
            && sequence <= u64::from(cfg.max_records) * 3,
        "HEAD_TARGET_META",
    )?;
    let mut q=db.prepare("SELECT sequence,length(payload),substr(payload,1,262145),substr(root,1,33) FROM head_target_events ORDER BY sequence LIMIT ?1")?;
    let rows = q
        .query_map([u64::from(cfg.max_records) * 3 + 1], |r| {
            Ok((
                r.get::<_, u64>(0)?,
                r.get::<_, usize>(1)?,
                r.get::<_, Vec<u8>>(2)?,
                r.get::<_, Vec<u8>>(3)?,
            ))
        })?
        .collect::<std::result::Result<Vec<_>, _>>()?;
    ensure(rows.len() as u64 == sequence, "HEAD_TARGET_EVENT_COUNT")?;
    let mut state = State::default();
    let mut current = [0; 32];
    let mut prefixes = BTreeMap::from([(0, current)]);
    for (index, (seq, len, payload, observed)) in rows.into_iter().enumerate() {
        ensure(
            seq == index as u64 + 1 && len == payload.len(),
            "HEAD_TARGET_EVENT_BYTES",
        )?;
        let event: Event = decode(&payload, EVENT_BYTES)?;
        current = digest(b"event", &[&current, &seq.to_be_bytes(), &payload]);
        ensure(observed.as_slice() == current, "HEAD_TARGET_EVENT_ROOT")?;
        state.apply(&event, cfg)?;
        prefixes.insert(seq, current);
    }
    ensure(root.as_slice() == current, "HEAD_TARGET_HEAD")?;
    Ok(History {
        state,
        sequence,
        root: current,
        prefixes,
    })
}
fn paths(root: &Path, existing: bool) -> Result<()> {
    ensure(cfg!(target_os = "linux"), "HEAD_TARGET_LINUX_ONLY")?;
    ensure(
        root.is_absolute() && root.file_name().is_some(),
        "HEAD_TARGET_ROOT",
    )?;
    let m = fs::symlink_metadata(root)?;
    ensure(
        m.is_dir() && !m.file_type().is_symlink(),
        "HEAD_TARGET_ROOT",
    )?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        ensure(m.mode() & 0o077 == 0, "HEAD_TARGET_PRIVATE_ROOT")?;
    }
    for suffix in ["", "-journal", "-wal", "-shm"] {
        let p = root.join(format!("target.sqlite{suffix}"));
        match fs::symlink_metadata(&p) {
            Ok(m) => {
                ensure(
                    m.is_file() && !m.file_type().is_symlink(),
                    "HEAD_TARGET_FILE",
                )?;
                #[cfg(unix)]
                {
                    use std::os::unix::fs::MetadataExt;
                    ensure(m.nlink() == 1, "HEAD_TARGET_FILE_ALIAS")?;
                }
            }
            Err(e)
                if e.kind() == std::io::ErrorKind::NotFound
                    && (!existing || !suffix.is_empty()) => {}
            Err(e) => return Err(e.into()),
        }
    }
    Ok(())
}
fn connect(root: &Path, create: bool) -> Result<Connection> {
    paths(root, !create)?;
    let mut flags = OpenFlags::SQLITE_OPEN_READ_WRITE;
    if create {
        flags |= OpenFlags::SQLITE_OPEN_CREATE;
    }
    let db = Connection::open_with_flags(root.join("target.sqlite"), flags)?;
    db.busy_timeout(Duration::from_secs(5))?;
    db.pragma_update(None, "trusted_schema", false)?;
    db.pragma_update(None, "synchronous", "FULL")?;
    Ok(db)
}

/// A consistency cursor, not a permission or independent anti-rollback witness.
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct TargetCheckpoint {
    pub target_id: Hash,
    pub sequence: u64,
    pub root: Hash,
}
/// Historical opaque bytes never reconstruct a fresh PanelPrediction.
#[derive(Debug, Serialize)]
pub struct HistoricalExecution {
    pub operation: Hash,
    pub target_id: Hash,
    pub worker_request_sha256: Hash,
    pub phase: &'static str,
    pub prediction_sha256: Option<Hash>,
    pub prediction_bytes: Option<Vec<u8>>,
    pub refusal_sha256: Option<Hash>,
    pub checkpoint: TargetCheckpoint,
}
pub enum TargetExecution {
    Fresh {
        prediction: PanelPrediction,
        checkpoint: TargetCheckpoint,
    },
    Historical(HistoricalExecution),
}
pub struct HeadTarget {
    db: Connection,
    cfg: Configuration,
    root: PathBuf,
}
impl HeadTarget {
    pub fn create(root: &Path, cfg: NativeBudgetConfigV1) -> Result<Self> {
        Self::create_for_profile(root, cfg, PROFILE)
    }
    /// Separate opt-in target contract; an old target cannot adopt this rule.
    pub fn create_unique_maximum(root: &Path, cfg: NativeBudgetConfigV1) -> Result<Self> {
        Self::create_for_profile(root, cfg, UNIQUE_PROFILE)
    }
    fn create_for_profile(root: &Path, cfg: NativeBudgetConfigV1, profile: &str) -> Result<Self> {
        ensure(cfg!(target_os = "linux"), "HEAD_TARGET_LINUX_ONLY")?;
        ensure(
            root.is_absolute() && root.file_name().is_some(),
            "HEAD_TARGET_ROOT",
        )?;
        let mut id = [0; 32];
        getrandom::getrandom(&mut id).map_err(|_| "HEAD_TARGET_RANDOM")?;
        let configuration = Configuration {
            profile: profile.into(),
            target_id: id,
            network: cfg.network,
            parameters: cfg.parameters,
            genesis: cfg.genesis,
            max_records: cfg.max_records,
        };
        configuration.check(&cfg, id)?;
        let mut builder = fs::DirBuilder::new();
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            builder.mode(0o700);
        }
        builder.create(root)?;
        let mut db = connect(root, true)?;
        ensure(
            db.query_row(
                "SELECT count(*) FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'",
                [],
                |r| r.get::<_, u64>(0),
            )? == 0,
            "HEAD_TARGET_CREATE_EXISTING",
        )?;
        let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
        tx.execute_batch(META)?;
        tx.execute_batch(EVENTS)?;
        tx.execute(
            "INSERT INTO head_target_meta VALUES(1,?1,0,?2)",
            params![canonical(&configuration)?, [0u8; 32].as_slice()],
        )?;
        tx.pragma_update(None, "application_id", APP_ID)?;
        tx.pragma_update(None, "user_version", 1)?;
        load(&tx, &configuration)?;
        tx.commit()?;
        db.pragma_update(None, "journal_mode", "WAL")?;
        fs::File::open(root)?.sync_all()?;
        fs::File::open(root.parent().ok_or("HEAD_TARGET_ROOT")?)?.sync_all()?;
        let result = Self {
            db,
            cfg: configuration,
            root: root.to_owned(),
        };
        result.history(None)?;
        Ok(result)
    }
    pub fn open_existing(
        root: &Path,
        cfg: NativeBudgetConfigV1,
        expected_target_id: Hash,
    ) -> Result<Self> {
        let db = connect(root, false)?;
        schema(&db)?;
        let raw: Vec<u8> = db.query_row(
            "SELECT substr(configuration,1,4097) FROM head_target_meta WHERE singleton=1",
            [],
            |r| r.get(0),
        )?;
        let configuration: Configuration = decode(&raw, 4096)?;
        configuration.check(&cfg, expected_target_id)?;
        ensure(
            db.pragma_query_value(None, "journal_mode", |r| r.get::<_, String>(0))? == "wal",
            "HEAD_TARGET_JOURNAL_MODE",
        )?;
        let result = Self {
            db,
            cfg: configuration,
            root: root.to_owned(),
        };
        result.history(None)?;
        Ok(result)
    }
    pub fn target_id(&self) -> Hash {
        self.cfg.target_id
    }
    fn history(&self, minimum: Option<&TargetCheckpoint>) -> Result<History> {
        let tx = self.db.unchecked_transaction()?;
        let h = load(&tx, &self.cfg)?;
        if let Some(c) = minimum {
            ensure(
                c.target_id == self.cfg.target_id && h.prefixes.get(&c.sequence) == Some(&c.root),
                "HEAD_TARGET_CHECKPOINT_REWIND",
            )?;
        }
        tx.commit()?;
        Ok(h)
    }
    fn checkpoint_of(&self, h: &History) -> TargetCheckpoint {
        TargetCheckpoint {
            target_id: self.cfg.target_id,
            sequence: h.sequence,
            root: h.root,
        }
    }
    pub fn checkpoint(&self) -> Result<TargetCheckpoint> {
        Ok(self.checkpoint_of(&self.history(None)?))
    }
    fn append(&mut self, event: Event) -> Result<TargetCheckpoint> {
        let tx = self
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let mut h = load(&tx, &self.cfg)?;
        h.state.apply(&event, &self.cfg)?;
        let raw = canonical(&event)?;
        ensure(raw.len() <= EVENT_BYTES, "HEAD_TARGET_EVENT_BYTES")?;
        let seq = h.sequence + 1;
        let root = digest(b"event", &[&h.root, &seq.to_be_bytes(), &raw]);
        ensure(
            tx.execute(
                "INSERT INTO head_target_events VALUES(?1,?2,?3)",
                params![seq, raw, root.as_slice()],
            )? == 1,
            "HEAD_TARGET_WRITE",
        )?;
        ensure(tx.execute("UPDATE head_target_meta SET sequence=?1,root=?2 WHERE singleton=1 AND sequence=?3 AND root=?4",
            params![seq,root.as_slice(),h.sequence,h.root.as_slice()])?==1,"HEAD_TARGET_WRITE")?;
        let after = load(&tx, &self.cfg)?;
        ensure(
            after.state == h.state && after.sequence == seq && after.root == root,
            "HEAD_TARGET_READBACK",
        )?;
        tx.commit()?;
        let c = TargetCheckpoint {
            target_id: self.cfg.target_id,
            sequence: seq,
            root,
        };
        self.history(Some(&c))?;
        Ok(c)
    }
    /// Invocation terms to freeze in the real TSC1 contract. Descriptive only.
    pub fn bind_contract(
        &self,
        input: &TargetInput<'_>,
        terms: &mut FundedServiceContractV1,
    ) -> Result<()> {
        let (identity, _) = input.identity()?;
        self.check_input_action_profile(input)?;
        terms.request = identity.worker;
        terms.model = identity.candidate;
        terms.input = identity.pair;
        terms.output_spec = output_spec(&self.cfg);
        terms.qualified_work = work_kind();
        terms.evaluation_protocol = scope(&self.cfg, &identity)?;
        Ok(())
    }
    fn check_input_action_profile(&self, input: &TargetInput<'_>) -> Result<()> {
        let request = admit_panel_request(input.worker, input.worker_sha256)?;
        ensure(
            request.uses_unique_maximum() == (self.cfg.profile == UNIQUE_PROFILE),
            "HEAD_TARGET_ACTION_PROFILE",
        )
    }
    pub fn observe(
        &self,
        operation: Hash,
        minimum: Option<&TargetCheckpoint>,
    ) -> Result<HistoricalExecution> {
        let h = self.history(minimum)?;
        let r = h
            .state
            .records
            .get(&operation)
            .ok_or("HEAD_TARGET_UNKNOWN_OPERATION")?;
        let (phase, prediction_sha256, prediction_bytes, refusal_sha256) = match &r.completion {
            Some(Completion::Prediction { bytes, sha256 }) => {
                ("complete", Some(*sha256), Some(bytes.clone()), None)
            }
            Some(Completion::Refusal { error_sha256 }) => {
                ("refused", None, None, Some(*error_sha256))
            }
            None if r.running.is_some() => ("running_unresolved", None, None, None),
            None => ("intent_unresolved", None, None, None),
        };
        Ok(HistoricalExecution {
            operation,
            target_id: self.cfg.target_id,
            worker_request_sha256: r.input.worker,
            phase,
            prediction_sha256,
            prediction_bytes,
            refusal_sha256,
            checkpoint: self.checkpoint_of(&h),
        })
    }
    fn retain_intent(
        &mut self,
        binding: &NativeTaskOperationBindingV2,
        terms: &FundedServiceContractV1,
        input: InputIdentity,
        rows: u64,
    ) -> Result<bool> {
        check_terms(&self.cfg, &input, terms, binding, rows)?;
        let bytes = binding.encode().map_err(owner_error)?;
        let terms = canonical(terms)?;
        // This lookup is advisory; append replays and checks the full state in
        // an IMMEDIATE transaction. A concurrent loser fails before Node access.
        let h = self.history(None)?;
        if let Some(old) = h.state.records.get(&binding.operation) {
            ensure(
                old.binding == bytes
                    && old.terms == terms
                    && old.input == input
                    && old.rows == rows,
                "HEAD_TARGET_REPLAY_BINDING",
            )?;
            return Ok(false);
        }
        self.append(Event::Intent {
            binding: bytes,
            terms,
            input,
            rows,
        })?;
        Ok(true)
    }
    fn check_current(
        &self,
        observed: &NativeTaskContractObservationV2,
        binding: &NativeTaskOperationBindingV2,
        terms: &FundedServiceContractV1,
        input: &InputIdentity,
    ) -> Result<Anchor> {
        ensure(
            observed.task == binding.task
                && observed.contract_digest == binding.contract_digest
                && terms.digest(self.cfg.network, self.cfg.parameters, observed.payer)
                    == binding.contract_digest
                && observed.request == input.worker
                && observed.model == input.candidate
                && observed.input == input.pair
                && observed.output_spec == output_spec(&self.cfg)
                && observed.provider == binding.beneficiary
                && observed.amount == terms.budget
                && observed.remaining == terms.budget
                && observed.delivery_deadline == terms.delivery_deadline
                && observed.dispute_deadline == terms.dispute_deadline
                && observed.status == NativeTaskStatusV2::Reserved
                && observed.output.is_none()
                && observed.receipt_height.is_none(),
            "HEAD_TARGET_CURRENT_CONTRACT",
        )?;
        Anchor::from_native(observed.anchor, &self.cfg)
    }
    /// Actual local Node/M12 begin and target intent precede a single call to the
    /// fixed native worker. There is no caller-supplied success flag/callback.
    /// Costs, completion, delivery and payment in M12 remain untouched.
    pub fn execute(
        &mut self,
        node: &mut Node,
        operations: &mut NativeTaskOperationStoreV2,
        binding: &NativeTaskOperationBindingV2,
        terms: &FundedServiceContractV1,
        input: &TargetInput<'_>,
    ) -> Result<TargetExecution> {
        if !self.start_once(node, operations, binding, terms, input)? {
            return Ok(TargetExecution::Historical(
                self.observe(binding.operation, None)?,
            ));
        }
        #[cfg(test)]
        tests::worker_entered();
        let outcome = evaluate_panel(
            input.worker,
            input.worker_sha256,
            input.pair,
            input.parent,
            input.candidate,
        );
        #[cfg(test)]
        tests::after_boundary("computed");
        match outcome {
            Ok(prediction) => {
                let bytes = canonical(&prediction)?;
                let checkpoint = self.append(Event::Complete {
                    operation: binding.operation,
                    completion: Completion::Prediction {
                        sha256: sha(&bytes),
                        bytes,
                    },
                })?;
                #[cfg(test)]
                tests::after_boundary("complete");
                Ok(TargetExecution::Fresh {
                    prediction,
                    checkpoint,
                })
            }
            Err(error) => {
                self.append(Event::Complete {
                    operation: binding.operation,
                    completion: Completion::Refusal {
                        error_sha256: sha(error.to_string().as_bytes()),
                    },
                })?;
                Err(error)
            }
        }
    }
    fn start_once(
        &mut self,
        node: &mut Node,
        operations: &mut NativeTaskOperationStoreV2,
        binding: &NativeTaskOperationBindingV2,
        terms: &FundedServiceContractV1,
        input: &TargetInput<'_>,
    ) -> Result<bool> {
        let (identity, rows) = input.identity()?;
        self.check_input_action_profile(input)?;
        if !self.retain_intent(binding, terms, identity.clone(), rows)? {
            return Ok(false);
        }
        #[cfg(test)]
        tests::after_boundary("intent");
        operations
            .reserve(node, binding.clone())
            .map_err(owner_error)?;
        let reserved = operations.snapshot(binding.claim).map_err(owner_error)?;
        self.check_current(&reserved.reserved, binding, terms, &identity)?;
        ensure(
            operations.begin(node, binding.claim).map_err(owner_error)?
                == NativeBudgetReplayV1::New,
            "HEAD_TARGET_NODE_BEGIN_NOT_NEW",
        )?;
        #[cfg(test)]
        tests::after_boundary("node_begin");
        let begun = operations.snapshot(binding.claim).map_err(owner_error)?;
        let begun = begun
            .begun
            .as_ref()
            .ok_or("HEAD_TARGET_MISSING_NODE_BEGIN")?;
        ensure(begun.new_execution, "HEAD_TARGET_NODE_BEGIN_NOT_NEW")?;
        let anchor = self.check_current(&begun.contract, binding, terms, &identity)?;
        self.append(Event::Running {
            operation: binding.operation,
            anchor,
        })?;
        #[cfg(test)]
        tests::after_boundary("running");
        Ok(true)
    }
}
#[cfg(target_os = "linux")]
#[path = "hepta_head_target_owned.rs"]
mod owned;
#[cfg(target_os = "linux")]
pub use owned::retained_panel;
#[cfg(target_os = "linux")]
pub use owned::{
    ComputedOwnedAttempt, OwnedDispatch, OwnedTargetExecution, PendingOwnedAttempt,
    PersistedOwnedAttempt,
};

#[cfg(test)]
#[path = "hepta_head_target_fresh_tests.rs"]
mod tests;
