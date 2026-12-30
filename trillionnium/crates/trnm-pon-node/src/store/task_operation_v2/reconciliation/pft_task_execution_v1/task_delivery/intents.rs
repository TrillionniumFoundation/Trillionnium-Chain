//! Original-Node target selection precedes every target-side artifact effect.
use super::*;
use serde::{Deserialize, Serialize};
use trnm_service_settlement::native_budget::task_artifact_target_v1::NativeTaskArtifactTargetConfigV1;

const PREFIX: &str = "pon-native-pft-task-target-intent-v1:claim:";
const HEAD: &str = "pon-native-pft-task-target-intent-v1:head";
const LIMIT: usize = 128;
const MAX_BYTES: usize = 4096;
type Intents = BTreeMap<Hash, Vec<u8>>;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Intent {
    claim: Hash,
    task: Hash,
    binding: Hash,
    target: Hash,
    network: Hash,
    parameters: Hash,
    genesis: Hash,
    max_records: u32,
    max_artifacts: u32,
}

fn head(intents: &Intents) -> Option<Hash> {
    if intents.is_empty() {
        return None;
    }
    let mut bytes = Vec::new();
    for (claim, raw) in intents {
        bytes.extend_from_slice(claim);
        bytes.extend_from_slice(&(raw.len() as u32).to_le_bytes());
        bytes.extend_from_slice(raw);
    }
    Some(hash(b"pon-native-pft-task-target-intent-set-v1", &[&bytes]))
}

impl Node {
    fn pft_target_intents_v1(&self, pins: &BTreeMap<Hash, Pin>) -> Result<Intents> {
        let mut query = self.db.prepare("SELECT typeof(key),length(CAST(key AS BLOB)),substr(CAST(key AS BLOB),1,?1),typeof(value),length(value),substr(value,1,?2) FROM metadata WHERE CAST(key AS TEXT) GLOB 'pon-native-pft-task-target-intent-v1:*' ORDER BY key LIMIT ?3")?;
        let rows = query
            .query_map(params![PREFIX.len() + 65, MAX_BYTES + 1, LIMIT + 2], |r| {
                Ok((
                    r.get::<_, String>(0)?,
                    r.get::<_, usize>(1)?,
                    r.get::<_, Vec<u8>>(2)?,
                    r.get::<_, String>(3)?,
                    r.get::<_, usize>(4)?,
                    r.get::<_, Vec<u8>>(5)?,
                ))
            })?
            .collect::<std::result::Result<Vec<_>, _>>()?;
        ensure(rows.len() <= LIMIT + 1, "PFT_TARGET_INTENT_CAPACITY")?;
        let mut entries = Intents::new();
        let mut retained_head = None;
        for (key_type, key_len, key, value_type, value_len, raw) in rows {
            ensure(
                key_type == "text"
                    && key_len <= PREFIX.len() + 64
                    && key.len() == key_len
                    && key.is_ascii(),
                "PFT_TARGET_INTENT_KEY",
            )?;
            let key = String::from_utf8(key).map_err(|_| "PFT_TARGET_INTENT_KEY")?;
            ensure(
                value_type == "blob" && value_len <= MAX_BYTES && raw.len() == value_len,
                "PFT_TARGET_INTENT_BYTES",
            )?;
            if key == HEAD {
                retained_head = Some(
                    raw.as_slice()
                        .try_into()
                        .map_err(|_| "PFT_TARGET_INTENT_HEAD")?,
                );
                continue;
            }
            let intent: Intent = serde_json::from_slice(&raw)?;
            ensure(
                canonical(&serde_json::to_value(&intent)?)? == raw,
                "PFT_TARGET_INTENT_ENCODING",
            )?;
            let pin = pins.get(&intent.task).ok_or("PFT_TARGET_INTENT_BINDING")?;
            let binding = pin.binding()?.ok_or("PFT_TARGET_INTENT_BINDING")?;
            ensure(
                pin.version == 2
                    && pin.started_at.is_some()
                    && binding.claim == intent.claim
                    && binding.id().map_err(budget_error)? == intent.binding
                    && intent.target != [0; 32]
                    && intent.network == self.settings.network()
                    && intent.parameters == self.settings.parameters()
                    && intent.genesis == self.settings.genesis()
                    && (1..=65_536).contains(&intent.max_records)
                    && (1..=128).contains(&intent.max_artifacts),
                "PFT_TARGET_INTENT_BINDING",
            )?;
            ensure(
                key == format!("{PREFIX}{}", hex::encode(intent.claim))
                    && entries.insert(intent.claim, raw).is_none(),
                "PFT_TARGET_INTENT_KEY",
            )?;
        }
        ensure(retained_head == head(&entries), "PFT_TARGET_INTENT_HEAD")?;
        Ok(entries)
    }

    pub(in crate::store::task_operation_v2) fn validate_native_pft_target_intents_v1(
        &self,
        pins: &BTreeMap<Hash, Pin>,
    ) -> Result<()> {
        let intents = self
            .pft_target_intents_v1(pins)
            .map_err(Error::local_integrity)?;
        self.check_pft_result_target_links_v2(&intents, head(&intents))
            .map_err(Error::local_integrity)
    }

    pub(super) fn pin_pft_task_target_v1(
        &self,
        journal: &NativeTaskOperationStoreV2,
        source: &PftTaskSource,
        target: &NativeTaskArtifactTargetConfigV1,
    ) -> Result<Vec<u8>> {
        let binding = &source.snapshot.binding;
        let intent = Intent {
            claim: binding.claim,
            task: binding.task,
            binding: binding.id().map_err(budget_error)?,
            target: target.target,
            network: target.journal.network,
            parameters: target.journal.parameters,
            genesis: target.journal.genesis,
            max_records: target.journal.max_records,
            max_artifacts: target.max_artifacts,
        };
        let raw = canonical(&serde_json::to_value(intent)?)?;
        ensure(raw.len() <= MAX_BYTES, "PFT_TARGET_INTENT_BYTES")?;
        self.atomic(|| {
            self.check_pft_result_write_fence_v1(journal, &source.fence)?;
            let before = self.pft_target_intents_v1(&source.fence.pins)?;
            self.check_pft_result_target_links_v2(&before, head(&before))?;
            if let Some(prior) = before.get(&binding.claim) {
                return ensure(prior == &raw, "PFT_TARGET_INTENT_REBOUND");
            }
            ensure(before.len() < LIMIT, "PFT_TARGET_INTENT_CAPACITY")?;
            let mut after = before.clone();
            after.insert(binding.claim, raw.clone());
            let next = head(&after).ok_or("PFT_TARGET_INTENT_HEAD")?;
            ensure(
                self.db.execute(
                    "INSERT INTO metadata(key,value) VALUES(?1,?2)",
                    params![format!("{PREFIX}{}", hex::encode(binding.claim)), &raw],
                )? == 1,
                "PFT_TARGET_INTENT_WRITE",
            )?;
            let changed = if let Some(old) = head(&before) {
                self.db.execute(
                    "UPDATE metadata SET value=?1 WHERE key=?2 AND value=?3",
                    params![next.as_slice(), HEAD, old.as_slice()],
                )?
            } else {
                self.db.execute(
                    "INSERT INTO metadata(key,value) VALUES(?1,?2)",
                    params![HEAD, next.as_slice()],
                )?
            };
            self.bind_pft_result_target_head_v2(binding.claim, head(&before), next)?;
            self.check_pft_result_target_links_v2(&after, Some(next))?;
            ensure(
                changed == 1 && self.pft_target_intents_v1(&source.fence.pins)? == after,
                "PFT_TARGET_INTENT_WRITE",
            )
        })?;
        Ok(raw)
    }

    pub(super) fn check_pft_task_target_v1(
        &self,
        source: &PftTaskSource,
        raw: &[u8],
    ) -> Result<()> {
        self.validate_native_pft_target_intents_v1(&source.fence.pins)?;
        ensure(
            self.pft_target_intents_v1(&source.fence.pins)?
                .get(&source.snapshot.binding.claim)
                .map(Vec::as_slice)
                == Some(raw),
            "PFT_TARGET_INTENT_CHANGED",
        )
    }
}
