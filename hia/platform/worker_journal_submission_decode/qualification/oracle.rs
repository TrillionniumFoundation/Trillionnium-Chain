//! Observe the unchanged derived type at the actual private-journal operations.
use serde::{Deserialize, Serialize};
include_original_SubmissionRecord!();

#[no_mangle]
pub unsafe extern "C" fn trnm_original_submission_record_v1(
    input:*const u8,length:u64,output:*mut u8,capacity:u64,
)->u64 {
    if length>isize::MAX as u64 || (length!=0 && input.is_null()){return u64::MAX;}
    let raw=if length==0{&[][..]}else{std::slice::from_raw_parts(input,length as usize)};
    let observed=match std::str::from_utf8(raw) {
        Err(_)=>serde_json::json!({"ok":false,"private_utf8":true}),
        Ok(line)=>match serde_json::from_str::<SubmissionRecord>(line) {
            Ok(value)=>{
                let encoded=serde_json::to_vec(&value).expect("original complete derived serialization");
                serde_json::json!({
                    "ok":true,
                    "value":{
                        "ts_unix_ms":value.ts_unix_ms.to_string(),"task_id":value.task_id,
                        "worker":value.worker,"nonce":value.nonce,"commit_hash":value.commit_hash,
                        "result_hash":value.result_hash,"salt_hex":value.salt_hex,
                        "commit_cmd":value.commit_cmd,"reveal_cmd":value.reveal_cmd,
                    },
                    "serialized_utf8":String::from_utf8(encoded).expect("original JSON is UTF-8"),
                })
            },
            Err(error)=>serde_json::json!({
                "ok":false,"category":format!("{:?}",error.classify()),
                "line":error.line(),"column":error.column(),"message":error.to_string(),
            }),
        }
    };
    let bytes=serde_json::to_vec(&observed).expect("inert observation serialization");
    if !output.is_null() && capacity>=bytes.len() as u64{
        std::ptr::copy_nonoverlapping(bytes.as_ptr(),output,bytes.len());
    }
    bytes.len() as u64
}
