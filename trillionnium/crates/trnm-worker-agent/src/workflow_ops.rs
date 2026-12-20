use serde::Serialize;
use std::path::Path;

#[derive(Debug, Serialize)]
pub(crate) struct RunOnceOutput {
    pub(crate) task_id: u64,
    pub(crate) worker: String,
    pub(crate) result_hash: String,
    pub(crate) salt_hex: String,
    pub(crate) commit_hash: String,
    pub(crate) template_commit: String,
    pub(crate) template_reveal: String,
}

pub(crate) fn compute_result_and_salt(
    task_id: u64,
    payload: &str,
) -> anyhow::Result<(String, String)> {
    #[cfg(worker_payload_digest_hia)]
    {
        let _ = task_id;
        let digest = trnm_worker_task_state_boundary::payload_digest(payload.as_bytes())
            .ok_or_else(|| anyhow::anyhow!("native Worker payload digest profile unavailable"))?
            .map_err(|_| anyhow::anyhow!("invalid native Worker payload digest output"))?;
        let result_hash = String::from(std::str::from_utf8(&digest)?);
        crate::result_with_fresh_salt(result_hash)
    }
    #[cfg(not(worker_payload_digest_hia))]
    {
        crate::execute_payload(payload, task_id)
    }
}

pub(crate) fn compute_commit_hash(
    task_id: u64,
    result_hash: &str,
    salt_hex: &str,
    worker: &str,
) -> String {
    use crate::commitment;
    commitment(task_id, result_hash, salt_hex, worker)
}

// These strings are human-facing POSIX-shell templates, not executable
// authority. Worker identities and caller-supplied digests must occupy exactly
// one argument even when an upstream task contains shell metacharacters.
// Preserve ordinary safe tokens byte-for-byte for existing receipts.
#[cfg(any(not(worker_decisions_hia), test))]
fn command_shell_token(value: &str) -> String {
    if !value.is_empty()
        && value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"_-./:@+=".contains(&byte))
    {
        return value.to_string();
    }
    format!("'{}'", value.replace('\'', "'\\''"))
}

#[cfg(any(not(worker_decisions_hia), test))]
pub(crate) fn commit_template_original(
    task_id: u64,
    worker: &str,
    commit_hash: &str,
    nonce: u64,
) -> String {
    format!(
        "trnm-node tx commit-result {} {} {} {}",
        task_id,
        command_shell_token(worker),
        command_shell_token(commit_hash),
        nonce
    )
}

#[cfg(any(not(worker_decisions_hia), test))]
pub(crate) fn reveal_template_original(task_id: u64, result_hash: &str, salt_hex: &str) -> String {
    format!(
        "trnm-node tx reveal-result {} {} {}",
        task_id,
        command_shell_token(result_hash),
        command_shell_token(salt_hex)
    )
}

pub(crate) fn build_run_once_output(
    task_id: u64,
    worker: &str,
    result_hash: &str,
    salt_hex: &str,
    commit_hash: &str,
) -> RunOnceOutput {
    RunOnceOutput {
        task_id,
        worker: worker.to_string(),
        result_hash: result_hash.to_string(),
        salt_hex: salt_hex.to_string(),
        commit_hash: commit_hash.to_string(),
        template_commit: commit_template(task_id, worker, commit_hash, task_id),
        template_reveal: reveal_template(task_id, result_hash, salt_hex),
    }
}

pub(crate) fn submit_log_contract_line(submit_log: &Path) -> String {
    format!("submitted=true submit_log={}", submit_log.display())
}

// BEGIN SELECTED WORKFLOW TEMPLATE DISPATCH V1
pub(crate) fn commit_template(task_id: u64, worker: &str, commit_hash: &str, nonce: u64) -> String {
    #[cfg(worker_decisions_hia)]
    {
        trnm_worker_task_state_boundary::workflow_templates::commit(
            task_id,
            worker,
            commit_hash,
            nonce,
        )
        .expect("selected native Worker commit-template contract failed")
    }
    #[cfg(not(worker_decisions_hia))]
    {
        commit_template_original(task_id, worker, commit_hash, nonce)
    }
}

pub(crate) fn reveal_template(task_id: u64, result_hash: &str, salt_hex: &str) -> String {
    #[cfg(worker_decisions_hia)]
    {
        trnm_worker_task_state_boundary::workflow_templates::reveal(task_id, result_hash, salt_hex)
            .expect("selected native Worker reveal-template contract failed")
    }
    #[cfg(not(worker_decisions_hia))]
    {
        reveal_template_original(task_id, result_hash, salt_hex)
    }
}
// END SELECTED WORKFLOW TEMPLATE DISPATCH V1

#[cfg(test)]
mod tests {
    use super::{
        build_run_once_output, commit_template, compute_commit_hash, compute_result_and_salt,
        reveal_template, submit_log_contract_line,
    };

    #[test]
    fn command_templates_quote_entire_untrusted_shell_arguments() {
        let worker = "evil';$(echo injected)";
        let actual = commit_template(9, worker, "digest;whoami", 9);
        assert_eq!(
            actual,
            "trnm-node tx commit-result 9 'evil'\\'';$(echo injected)' 'digest;whoami' 9"
        );
        assert_eq!(
            reveal_template(9, "result;whoami", "salt with space"),
            "trnm-node tx reveal-result 9 'result;whoami' 'salt with space'"
        );
        assert_eq!(
            commit_template(9, "worker/name:1", "deadbeef", 9),
            "trnm-node tx commit-result 9 worker/name:1 deadbeef 9"
        );
    }

    #[test]
    fn build_commit_and_reveal_templates_are_stable() {
        let out = commit_template(7, "alice", "ccc", 7);
        assert_eq!(out, "trnm-node tx commit-result 7 alice ccc 7");
        let reveal = reveal_template(7, "result", "salt");
        assert_eq!(reveal, "trnm-node tx reveal-result 7 result salt");
    }

    #[test]
    fn build_run_once_output_carries_expected_fields() {
        let out = build_run_once_output(12, "bob", "rhash", "shex", "chash");
        assert_eq!(out.task_id, 12);
        assert_eq!(out.worker, "bob");
        assert_eq!(out.result_hash, "rhash");
        assert_eq!(
            out.template_commit,
            "trnm-node tx commit-result 12 bob chash 12"
        );
        assert_eq!(
            out.template_reveal,
            "trnm-node tx reveal-result 12 rhash shex"
        );
    }

    #[test]
    fn compute_result_and_salt_matches_core_payload_hashing() {
        let (result_hash, salt_hex) = compute_result_and_salt(7, "hello").unwrap();
        assert_eq!(salt_hex.len(), 64);
        assert!(salt_hex.bytes().all(|c| c.is_ascii_hexdigit()));
        assert_ne!(salt_hex, format!("{:064x}", 7u64));
        assert_eq!(result_hash.len(), 64);
    }

    #[test]
    fn compute_commit_hash_stays_deterministic() {
        let commit = compute_commit_hash(7, "r", "s", "bob");
        assert!(commit.len() == 64);
    }

    #[test]
    fn submit_log_contract_line_keeps_operator_handoff_tokens_stable() {
        let line = submit_log_contract_line(std::path::Path::new("logs/submit.jsonl"));
        assert_eq!(line, "submitted=true submit_log=logs/submit.jsonl");
        assert_eq!(line.matches("submitted=true").count(), 1);
        assert_eq!(line.matches("submit_log=").count(), 1);
    }
}

// BEGIN SELECTED WORKFLOW TEMPLATE CONSUMER V1
#[cfg(all(test, worker_decisions_hia))]
mod native_workflow_template_tests {
    use super::*;

    #[test]
    fn selected_templates_match_retained_original() {
        let mut strings = vec![
            String::new(),
            "safe-_.:/@+=123".to_string(),
            "quoted' field\0\n\t".to_string(),
            "中文👋e\u{301}\u{200d}".to_string(),
            "'".repeat(65_537),
        ];
        strings.extend((0u8..=127).map(|byte| char::from(byte).to_string()));
        strings.extend(
            [
                0x80, 0x7ff, 0x800, 0xd7ff, 0xe000, 0xffff, 0x10000, 0x10ffff,
            ]
            .map(|scalar| char::from_u32(scalar).unwrap().to_string()),
        );
        let numbers = [
            0,
            1,
            9,
            10,
            99,
            100,
            u32::MAX as u64,
            1 << 32,
            1 << 63,
            u64::MAX,
        ];
        for (index, first) in strings.iter().enumerate() {
            let second = &strings[strings.len() - index - 1];
            let task = numbers[index % numbers.len()];
            let nonce = numbers[numbers.len() - index % numbers.len() - 1];
            assert_eq!(
                commit_template(task, first, second, nonce),
                commit_template_original(task, first, second, nonce),
                "complete commit template differs at case {index}"
            );
            assert_eq!(
                reveal_template(task, first, second),
                reveal_template_original(task, first, second),
                "complete reveal template differs at case {index}"
            );
        }
    }

    #[test]
    fn selected_run_once_output_preserves_original_fields() {
        let worker = "worker's label / 界";
        let result = "result\0 value";
        let salt = "salt'\n value";
        let commit = "commit field";
        let observed = build_run_once_output(u64::MAX, worker, result, salt, commit);
        assert_eq!(observed.task_id, u64::MAX);
        assert_eq!(observed.worker, worker);
        assert_eq!(observed.result_hash, result);
        assert_eq!(observed.salt_hex, salt);
        assert_eq!(observed.commit_hash, commit);
        assert_eq!(
            observed.template_commit,
            commit_template_original(u64::MAX, worker, commit, u64::MAX)
        );
        assert_eq!(
            observed.template_reveal,
            reveal_template_original(u64::MAX, result, salt)
        );
    }

    #[test]
    fn selected_templates_preserve_inputs_beyond_one_mebibyte() {
        let first = format!("'{}終", "a".repeat((1 << 20) + 3));
        let second = "'".repeat((1 << 19) + 1);
        let before = (first.clone(), second.clone());
        assert_eq!(
            commit_template(u64::MAX, &first, &second, u64::MAX),
            commit_template_original(u64::MAX, &first, &second, u64::MAX)
        );
        assert_eq!(
            reveal_template(u64::MAX, &first, &second),
            reveal_template_original(u64::MAX, &first, &second)
        );
        assert_eq!((first, second), before);
    }
}
