use serde::{Deserialize, Serialize};
include_original_WorkerRecords!();

fn decode(raw: &[u8]) -> Option<String> {
    if raw.len() < 256 || &raw[..8] != b"WJLOGR01" { return None; }
    let words: Vec<u64> = raw[..256].chunks_exact(8)
        .map(|x| u64::from_le_bytes(x.try_into().unwrap())).collect();
    let w = &words;
    if w[1] != raw.len() as u64 || w[28] != (raw.len()-256) as u64
        || (7..12).chain(29..32).any(|i| w[i] != 0) { return None; }
    let count = match w[2] {1=>4,2=>3,3=>6,_=>return None};
    if w[15] != (1u64<<count)-1 {return None;}
    match w[2] {
        1 if w[3]>u32::MAX as u64 || w[4]>u32::MAX as u64 || w[5]!=0 || w[6]!=0 => return None,
        2 if (3..7).any(|i|w[i]!=0) => return None,
        3 if w[3]!=0 || w[4]!=0 || w[5]>1 || (w[5]==0 && w[6]!=0) => return None,
        _ => ()
    }
    let arena=&raw[256..];let mut total=0u64;
    let mut values:[String;6]=std::array::from_fn(|_|String::new());
    for i in 0..6 {
        let start=w[16+2*i];let size=w[17+2*i];
        if i>=count {if start!=0 || size!=0{return None;}continue;}
        if start>arena.len() as u64 || size>arena.len() as u64-start{return None;}
        total=total.checked_add(size)?;
        if total>arena.len() as u64{return None;}
        values[i]=std::str::from_utf8(&arena[start as usize..(start+size) as usize]).ok()?.to_owned();
    }
    if total!=arena.len() as u64{return None;}
    for i in 0..6 {
        for j in i+1..6 {
            let a=w[16+2*i];let an=w[17+2*i];let b=w[16+2*j];let bn=w[17+2*j];
            if an!=0 && bn!=0 && a<b+bn && b<a+an{return None;}
        }
    }
    let ts_unix_ms=(w[12] as u128)|((w[13] as u128)<<64);let task_id=w[14];
    Some(match w[2] {
        1=>{
            let event=WorkerEvent {ts_unix_ms,run_id:values[0].clone(),event_type:values[1].clone(),
                task_id,status:values[2].clone(),reason_code:values[3].clone(),
                commit_rc:w[3] as u32 as i32,reveal_rc:w[4] as u32 as i32};
            serde_json::to_string(&event).unwrap()
        },
        2=>{
            let rec=ProgressRecord {ts_unix_ms,run_id:values[0].clone(),task_id,
                state:values[1].clone(),note:values[2].clone()};
            serde_json::to_string(&rec).unwrap()
        },
        3=>{
            let rec=SubmissionRecord {ts_unix_ms,task_id,worker:values[0].clone(),
                nonce:if w[5]==1{Some(w[6])}else{None},commit_hash:values[1].clone(),
                result_hash:values[2].clone(),salt_hex:values[3].clone(),
                commit_cmd:values[4].clone(),reveal_cmd:values[5].clone()};
            serde_json::to_string(&rec).unwrap()
        },
        _=>unreachable!()
    })
}
#[no_mangle]
pub unsafe extern "C" fn f0(input:*const u8,input_len:usize,output:*mut u8,capacity:usize)->usize {
    let raw=std::slice::from_raw_parts(input,input_len);
    let value=decode(raw);let mut encoded=Vec::new();encoded.extend_from_slice(b"WJLOGO01");
    encoded.extend_from_slice(&(if value.is_some(){0u64}else{102u64}).to_le_bytes());
    if let Some(json)=value{encoded.extend_from_slice(json.as_bytes());}
    if capacity>=encoded.len(){std::ptr::copy_nonoverlapping(encoded.as_ptr(),output,encoded.len());}
    encoded.len()
}
