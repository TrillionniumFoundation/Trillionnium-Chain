use serde::{Serialize, Deserialize};
include_original_AckRecord!();
fn decode(raw:&[u8])->Option<AckRecord> {
 if raw.len()<256 {return None;}
 let mut words=[0u64;32];for (index,word) in words.iter_mut().enumerate() {
  *word=u64::from_le_bytes(raw[index*8..index*8+8].try_into().ok()?);
 }
 if words[0]!=u64::from_le_bytes(*b"WJACKR01") || words[1]!=raw.len() as u64 ||
    words[10]!=u64::MAX || words[11]!=0 || words[15]&1!=1 || words[15]>=32 ||
    words[26]!=(raw.len()-256) as u64 || words[2..10].iter().any(|n|*n!=0) ||
    words[27..32].iter().any(|n|*n!=0) {return None;}
 let mut strings:Vec<Option<String>>=Vec::new();let mut spans=Vec::new();let mut total=0u64;
 for index in 0..5 {
  let offset=words[16+2*index];let length=words[17+2*index];
  if words[15]>>index&1==0 {
   if offset!=0 || length!=0 {return None;}
   strings.push(None);continue;
  }
  if offset>words[26] || length>words[26]-offset {return None;}
  total=total.checked_add(length)?;
  let start=256+usize::try_from(offset).ok()?;let end=start+usize::try_from(length).ok()?;
  strings.push(Some(std::str::from_utf8(&raw[start..end]).ok()?.to_owned()));
  if length>0 {spans.push((offset,offset+length));}
 }
 if total!=words[26] {return None;}
 spans.sort_unstable();
 if spans.windows(2).any(|pair|pair[0].1>pair[1].0) {return None;}
 let mut values=strings.into_iter();
 Some(AckRecord{ts_unix_ms:(words[12] as u128)|((words[13] as u128)<<64),task_id:words[14],
  status:values.next()??,commit_tx_hash:values.next()?,reveal_tx_hash:values.next()?,
  reason_code:values.next()?,run_id:values.next()?})
}
fn observe(raw:&[u8])->Vec<u8> {
 let mut result=Vec::new();result.extend_from_slice(b"WJACKO01");
 if let Some(rec)=decode(raw) {
  result.extend_from_slice(&0u64.to_le_bytes());
  let line=serde_json::to_string(&rec).expect("complete original AckRecord serialization");
  result.extend_from_slice(line.as_bytes());
 } else {result.extend_from_slice(&102u64.to_le_bytes());}
 result
}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn f0(input:*const u8,length:usize,output:*mut u8,capacity:usize)->usize {
 let raw=unsafe {std::slice::from_raw_parts(input,length)};let result=observe(raw);let needed=result.len();
 if needed<=capacity {unsafe {std::ptr::copy_nonoverlapping(result.as_ptr(),output,needed)};}
 needed
}
