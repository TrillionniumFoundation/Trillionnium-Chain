//! Qualification-only observation of the exact unchanged original derived type.
use serde::{Deserialize, Serialize};
include_original_AckRecord!();

#[no_mangle]
pub unsafe extern "C" fn trnm_original_ack_record_v1(
    input: *const u8, length: u64, output: *mut u8, capacity: u64,
) -> u64 {
    if length > isize::MAX as u64 || (length != 0 && input.is_null()) {
        return u64::MAX;
    }
    let raw = if length == 0 { &[][..] }
              else { std::slice::from_raw_parts(input, length as usize) };
    let observed = match serde_json::from_slice::<AckRecord>(raw) {
        Ok(value) => serde_json::json!({
            "ok": true,
            "value": {
                "ts_unix_ms": value.ts_unix_ms.to_string(),
                "task_id": value.task_id,
                "status": value.status,
                "commit_tx_hash": value.commit_tx_hash,
                "reveal_tx_hash": value.reveal_tx_hash,
                "reason_code": value.reason_code,
                "run_id": value.run_id,
            }
        }),
        Err(error) => serde_json::json!({
            "ok": false, "category": format!("{:?}", error.classify()),
            "line": error.line(), "column": error.column(),
            "message": error.to_string(),
        }),
    };
    let bytes = serde_json::to_vec(&observed).expect("inert observation serialization");
    if !output.is_null() && capacity >= bytes.len() as u64 {
        std::ptr::copy_nonoverlapping(bytes.as_ptr(), output, bytes.len());
    }
    bytes.len() as u64
}
