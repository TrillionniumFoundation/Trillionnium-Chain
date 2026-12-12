use serde::{Serialize, Deserialize};
use serde_json::json;
/* ORIGINAL_TYPES */
fn string(out:&mut Vec<u8>,value:&str) { out.extend_from_slice(&(value.len() as u64).to_le_bytes());out.extend_from_slice(value.as_bytes()); }
fn option_string(out:&mut Vec<u8>,value:&Option<String>) { match value {None=>out.push(0),Some(v)=>{out.push(1);string(out,v)}} }
fn wire(value:MessageIngressRecord)->Vec<u8> {
 let mut out=Vec::new();out.extend_from_slice(b"WJINGE01");out.extend_from_slice(&1u64.to_le_bytes());
 string(&mut out,&value.request_id);out.extend_from_slice(&value.task_id.to_le_bytes());
 string(&mut out,&value.channel);string(&mut out,&value.user_id);string(&mut out,&value.session_id);
 string(&mut out,&value.text);string(&mut out,&value.idempotency_key);string(&mut out,&value.status);
 out.extend_from_slice(&value.created_at_unix_ms.to_le_bytes());
 option_string(&mut out,&value.assigned_worker);
 match value.assigned_at_unix_ms {None=>out.push(0),Some(v)=>{out.push(1);out.extend_from_slice(&v.to_le_bytes());}}
 option_string(&mut out,&value.model_output);option_string(&mut out,&value.provider_request_id);
 option_string(&mut out,&value.provenance_schema_version);
 match value.llm_provenance {None=>out.push(0),Some(v)=>{
  out.push(1);option_string(&mut out,&v.provider);option_string(&mut out,&v.model);
  option_string(&mut out,&v.adapter);option_string(&mut out,&v.agent_protocol);option_string(&mut out,&v.compliance_profile);
 }}
 option_string(&mut out,&value.result_hash);option_string(&mut out,&value.verifier_status);
 option_string(&mut out,&value.resolution_code);option_string(&mut out,&value.commit_tx_hash);
 option_string(&mut out,&value.reveal_tx_hash);option_string(&mut out,&value.adapter_error);
 match value.reputation_delta {None=>out.push(0),Some(v)=>{out.push(1);out.extend_from_slice(&v.to_le_bytes());}}
 out
}
fn observe(raw:&[u8])->Vec<u8> {
 let mut out=Vec::new();out.extend_from_slice(b"WJIORA01");
 match serde_json::from_slice::<MessageIngressRecord>(raw) {
  Ok(value)=>{out.extend_from_slice(&0u64.to_le_bytes());out.extend_from_slice(&wire(value));}
  Err(error)=>{out.extend_from_slice(&1u64.to_le_bytes());out.extend_from_slice(&serde_json::to_vec(&json!({
   "ok":false,"message":error.to_string(),"line":error.line(),"column":error.column(),"category":format!("{:?}",error.classify())
  })).unwrap());}
 }
 out
}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn f0(input:*const u8,length:usize,output:*mut u8,capacity:usize)->usize {
 let input=unsafe {std::slice::from_raw_parts(input,length)};
 let result=observe(input);let needed=result.len();
 if needed<=capacity {unsafe {std::ptr::copy_nonoverlapping(result.as_ptr(),output,needed)};}
 needed
}
