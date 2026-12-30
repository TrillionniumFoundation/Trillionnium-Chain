//! Bounded durable artifact acceptance by an explicitly configured local target.
//!
//! The containing directory and target configuration are trusted owner inputs.
//! This store records receipt of exact bytes, not their usefulness or provenance.
//! It performs no external action, funding, physical metering or payment. Its
//! append-only history is separate from chain state; whole-owner rollback needs
//! an independently retained checkpoint and is not prevented by this component.
use super::task_operation_v2::{NativeTaskOperationBindingV2, NativeTaskOperationStoreV2};
use super::{
    check_native_store_paths, encoded, require, NativeBudgetConfigV1, NativeBudgetErrorV1,
    NativeBudgetHashV1 as Hash, NativeBudgetReplayV1, NativeBudgetResultV1 as Result,
};
use borsh::{BorshDeserialize, BorshSerialize};
use rusqlite::{params, Connection, OptionalExtension, TransactionBehavior};
use sha2::{Digest, Sha256};
use std::{collections::BTreeMap, path::Path, time::Duration};

pub const NAMESPACE: &str = "pon-native-task-artifact-target-v1";
pub const MAX_ARTIFACT_BYTES: usize = 96 * 1024;
const MAX_RECORD_BYTES: usize = MAX_ARTIFACT_BYTES + 1024;
const APPLICATION_ID: i64 = 0x504e_4131;
const META_SQL: &str = "CREATE TABLE task_artifact_meta_v1(singleton INTEGER PRIMARY KEY CHECK(singleton=1),configuration BLOB NOT NULL,sequence INTEGER NOT NULL,root BLOB NOT NULL CHECK(length(root)=32)) STRICT";
const RECORD_SQL: &str = "CREATE TABLE task_artifact_records_v1(sequence INTEGER PRIMARY KEY,payload BLOB NOT NULL CHECK(length(payload) BETWEEN 1 AND 99328),root BLOB NOT NULL CHECK(length(root)=32)) STRICT";

/// Host-selected target identity in the same network as the original Task journal.
#[derive(Clone, Debug, Eq, PartialEq, BorshSerialize, BorshDeserialize)]
pub struct NativeTaskArtifactTargetConfigV1 {
    pub journal: NativeBudgetConfigV1,
    pub target: Hash,
    pub max_artifacts: u32,
}

#[derive(Clone, Debug, Eq, PartialEq, BorshSerialize, BorshDeserialize)]
struct Record {
    binding: NativeTaskOperationBindingV2,
    artifact: Vec<u8>,
}

/// A checked historical receipt from this target's original store. There is no
/// public deserializer or constructor. It is data, never current-use authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeTaskArtifactReceiptV1 {
    configuration: NativeTaskArtifactTargetConfigV1,
    record: Record,
    receipt: Hash,
}
impl NativeTaskArtifactReceiptV1 {
    pub fn binding(&self) -> &NativeTaskOperationBindingV2 {
        &self.record.binding
    }
    pub fn artifact(&self) -> &[u8] {
        &self.record.artifact
    }
    pub fn target(&self) -> Hash {
        self.configuration.target
    }
    pub fn output(&self) -> Hash {
        digest(b"output", &[&self.record.artifact])
    }
    pub fn receipt(&self) -> Hash {
        self.receipt
    }
}

fn digest(domain: &[u8], parts: &[&[u8]]) -> Hash {
    let mut h = Sha256::new();
    h.update(NAMESPACE.as_bytes());
    h.update((domain.len() as u64).to_le_bytes());
    h.update(domain);
    for part in parts {
        h.update((part.len() as u64).to_le_bytes());
        h.update(part);
    }
    h.finalize().into()
}

fn validate_configuration(cfg: &NativeTaskArtifactTargetConfigV1) -> Result<()> {
    require(
        (1..=65_536).contains(&cfg.journal.max_records)
            && (1..=128).contains(&cfg.max_artifacts)
            && ![
                cfg.target,
                cfg.journal.network,
                cfg.journal.parameters,
                cfg.journal.genesis,
            ]
            .contains(&[0; 32]),
        "TASK_ARTIFACT_CONFIGURATION_V1",
    )
}

fn checked_receipt(
    cfg: &NativeTaskArtifactTargetConfigV1,
    record: Record,
) -> Result<NativeTaskArtifactReceiptV1> {
    record.binding.validate()?;
    require(
        !record.artifact.is_empty() && record.artifact.len() <= MAX_ARTIFACT_BYTES,
        "TASK_ARTIFACT_BYTES_V1",
    )?;
    let receipt = digest(b"receipt", &[&encoded(cfg)?, &encoded(&record)?]);
    Ok(NativeTaskArtifactReceiptV1 {
        configuration: cfg.clone(),
        record,
        receipt,
    })
}

fn require_persistence(connection: &Connection) -> Result<()> {
    let mode: String = connection.pragma_query_value(None, "journal_mode", |r| r.get(0))?;
    let synchronous: i64 = connection.pragma_query_value(None, "synchronous", |r| r.get(0))?;
    require(
        mode == "wal" && synchronous == 2,
        "TASK_ARTIFACT_DURABILITY_V1",
    )
}

fn load(
    connection: &Connection,
    cfg: &NativeTaskArtifactTargetConfigV1,
) -> Result<(BTreeMap<Hash, NativeTaskArtifactReceiptV1>, u64, Hash)> {
    let app: i64 = connection.pragma_query_value(None, "application_id", |r| r.get(0))?;
    let version: i64 = connection.pragma_query_value(None, "user_version", |r| r.get(0))?;
    require(
        app == APPLICATION_ID && version == 1,
        "TASK_ARTIFACT_STORE_V1",
    )?;
    for (name, expected) in [
        ("task_artifact_meta_v1", META_SQL),
        ("task_artifact_records_v1", RECORD_SQL),
    ] {
        let actual: Option<String> = connection
            .query_row(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?1",
                [name],
                |r| r.get(0),
            )
            .optional()?;
        require(
            actual.as_deref() == Some(expected),
            "TASK_ARTIFACT_SCHEMA_V1",
        )?;
    }
    let objects: u64 = connection.query_row(
        "SELECT count(*) FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'",
        [],
        |r| r.get(0),
    )?;
    require(objects == 2, "TASK_ARTIFACT_SCHEMA_V1")?;
    let metadata_rows: u64 = connection.query_row(
        "SELECT count(*) FROM (SELECT singleton FROM task_artifact_meta_v1 LIMIT 2)",
        [],
        |r| r.get(0),
    )?;
    require(metadata_rows == 1, "TASK_ARTIFACT_META_V1")?;
    let (configuration, count, head): (Option<Vec<u8>>, u64, Vec<u8>) = connection.query_row("SELECT CASE WHEN length(configuration)<=1024 THEN configuration ELSE NULL END,sequence,root FROM task_artifact_meta_v1 WHERE singleton=1", [], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))?;
    require(
        configuration == Some(encoded(cfg)?),
        "TASK_ARTIFACT_CONFIGURATION_V1",
    )?;
    require(
        count <= u64::from(cfg.max_artifacts),
        "TASK_ARTIFACT_CAPACITY_V1",
    )?;
    let mut entries = BTreeMap::new();
    let mut tasks = std::collections::BTreeSet::new();
    let mut operations = std::collections::BTreeSet::new();
    let mut sequence = 0_u64;
    let mut root = [0; 32];
    let mut query = connection.prepare("SELECT sequence,CASE WHEN length(payload)<=?1 THEN payload ELSE NULL END,root FROM task_artifact_records_v1 ORDER BY sequence LIMIT ?2")?;
    let mut rows = query.query(params![MAX_RECORD_BYTES, cfg.max_artifacts + 1])?;
    while let Some(row) = rows.next()? {
        sequence += 1;
        require(
            sequence <= count && row.get::<_, u64>(0)? == sequence,
            "TASK_ARTIFACT_SEQUENCE_V1",
        )?;
        let payload: Vec<u8> = row
            .get::<_, Option<Vec<u8>>>(1)?
            .ok_or(NativeBudgetErrorV1::Invalid("TASK_ARTIFACT_BYTES_V1"))?;
        root = digest(b"entry", &[&root, &sequence.to_le_bytes(), &payload]);
        require(row.get::<_, Vec<u8>>(2)? == root, "TASK_ARTIFACT_ROOT_V1")?;
        // Inspect the length before any artifact allocation. The outer SQL
        // bound alone must not let an untrusted Vec length drive allocation.
        let mut remaining = payload.as_slice();
        let binding = NativeTaskOperationBindingV2::deserialize(&mut remaining)?;
        let length = u32::deserialize(&mut remaining)? as usize;
        require(
            (1..=MAX_ARTIFACT_BYTES).contains(&length) && remaining.len() == length,
            "TASK_ARTIFACT_BYTES_V1",
        )?;
        let record = Record {
            binding,
            artifact: remaining.to_vec(),
        };
        require(encoded(&record)? == payload, "TASK_ARTIFACT_ENCODING_V1")?;
        let receipt = checked_receipt(cfg, record)?;
        let binding = receipt.binding();
        require(
            tasks.insert(binding.task) && operations.insert(binding.operation),
            "TASK_ARTIFACT_REBIND_V1",
        )?;
        require(
            entries.insert(binding.claim, receipt).is_none(),
            "TASK_ARTIFACT_REBIND_V1",
        )?;
    }
    require(sequence == count && head == root, "TASK_ARTIFACT_HEAD_V1")?;
    Ok((entries, sequence, root))
}

/// Concrete local target: FULL-synchronous SQLite WAL, exact byte readback and
/// a bounded append history. Opening never changes another namespace or schema.
pub struct NativeTaskArtifactTargetV1 {
    connection: Connection,
    configuration: NativeTaskArtifactTargetConfigV1,
}
impl NativeTaskArtifactTargetV1 {
    pub fn open(path: &Path, configuration: NativeTaskArtifactTargetConfigV1) -> Result<Self> {
        validate_configuration(&configuration)?;
        require(
            !path.as_os_str().is_empty()
                && path.as_os_str() != ":memory:"
                && !path.as_os_str().to_string_lossy().starts_with("file:"),
            "TASK_ARTIFACT_FILE_V1",
        )?;
        check_native_store_paths(path, "TASK_ARTIFACT_FILE_V1")?;
        if let Some(parent) = path.parent().filter(|p| !p.as_os_str().is_empty()) {
            std::fs::create_dir_all(parent)?;
        }
        let mut connection = Connection::open(path)?;
        let metadata = std::fs::symlink_metadata(path)?;
        require(
            metadata.is_file() && !metadata.file_type().is_symlink(),
            "TASK_ARTIFACT_FILE_V1",
        )?;
        let actual: String = connection.query_row(
            "SELECT file FROM pragma_database_list WHERE name='main'",
            [],
            |r| r.get(0),
        )?;
        require(
            !actual.is_empty() && Path::new(&actual).canonicalize()? == path.canonicalize()?,
            "TASK_ARTIFACT_FILE_V1",
        )?;
        connection.busy_timeout(Duration::from_secs(5))?;
        connection.pragma_update(None, "trusted_schema", false)?;
        connection.pragma_update(None, "synchronous", "FULL")?;
        let tx = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let app: i64 = tx.pragma_query_value(None, "application_id", |r| r.get(0))?;
        let version: i64 = tx.pragma_query_value(None, "user_version", |r| r.get(0))?;
        if app == 0 && version == 0 {
            let count: u64 = tx.query_row(
                "SELECT count(*) FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'",
                [],
                |r| r.get(0),
            )?;
            require(count == 0, "TASK_ARTIFACT_STORE_V1")?;
            tx.execute_batch(META_SQL)?;
            tx.execute_batch(RECORD_SQL)?;
            require(
                tx.execute(
                    "INSERT INTO task_artifact_meta_v1 VALUES(1,?1,0,?2)",
                    params![encoded(&configuration)?, [0_u8; 32].as_slice()],
                )? == 1,
                "TASK_ARTIFACT_WRITE_V1",
            )?;
            tx.pragma_update(None, "application_id", APPLICATION_ID)?;
            tx.pragma_update(None, "user_version", 1)?;
        }
        load(&tx, &configuration)?;
        tx.commit()?;
        connection.pragma_update(None, "journal_mode", "WAL")?;
        require_persistence(&connection)?;
        Ok(Self {
            connection,
            configuration,
        })
    }

    pub fn configuration(&self) -> &NativeTaskArtifactTargetConfigV1 {
        &self.configuration
    }

    /// Historical readback does not invoke a permission callback or dispatch an
    /// effect. Absence is not proof that another target or lost owner did nothing.
    pub fn query(&self, claim: Hash) -> Result<Option<NativeTaskArtifactReceiptV1>> {
        require_persistence(&self.connection)?;
        let tx = self.connection.unchecked_transaction()?;
        let (mut entries, _, _) = load(&tx, &self.configuration)?;
        let found = entries.remove(&claim);
        tx.commit()?;
        Ok(found)
    }

    /// Accept exact artifact bytes once. A new insert requires the host's current
    /// target/source/resource guard both before and after the transaction's write.
    /// The guard is a trusted host integration boundary, not remote authority.
    /// A replay returns checked historical data and does not reacquire permission.
    /// Any error after commit is indeterminate; query this original target before
    /// retrying. No receipt from another owner or arbitrary digest is accepted.
    pub fn accept(
        &mut self,
        binding: NativeTaskOperationBindingV2,
        artifact: &[u8],
        mut check_current: impl FnMut() -> bool,
    ) -> Result<NativeTaskArtifactReceiptV1> {
        require_persistence(&self.connection)?;
        require(
            !artifact.is_empty() && artifact.len() <= MAX_ARTIFACT_BYTES,
            "TASK_ARTIFACT_BYTES_V1",
        )?;
        let expected = checked_receipt(
            &self.configuration,
            Record {
                binding,
                artifact: artifact.to_vec(),
            },
        )?;
        let tx = self
            .connection
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let (before, count, previous) = load(&tx, &self.configuration)?;
        if let Some(prior) = before.get(&expected.binding().claim) {
            require(prior == &expected, "TASK_ARTIFACT_REPLAY_V1")?;
            tx.commit()?;
            return Ok(expected);
        }
        require(
            count < u64::from(self.configuration.max_artifacts),
            "TASK_ARTIFACT_CAPACITY_V1",
        )?;
        require(
            before.values().all(|r| {
                r.binding().task != expected.binding().task
                    && r.binding().operation != expected.binding().operation
            }),
            "TASK_ARTIFACT_REBIND_V1",
        )?;
        require(check_current(), "TASK_ARTIFACT_CURRENT_V1")?;
        // The callback can touch other owners, so re-audit this exact target
        // before mutation even though its Immediate transaction excludes writers.
        require(
            load(&tx, &self.configuration)? == (before.clone(), count, previous),
            "TASK_ARTIFACT_CHANGED_V1",
        )?;
        let payload = encoded(&expected.record)?;
        let sequence = count + 1;
        let root = digest(b"entry", &[&previous, &sequence.to_le_bytes(), &payload]);
        require(
            tx.execute(
                "INSERT INTO task_artifact_records_v1 VALUES(?1,?2,?3)",
                params![sequence, payload, root.as_slice()],
            )? == 1,
            "TASK_ARTIFACT_WRITE_V1",
        )?;
        require(tx.execute("UPDATE task_artifact_meta_v1 SET sequence=?1,root=?2 WHERE singleton=1 AND sequence=?3 AND root=?4", params![sequence, root.as_slice(), count, previous.as_slice()])? == 1, "TASK_ARTIFACT_WRITE_V1")?;
        let mut after = before;
        after.insert(expected.binding().claim, expected.clone());
        require(check_current(), "TASK_ARTIFACT_CURRENT_V1")?;
        require(
            load(&tx, &self.configuration)? == (after, sequence, root),
            "TASK_ARTIFACT_READBACK_V1",
        )?;
        require_persistence(&tx)?;
        #[cfg(all(test, unix))]
        tests::crash_cut("before-commit");
        tx.commit()?;
        #[cfg(all(test, unix))]
        tests::crash_cut("after-commit");
        require(
            self.query(expected.binding().claim)?.as_ref() == Some(&expected),
            "TASK_ARTIFACT_POST_COMMIT_V1",
        )?;
        Ok(expected)
    }

    /// Reconcile an already accepted artifact into the original Task journal.
    /// Reads this original target again; the caller supplies no receipt hash.
    /// Costs must already be retained by their owner. This does not validate
    /// physical costs, submit a provider transaction or move funds.
    pub fn complete_received(
        &self,
        journal: &mut NativeTaskOperationStoreV2,
        claim: Hash,
    ) -> Result<NativeBudgetReplayV1> {
        require(
            journal.checkpoint()?.configuration == self.configuration.journal,
            "TASK_ARTIFACT_JOURNAL_V1",
        )?;
        let received = self
            .query(claim)?
            .ok_or(NativeBudgetErrorV1::Invalid("TASK_ARTIFACT_ABSENT_V1"))?;
        let snapshot = journal.snapshot(claim)?;
        require(
            snapshot.binding == *received.binding(),
            "TASK_ARTIFACT_JOURNAL_V1",
        )?;
        journal.complete(
            claim,
            received.binding().operation,
            received.output(),
            received.receipt(),
        )
    }
}

#[cfg(test)]
mod tests;
