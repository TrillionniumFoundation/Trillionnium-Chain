pub(crate) fn append_submission(
    submit_log: &Path,
    task_id: u64,
    worker: &str,
    commit_hash: &str,
    result_hash: &str,
    salt_hex: &str,
) -> Result<()> {
    let nonce = task_id;
    let commit_cmd = workflow_ops::commit_template(task_id, worker, commit_hash, nonce);
    let reveal_cmd = workflow_ops::reveal_template(task_id, result_hash, salt_hex);
    let rec = SubmissionRecord {
        ts_unix_ms: now_ms(),
        task_id,
        worker: worker.to_string(),
        nonce: Some(nonce),
        commit_hash: commit_hash.to_string(),
        result_hash: result_hash.to_string(),
        salt_hex: salt_hex.to_string(),
        commit_cmd,
        reveal_cmd,
    };
    let line = serde_json::to_string(&rec)?;
    commit_salt::append_private_manual_submission(submit_log, &line)
}
