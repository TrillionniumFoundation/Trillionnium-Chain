//! Test-only observer appended to a byte-identical complete original Worker.

#![allow(unexpected_cfgs)]

#[cfg(worker_decisions_hia)]
compile_error!("The original assigned observer must not select native Worker decisions");

#[test]
#[ignore = "requires explicit private input/output fixtures"]
fn observe_original_assigned() {
    let input = std::env::var_os("TRNM_HIA_ASSIGNED_ORIGINAL_INPUT").expect("input path");
    let output = std::env::var_os("TRNM_HIA_ASSIGNED_ORIGINAL_OUTPUT").expect("output path");
    let rows: Vec<(String, Option<String>, String)> =
        serde_json::from_slice(&std::fs::read(input).expect("read input")).expect("typed fixtures");
    let mut observed = Vec::with_capacity(rows.len());
    for (index, (status, assigned_worker, worker)) in rows.into_iter().enumerate() {
        let record: crate::MessageIngressRecord = serde_json::from_value(serde_json::json!({
            "request_id": format!("hia-assigned-{index}"),
            "task_id": index as u64,
            "channel": "qualification",
            "user_id": "original",
            "session_id": "assigned",
            "text": "retained original decision",
            "idempotency_key": format!("hia-original-{index}"),
            "status": status,
            "created_at_unix_ms": 0,
            "assigned_worker": assigned_worker
        }))
        .expect("actual Worker record");
        observed.push(crate::assigned::assigned_skip_reason(&record, &worker));
    }
    let result = serde_json::to_vec(&observed).expect("serialize observations");
    use std::io::Write;
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output)
        .expect("fresh output file");
    file.write_all(&result)
        .expect("write original observations");
    file.sync_all().expect("flush original observations");
}
