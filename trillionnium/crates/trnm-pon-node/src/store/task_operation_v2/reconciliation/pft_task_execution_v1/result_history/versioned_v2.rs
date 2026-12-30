//! Separate storage for target-bound results; legacy result bytes stay unchanged.
use super::*;

pub(super) const PREFIX: &str = "pon-native-pft-task-result-history-v2:claim:";
pub(super) const HEAD: &str = "pon-native-pft-task-result-history-v2:head";
const WITNESS: &str = "pon-native-pft-task-result-history-v2:target-intents-head";

#[derive(Clone, PartialEq, Eq)]
pub(super) struct BoundResults {
    pub(super) results: RawResults,
    pub(super) witness: Option<Hash>,
}

fn check_roster(legacy: &RawResults, bound: &RawResults) -> Result<()> {
    ensure(
        legacy.len() + bound.len() <= RESULT_LIMIT,
        "PFT_RESULT_RECORD_LIMIT",
    )?;
    ensure(
        legacy.keys().all(|claim| !bound.contains_key(claim)),
        "PFT_RESULT_CROSS_VERSION_DUPLICATE",
    )
}

fn check_links(
    bound: &BoundResults,
    intents: &BTreeMap<Hash, Vec<u8>>,
    expected: Option<Hash>,
) -> Result<()> {
    ensure(
        intents.is_empty() == expected.is_none() && bound.witness == expected,
        "PFT_RESULT_TARGET_WITNESS",
    )?;
    ensure(
        intents
            .keys()
            .all(|claim| bound.results.contains_key(claim)),
        "PFT_RESULT_TARGET_RECORD",
    )
}

pub(super) fn head(results: &RawResults, witness: Option<Hash>) -> Option<Hash> {
    if results.is_empty() && witness.is_none() {
        return None;
    }
    let mut bytes = Vec::new();
    match witness {
        Some(value) => {
            bytes.push(1);
            bytes.extend_from_slice(&value);
        }
        None => bytes.push(0),
    }
    for (claim, raw) in results {
        bytes.extend_from_slice(claim);
        bytes.extend_from_slice(&(raw.len() as u32).to_le_bytes());
        bytes.extend_from_slice(raw);
    }
    Some(hash(
        b"pon-native-pft-task-result-history-set-v2",
        &[&bytes],
    ))
}

impl Node {
    pub(super) fn read_bound_pft_result_bytes_v2(&self) -> Result<BoundResults> {
        let mut query = self.db.prepare("SELECT typeof(key),length(CAST(key AS BLOB)),substr(CAST(key AS BLOB),1,?3),typeof(value),length(value),substr(value,1,?1) FROM metadata WHERE CAST(key AS TEXT) GLOB 'pon-native-pft-task-result-history-v2:*' ORDER BY key LIMIT ?2")?;
        let rows = query
            .query_map(
                params![
                    MAX_OBSERVATION_PREIMAGE_BYTES + 1,
                    RESULT_LIMIT + 3,
                    PREFIX.len() + 65
                ],
                |row| {
                    Ok((
                        row.get::<_, String>(0)?,
                        row.get::<_, usize>(1)?,
                        row.get::<_, Vec<u8>>(2)?,
                        row.get::<_, String>(3)?,
                        row.get::<_, usize>(4)?,
                        row.get::<_, Vec<u8>>(5)?,
                    ))
                },
            )?
            .collect::<std::result::Result<Vec<_>, _>>()?;
        ensure(rows.len() <= RESULT_LIMIT + 2, "PFT_RESULT_V2_RECORD_LIMIT")?;
        let mut results = RawResults::new();
        let mut retained_head = None;
        let mut witness = None;
        for (key_kind, key_length, key_raw, kind, length, raw) in rows {
            ensure(
                key_kind == "text"
                    && key_length <= PREFIX.len() + 64
                    && key_raw.len() == key_length
                    && key_raw.is_ascii(),
                "PFT_RESULT_V2_KEY",
            )?;
            let key = String::from_utf8(key_raw).map_err(|_| "PFT_RESULT_V2_KEY")?;
            ensure(
                kind == "blob" && length <= MAX_OBSERVATION_PREIMAGE_BYTES && raw.len() == length,
                "PFT_RESULT_V2_BYTES",
            )?;
            if key == HEAD {
                retained_head = Some(
                    raw.as_slice()
                        .try_into()
                        .map_err(|_| "PFT_RESULT_V2_HEAD")?,
                );
            } else if key == WITNESS {
                witness = Some(
                    raw.as_slice()
                        .try_into()
                        .map_err(|_| "PFT_RESULT_V2_WITNESS")?,
                );
            } else {
                let decoded = decode::decode(&raw)?;
                let claim = decoded.binding.claim;
                ensure(
                    key == format!("{PREFIX}{}", hex::encode(claim)),
                    "PFT_RESULT_V2_CLAIM",
                )?;
                ensure(
                    results.insert(claim, raw).is_none(),
                    "PFT_RESULT_V2_DUPLICATE",
                )?;
            }
        }
        ensure(
            results.len() <= RESULT_LIMIT && (!results.is_empty() || witness.is_none()),
            "PFT_RESULT_V2_RECORD_LIMIT",
        )?;
        ensure(
            retained_head == head(&results, witness),
            "PFT_RESULT_V2_HEAD",
        )?;
        Ok(BoundResults { results, witness })
    }

    pub(super) fn read_joint_pft_result_bytes_v2(&self) -> Result<RawResults> {
        let mut legacy = self.read_native_pft_result_bytes_v1()?;
        let bound = self.read_bound_pft_result_bytes_v2()?;
        check_roster(&legacy, &bound.results)?;
        legacy.extend(bound.results);
        Ok(legacy)
    }

    pub(in crate::store::task_operation_v2) fn check_pft_result_target_links_v2(
        &self,
        intents: &BTreeMap<Hash, Vec<u8>>,
        expected: Option<Hash>,
    ) -> Result<()> {
        let legacy = self.read_native_pft_result_bytes_v1()?;
        let bound = self.read_bound_pft_result_bytes_v2()?;
        check_roster(&legacy, &bound.results)?;
        check_links(&bound, intents, expected)
    }

    pub(in crate::store::task_operation_v2) fn bind_pft_result_target_head_v2(
        &self,
        claim: Hash,
        previous: Option<Hash>,
        next: Hash,
    ) -> Result<()> {
        ensure(
            !self.db.is_autocommit(),
            "PFT_RESULT_WRITE_TRANSACTION_REQUIRED",
        )?;
        let before = self.read_bound_pft_result_bytes_v2()?;
        ensure(
            before.results.contains_key(&claim) && before.witness == previous,
            "PFT_RESULT_TARGET_RECORD",
        )?;
        let old_head = head(&before.results, before.witness).ok_or("PFT_RESULT_V2_HEAD")?;
        let next_head = head(&before.results, Some(next)).ok_or("PFT_RESULT_V2_HEAD")?;
        let witness_changed = if let Some(old) = previous {
            self.db.execute(
                "UPDATE metadata SET value=?1 WHERE key=?2 AND value=?3",
                params![next.as_slice(), WITNESS, old.as_slice()],
            )?
        } else {
            self.db.execute(
                "INSERT INTO metadata(key,value) VALUES(?1,?2)",
                params![WITNESS, next.as_slice()],
            )?
        };
        let head_changed = self.db.execute(
            "UPDATE metadata SET value=?1 WHERE key=?2 AND value=?3",
            params![next_head.as_slice(), HEAD, old_head.as_slice()],
        )?;
        let after = self.read_bound_pft_result_bytes_v2()?;
        ensure(
            witness_changed == 1
                && head_changed == 1
                && after.results == before.results
                && after.witness == Some(next),
            "PFT_RESULT_TARGET_WRITE",
        )
    }

    pub(super) fn joint_pft_result_view_head_v2(&self) -> Result<Option<Hash>> {
        let legacy = result_head(&self.read_native_pft_result_bytes_v1()?);
        let bound = self.read_bound_pft_result_bytes_v2()?;
        let Some(current) = head(&bound.results, bound.witness) else {
            return Ok(legacy);
        };
        let mut bytes = Vec::with_capacity(65);
        match legacy {
            Some(value) => {
                bytes.push(1);
                bytes.extend_from_slice(&value);
            }
            None => bytes.push(0),
        }
        bytes.extend_from_slice(&current);
        Ok(Some(hash(
            b"pon-native-pft-task-result-history-view-v2",
            &[&bytes],
        )))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rows(start: u8, count: u8) -> RawResults {
        (start..start + count)
            .map(|value| ([value; 32], vec![value]))
            .collect()
    }

    #[test]
    fn joint_capacity_and_identity_are_shared_across_versions() {
        let legacy = rows(0, 64);
        let bound = rows(64, 64);
        assert!(check_roster(&legacy, &bound).is_ok());
        assert!(check_roster(&legacy, &rows(64, 65)).is_err());
        assert!(check_roster(&rows(1, 1), &rows(1, 1)).is_err());
        assert!(check_roster(&RawResults::new(), &rows(0, 128)).is_ok());
    }

    #[test]
    fn target_links_accept_pending_then_consistent_bound_state() {
        let mut bound = BoundResults {
            results: rows(1, 2),
            witness: None,
        };
        assert!(check_links(&bound, &RawResults::new(), None).is_ok());
        bound.witness = Some([7; 32]);
        assert!(check_links(&bound, &rows(1, 1), Some([7; 32])).is_ok());
        assert!(check_links(&bound, &rows(1, 2), Some([7; 32])).is_ok());
    }

    #[test]
    fn incomplete_or_inconsistent_target_snapshots_are_rejected() {
        let bound = BoundResults {
            results: rows(1, 1),
            witness: Some([7; 32]),
        };
        assert!(check_links(&bound, &RawResults::new(), None).is_err());
        assert!(check_links(&bound, &rows(1, 1), Some([8; 32])).is_err());
        assert!(check_links(&bound, &rows(2, 1), Some([7; 32])).is_err());
        assert!(check_links(
            &BoundResults {
                results: rows(1, 1),
                witness: None
            },
            &rows(1, 1),
            Some([7; 32])
        )
        .is_err());
        assert!(check_links(
            &BoundResults {
                results: RawResults::new(),
                witness: Some([7; 32])
            },
            &rows(1, 1),
            Some([7; 32])
        )
        .is_err());
        assert!(check_links(&bound, &RawResults::new(), Some([7; 32])).is_err());
    }

    #[test]
    fn target_binding_uses_a_separate_head_from_legacy_history() {
        let raw = rows(1, 2);
        let original = result_head(&raw);
        assert_ne!(original, head(&raw, None));
        assert_ne!(head(&raw, None), head(&raw, Some([7; 32])));
        assert_ne!(head(&raw, Some([7; 32])), head(&raw, Some([8; 32])));
        assert_eq!(original, result_head(&raw));
        assert_eq!(head(&RawResults::new(), None), None);
    }
}
