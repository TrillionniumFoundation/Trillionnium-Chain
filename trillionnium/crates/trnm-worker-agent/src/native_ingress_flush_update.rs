//! Ordinary Worker marshalling for the selected native ingress mutation.
//! Snapshot loading, typed JSON saving and its existing digest/CAS stay with
//! their original owners. State policy and every replacement come from HIA.
use crate::{IngressSnapshot, LlmProvenanceRecord, MessageIngressRecord};
use anyhow::{anyhow, Result};
use trnm_worker_private_submission_v6::flush_boundary::{
    self as ingress_flush_update, UpdateError,
};

fn invalid() -> anyhow::Error {
    anyhow!("invalid native Worker ingress update output")
}

fn string(out: &mut Vec<u8>, value: &str) {
    out.extend_from_slice(&(value.len() as u64).to_le_bytes());
    out.extend_from_slice(value.as_bytes());
}

fn optional<T>(out: &mut Vec<u8>, value: Option<T>, write: impl FnOnce(&mut Vec<u8>, T)) {
    match value {
        None => out.push(0),
        Some(value) => {
            out.push(1);
            write(out, value);
        }
    }
}

fn record(out: &mut Vec<u8>, value: &MessageIngressRecord) {
    string(out, &value.request_id);
    out.extend_from_slice(&value.task_id.to_le_bytes());
    string(out, &value.channel);
    string(out, &value.user_id);
    string(out, &value.session_id);
    string(out, &value.text);
    string(out, &value.idempotency_key);
    string(out, &value.status);
    out.extend_from_slice(&value.created_at_unix_ms.to_le_bytes());
    optional(out, value.assigned_worker.as_deref(), string);
    optional(out, value.assigned_at_unix_ms, |out, value| {
        out.extend_from_slice(&value.to_le_bytes())
    });
    optional(out, value.model_output.as_deref(), string);
    optional(out, value.provider_request_id.as_deref(), string);
    optional(out, value.provenance_schema_version.as_deref(), string);
    optional(out, value.llm_provenance.as_ref(), |out, value| {
        optional(out, value.provider.as_deref(), string);
        optional(out, value.model.as_deref(), string);
        optional(out, value.adapter.as_deref(), string);
        optional(out, value.agent_protocol.as_deref(), string);
        optional(out, value.compliance_profile.as_deref(), string);
    });
    optional(out, value.result_hash.as_deref(), string);
    optional(out, value.verifier_status.as_deref(), string);
    optional(out, value.resolution_code.as_deref(), string);
    optional(out, value.commit_tx_hash.as_deref(), string);
    optional(out, value.reveal_tx_hash.as_deref(), string);
    optional(out, value.adapter_error.as_deref(), string);
    optional(out, value.reputation_delta, |out, value| {
        out.extend_from_slice(&value.to_le_bytes())
    });
}

fn request(
    ingress: &[MessageIngressRecord],
    task: u64,
    target: u64,
    commit: Option<&str>,
    reveal: Option<&str>,
    reason: &str,
) -> Vec<u8> {
    let mut wire = Vec::new();
    wire.extend_from_slice(b"WJINGE01");
    wire.extend_from_slice(&(ingress.len() as u64).to_le_bytes());
    for value in ingress {
        record(&mut wire, value);
    }
    let mut out = Vec::new();
    out.extend_from_slice(b"WJIGFU01");
    for value in [
        96,
        task,
        target,
        u64::from(commit.is_some()) | (u64::from(reveal.is_some()) << 1),
        commit.map_or(0, |value| value.len() as u64),
        reveal.map_or(0, |value| value.len() as u64),
        reason.len() as u64,
        wire.len() as u64,
        0,
        0,
        0,
    ] {
        out.extend_from_slice(&value.to_le_bytes());
    }
    out.extend_from_slice(commit.unwrap_or("").as_bytes());
    out.extend_from_slice(reveal.unwrap_or("").as_bytes());
    out.extend_from_slice(reason.as_bytes());
    out.extend_from_slice(&wire);
    out
}

struct Wire<'a> {
    bytes: &'a [u8],
    cursor: usize,
}

impl<'a> Wire<'a> {
    fn take(&mut self, count: usize) -> Result<&'a [u8]> {
        let end = self.cursor.checked_add(count).ok_or_else(invalid)?;
        let value = self.bytes.get(self.cursor..end).ok_or_else(invalid)?;
        self.cursor = end;
        Ok(value)
    }

    fn u64(&mut self) -> Result<u64> {
        Ok(u64::from_le_bytes(
            self.take(8)?.try_into().map_err(|_| invalid())?,
        ))
    }

    fn u128(&mut self) -> Result<u128> {
        Ok(u128::from_le_bytes(
            self.take(16)?.try_into().map_err(|_| invalid())?,
        ))
    }

    fn i32(&mut self) -> Result<i32> {
        Ok(i32::from_le_bytes(
            self.take(4)?.try_into().map_err(|_| invalid())?,
        ))
    }

    fn string(&mut self) -> Result<String> {
        let count = usize::try_from(self.u64()?).map_err(|_| invalid())?;
        Ok(std::str::from_utf8(self.take(count)?)
            .map_err(|_| invalid())?
            .to_owned())
    }

    fn option<T>(&mut self, read: impl FnOnce(&mut Self) -> Result<T>) -> Result<Option<T>> {
        match self.take(1)?[0] {
            0 => Ok(None),
            1 => Ok(Some(read(self)?)),
            _ => Err(invalid()),
        }
    }

    fn provenance(&mut self) -> Result<LlmProvenanceRecord> {
        Ok(LlmProvenanceRecord {
            provider: self.option(Self::string)?,
            model: self.option(Self::string)?,
            adapter: self.option(Self::string)?,
            agent_protocol: self.option(Self::string)?,
            compliance_profile: self.option(Self::string)?,
        })
    }

    fn record(&mut self) -> Result<MessageIngressRecord> {
        Ok(MessageIngressRecord {
            request_id: self.string()?,
            task_id: self.u64()?,
            channel: self.string()?,
            user_id: self.string()?,
            session_id: self.string()?,
            text: self.string()?,
            idempotency_key: self.string()?,
            status: self.string()?,
            created_at_unix_ms: self.u128()?,
            assigned_worker: self.option(Self::string)?,
            assigned_at_unix_ms: self.option(Self::u128)?,
            model_output: self.option(Self::string)?,
            provider_request_id: self.option(Self::string)?,
            provenance_schema_version: self.option(Self::string)?,
            llm_provenance: self.option(Self::provenance)?,
            result_hash: self.option(Self::string)?,
            verifier_status: self.option(Self::string)?,
            resolution_code: self.option(Self::string)?,
            commit_tx_hash: self.option(Self::string)?,
            reveal_tx_hash: self.option(Self::string)?,
            adapter_error: self.option(Self::string)?,
            reputation_delta: self.option(Self::i32)?,
        })
    }
}

fn records(bytes: &[u8], expected: usize) -> Result<Vec<MessageIngressRecord>> {
    let mut wire = Wire { bytes, cursor: 0 };
    if wire.take(8)? != b"WJINGE01" || wire.u64()? != expected as u64 || expected > 100_000 {
        return Err(invalid());
    }
    let mut result = Vec::with_capacity(expected);
    for _ in 0..expected {
        result.push(wire.record()?);
    }
    if wire.cursor != bytes.len() {
        return Err(invalid());
    }
    Ok(result)
}

pub(super) fn update(
    ingress: &mut IngressSnapshot,
    task: u64,
    ack_status: &str,
    commit: Option<&str>,
    reveal: Option<&str>,
    reason: &str,
) -> Result<bool> {
    let target = match ack_status {
        "accepted" => 3,
        "rejected" => 4,
        _ => 6,
    };
    let input = request(ingress, task, target, commit, reveal, reason);
    let output =
        ingress_flush_update::update(&input, ingress.len() as u64, target).map_err(|error| {
            match error {
                UpdateError::InvalidResponse => invalid(),
                // The original transition boundary maps its state error to an
                // anyhow message, with this exact Display and no nested source.
                UpdateError::State(display) => anyhow!(display),
            }
        })?;
    let Some(output) = output else {
        return Ok(false);
    };
    let replacement = records(&output, ingress.len())?;
    **ingress = replacement;
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{collections::HashSet, fs, os::unix::fs::PermissionsExt};
    use trnm_types::RequestStatus;
    fn row(task_id: u64, status: &str) -> MessageIngressRecord {
        MessageIngressRecord {
            request_id: "request\0链".into(),
            task_id,
            channel: "fixture".into(),
            user_id: "user".into(),
            session_id: "session".into(),
            text: "text\n\r\t\"\\链".into(),
            idempotency_key: "once".into(),
            status: status.into(),
            created_at_unix_ms: u128::MAX,
            assigned_worker: Some("worker".into()),
            assigned_at_unix_ms: Some(1_u128 << 127),
            model_output: Some("output\0".into()),
            provider_request_id: Some("provider".into()),
            provenance_schema_version: Some("v1".into()),
            llm_provenance: Some(LlmProvenanceRecord {
                provider: Some("p".into()),
                model: Some("m".into()),
                adapter: Some("a".into()),
                agent_protocol: Some("proto".into()),
                compliance_profile: Some("policy".into()),
            }),
            result_hash: Some("result".into()),
            verifier_status: Some("old-verifier".into()),
            resolution_code: Some("old-reason".into()),
            commit_tx_hash: Some("old-commit".into()),
            reveal_tx_hash: Some("old-reveal".into()),
            adapter_error: Some("old-error".into()),
            reputation_delta: Some(i32::MIN),
        }
    }
    fn snapshot(records: Vec<MessageIngressRecord>) -> IngressSnapshot {
        IngressSnapshot {
            records,
            digest: [0x53; 32],
        }
    }
    fn json(records: &[MessageIngressRecord]) -> Vec<u8> {
        serde_json::to_vec(records).unwrap()
    }
    fn changed(
        mut r: MessageIngressRecord,
        state: &str,
        status: &str,
        c: Option<&str>,
        v: Option<&str>,
        why: &str,
    ) -> MessageIngressRecord {
        r.status = state.into();
        r.verifier_status = Some(status.into());
        r.resolution_code = Some(why.into());
        r.commit_tx_hash = c.map(str::to_owned);
        r.reveal_tx_hash = v.map(str::to_owned);
        r
    }
    #[test]
    fn native_ingress_all_terminal_transitions_match_original_errors() {
        for (status, target) in [
            ("accepted", RequestStatus::RevealSubmitted),
            ("rejected", RequestStatus::Rejected),
            ("failed", RequestStatus::FailedSubmission),
            ("ordinary-other", RequestStatus::FailedSubmission),
        ] {
            for current in [
                "OPEN",
                "ASSIGNED",
                "COMMIT_QUEUED",
                "REVEAL_SUBMITTED",
                "REJECTED",
                "FAILED_ADAPTER",
                "FAILED_SUBMISSION",
                " \u{2000}commit-queued\u{202f} ",
                "unknown\0链",
            ] {
                let original = row(17, current);
                let mut ingress = snapshot(vec![original.clone()]);
                let expected = crate::transition_request_status(current, target);
                let actual = update(
                    &mut ingress,
                    17,
                    status,
                    Some("commit"),
                    Some("reveal"),
                    "why",
                );
                match expected {
                    Ok(state) => {
                        assert!(actual.unwrap());
                        let verifier = match status {
                            "accepted" => "accepted",
                            "rejected" => "rejected",
                            _ => "failed",
                        };
                        assert_eq!(
                            json(&ingress),
                            json(&[changed(
                                original,
                                &state,
                                verifier,
                                Some("commit"),
                                Some("reveal"),
                                "why"
                            )])
                        );
                    }
                    Err(error) => {
                        let actual = actual.unwrap_err();
                        assert_eq!(actual.to_string(), error.to_string());
                        assert!(error.downcast_ref::<String>().is_some());
                        assert_eq!(
                            actual.downcast_ref::<String>(),
                            error.downcast_ref::<String>()
                        );
                        assert_eq!(actual.chain().count(), error.chain().count());
                        assert_eq!(actual.chain().count(), 1);
                        assert_eq!(json(&ingress), json(&[original]));
                    }
                }
                assert_eq!(ingress.digest, [0x53; 32]);
            }
        }
    }

    #[test]
    fn native_ingress_preserves_all_fields_and_provenance_options() {
        for bits in 0_u32..32 {
            let mut original = row(u64::MAX, "COMMIT_QUEUED");
            let text =
                |bit: u32| (bits & (1_u32 << bit) != 0_u32).then(|| "nested\0\n链".to_owned());
            original.llm_provenance = Some(LlmProvenanceRecord {
                provider: text(0),
                model: text(1),
                adapter: text(2),
                agent_protocol: text(3),
                compliance_profile: text(4),
            });
            original.reputation_delta = Some(if bits & 1 == 0 { i32::MIN } else { i32::MAX });
            let unrelated = row(0, "unrelated-unknown-status");
            let mut ingress = snapshot(vec![unrelated.clone(), original.clone(), original.clone()]);
            assert!(update(
                &mut ingress,
                u64::MAX,
                "accepted",
                Some(""),
                None,
                "reason\0链"
            )
            .unwrap());
            let expected = changed(
                original,
                "REVEAL_SUBMITTED",
                "accepted",
                Some(""),
                None,
                "reason\0链",
            );
            assert_eq!(
                json(&ingress),
                json(&[unrelated, expected.clone(), expected])
            );
            assert_eq!(ingress.digest, [0x53; 32]);
        }
    }
    #[test]
    fn native_ingress_none_and_empty_fields_remain_distinct() {
        for present in [false, true] {
            let mut original = row(17, "COMMIT_QUEUED");
            original.assigned_worker = present.then(String::new);
            original.assigned_at_unix_ms = present.then_some(0);
            original.model_output = present.then(String::new);
            original.provider_request_id = present.then(String::new);
            original.provenance_schema_version = present.then(String::new);
            original.llm_provenance = None;
            original.result_hash = present.then(String::new);
            original.adapter_error = present.then(String::new);
            original.reputation_delta = present.then_some(0);
            let mut ingress = snapshot(vec![original.clone()]);
            let commit = present.then_some("");
            let reveal = (!present).then_some("");
            assert!(update(&mut ingress, 17, "rejected", commit, reveal, "").unwrap());
            assert_eq!(
                json(&ingress),
                json(&[changed(
                    original, "REJECTED", "rejected", commit, reveal, ""
                )])
            );
        }
    }
    #[test]
    fn native_ingress_no_match_leaves_snapshot_and_digest_unchanged() {
        for records in [Vec::new(), vec![row(u64::MAX, "unknown\0never-parse")]] {
            let expected = json(&records);
            let mut ingress = snapshot(records);
            assert!(!update(&mut ingress, 42, "accepted", None, Some(""), "why").unwrap());
            assert_eq!(json(&ingress), expected);
            assert_eq!(ingress.digest, [0x53; 32]);
        }
    }
    #[test]
    fn native_ingress_first_state_error_and_long_display_are_exact() {
        for current in [
            "OPEN".to_owned(),
            format!("\u{2000}{}\u{202f}", "链".repeat(100_000)),
        ] {
            let records = vec![
                row(17, "COMMIT_QUEUED"),
                row(18, "unrelated-bad"),
                row(17, &current),
                row(17, "later-unknown"),
            ];
            let expected_bytes = json(&records);
            let expected =
                crate::transition_request_status(&current, RequestStatus::RevealSubmitted)
                    .unwrap_err();
            let mut ingress = snapshot(records);
            let error = update(&mut ingress, 17, "accepted", Some(""), None, "why").unwrap_err();
            assert_eq!(error.to_string(), expected.to_string());
            assert!(expected.downcast_ref::<String>().is_some());
            assert_eq!(
                error.downcast_ref::<String>(),
                expected.downcast_ref::<String>()
            );
            assert_eq!(error.chain().count(), 1);
            assert_eq!(json(&ingress), expected_bytes);
            assert_eq!(ingress.digest, [0x53; 32]);
        }
    }

    #[test]
    fn native_ingress_flush_keeps_durable_ack_before_state_failure() {
        let directory = tempfile::tempdir_in("/tmp").unwrap();
        let root = directory.path();
        let adapter = root.join("adapter");
        fs::write(&adapter, b"#!/bin/sh\nprintf 'tx_hash=0xc0ffee01\\n'\n").unwrap();
        fs::set_permissions(&adapter, fs::Permissions::from_mode(0o700)).unwrap();
        let ingress_path = root.join("ingress.jsonl");
        let record = row(17, "OPEN");
        let mut original = serde_json::to_vec(&record).unwrap();
        original.push(b'\n');
        fs::write(&ingress_path, &original).unwrap();
        let submission = crate::SubmissionRecord {
            ts_unix_ms: 0,
            task_id: 17,
            worker: "worker".into(),
            nonce: None,
            commit_hash: "commit".into(),
            result_hash: "result".into(),
            salt_hex: "00".repeat(32),
            commit_cmd: String::new(),
            reveal_cmd: String::new(),
        };
        let ack = root.join("ack.jsonl");
        let event = root.join("event.jsonl");
        let progress = root.join("progress.jsonl");
        let mut acked = HashSet::new();
        let error = super::super::process_submission_record(
            &submission,
            &ingress_path,
            true,
            true,
            adapter.to_str().unwrap(),
            0,
            0,
            1000,
            &ack,
            &event,
            &progress,
            "ingress-native",
            || 7,
            &mut acked,
        )
        .unwrap_err();
        let expected =
            crate::transition_request_status("OPEN", RequestStatus::RevealSubmitted).unwrap_err();
        assert_eq!(error.to_string(), expected.to_string(), "{error:#}");
        assert_eq!(error.chain().count(), 1);
        let rows: Vec<serde_json::Value> = crate::worker_journal::read(&ack).unwrap();
        assert_eq!(rows.len(), 1);
        assert_eq!(rows[0]["status"], "accepted");
        assert_eq!(fs::read(&ingress_path).unwrap(), original);
        assert!(!event.exists());
        let rows: Vec<serde_json::Value> = crate::worker_journal::read(&progress).unwrap();
        assert_eq!(rows.len(), 1);
        assert_eq!(rows[0]["state"], "processing");
        assert!(acked.is_empty());
        assert!(crate::try_acquire_task_lock(&ack, 17).unwrap().is_some());
    }
}
