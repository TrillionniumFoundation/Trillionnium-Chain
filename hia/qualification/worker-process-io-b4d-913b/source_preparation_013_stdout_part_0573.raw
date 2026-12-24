
use trnm_protocol::pon_wire::{hash,Hash};
use std::hint::black_box;
use std::fs;
type Leaf=(Hash,Hash);
const MASK:usize=4096;
const WIDTH:usize=64;
#[repr(C)]struct Timespec{sec:i64,ns:i64}
unsafe extern "C"{
 fn clock_gettime(id:i32,t:*mut Timespec)->i32;
 fn f0(input:*const u8,input_len:u64,output:*mut u8,output_len:u64,scratch:*mut u8,scratch_len:u64)->u64;
}
fn cpu()->u64{let mut t=Timespec{sec:0,ns:0};assert_eq!(unsafe{clock_gettime(3,&mut t)},0);t.sec as u64*1_000_000_000+t.ns as u64}
// Exact source prefix relation and original full slice comparison; root
// values are intentionally absent, hence no cached root authority is exported.
fn prefix(path:&Hash)->u16{
 u16::from_be_bytes([path[0],path[1]])>>(16-12)
}
fn partitions(xs:&[Leaf])->Vec<(u16,usize,usize)>{
 let mut result=Vec::new();let mut start=0;
 while start<xs.len(){let id=prefix(&xs[start].0);let end=start+xs[start..].partition_point(|row|prefix(&row.0)==id);result.push((id,start,end));start=end;}
 result
}
fn original_projection(prior:&[Leaf],old_ranges:&[(u16,usize,usize)],current:&[Leaf])->[u8;MASK]{
 let mut answer=[0;MASK];let mut start=0;
 while start<current.len(){
  let id=prefix(&current[start].0);
  let end=start+current[start..].partition_point(|row|prefix(&row.0)==id);
  if let Ok(i)=old_ranges.binary_search_by_key(&id,|x|x.0){let (_,a,b)=old_ranges[i];if prior[a..b]==current[start..end]{answer[id as usize]=1;}}
  start=end;
 }
 answer
}
fn pack(prior:&[Leaf],current:&[Leaf])->Vec<u8>{
 let mut raw=Vec::with_capacity(12+WIDTH*(prior.len()+current.len()));
 raw.extend_from_slice(b"PRV1");raw.extend_from_slice(&(prior.len() as u32).to_le_bytes());raw.extend_from_slice(&(current.len() as u32).to_le_bytes());
 for (key,leaf) in prior.iter().chain(current){raw.extend_from_slice(key);raw.extend_from_slice(leaf);}
 raw
}
fn call_raw(raw:&[u8],out_len:usize)->(u32,Vec<u8>){
 let mut out=vec![0xc7;out_len];let mut scratch=[0xa5u8;17];let original=raw.to_vec();
 let status=unsafe{f0(raw.as_ptr(),raw.len() as u64,out.as_mut_ptr(),out.len() as u64,scratch.as_mut_ptr(),scratch.len() as u64)};
 assert_eq!(status>>32,0);assert_eq!(scratch,[0xa5;17]);assert_eq!(raw,&original);
 (status as u32,out)
}
fn native_projection(prior:&[Leaf],current:&[Leaf])->[u8;MASK]{
 let raw=pack(prior,current);let (status,out)=call_raw(&raw,MASK+19);assert_eq!(status,0);assert!(out[MASK..].iter().all(|&b|b==0xc7));
 out[..MASK].try_into().unwrap()
}
fn state_rows(count:usize,change:Option<usize>,omit:Option<usize>,extra:bool)->Vec<Leaf>{
 let mut leaves=Vec::new();
 for i in 0..count {
  if omit==Some(i){continue}
  let key=format!("fixture-large-parent:{i:04}");let mut value=vec![b'x';4082];value[0]=b'"';value[4081]=b'"';if change==Some(i){value[1]=b'y';}
  leaves.push((hash(b"state-key",&[key.as_bytes()]),hash(b"state-leaf",&[key.as_bytes(),&value])));
 }
 if extra{let key=b"fixture-extra";let value=b"null";leaves.push((hash(b"state-key",&[key]),hash(b"state-leaf",&[key,value])));}
 leaves.sort_unstable_by_key(|row|row.0);assert!(!leaves.windows(2).any(|w|w[0].0==w[1].0));leaves
}
fn main(){
 let prior=state_rows(2100,None,None,false);
 let cases=vec![("same",prior.clone()),("change",state_rows(2100,Some(2099),None,false)),("delete",state_rows(2100,None,Some(100),false)),("insert",state_rows(2100,None,None,true)),("empty",Vec::new()),("reverse-change",state_rows(2100,Some(0),None,false))];
 let old_ranges=partitions(&prior);let mut status=Vec::new();
 for (n,current) in cases.iter(){
  let reference=original_projection(&prior,&old_ranges,current);let native=native_projection(&prior,current);assert_eq!(reference,native);
  let raw=pack(&prior,current);fs::write(format!("{n}.prv1"),&raw).unwrap();fs::write(format!("{n}.mask"),reference).unwrap();
  status.push((n,reference.iter().filter(|&&b|b==1).count()));
 }
 assert_eq!(native_projection(&[],&prior),[0;MASK]);assert_eq!(native_projection(&prior,&[]),[0;MASK]);assert_eq!(native_projection(&[],&[]),[0;MASK]);
 let mut duplicate=prior.clone();duplicate.insert(1,duplicate[0]);let mut unordered=prior.clone();unordered.swap(0,1);
 let mut badmagic=pack(&prior,&prior);badmagic[0]=0;
 let mut badcount=pack(&prior,&prior);badcount[4..8].copy_from_slice(&65537u32.to_le_bytes());
 let mut trailing=pack(&prior,&prior);trailing.push(0);
 let bad=vec![(Vec::new(),MASK,1),(badmagic,MASK,2),(badcount,MASK,3),(trailing,MASK,3),(pack(&duplicate,&prior),MASK,4),(pack(&prior,&unordered),MASK,4),(pack(&prior,&prior),MASK-1,3)];
 for (raw,size,expected) in bad {let (got,out)=call_raw(&raw,size);assert_eq!(got,expected);assert!(out.iter().all(|&b|b==0xc7));}
 let mut pairs=Vec::new();
 for i in 0..30{
  let current=&cases[i%4].1;
  let a=||{let start=cpu();let v=black_box(original_projection(black_box(&prior),black_box(&old_ranges),black_box(current)));(v,cpu()-start)};
  let b=||{let start=cpu();let v=black_box(native_projection(black_box(&prior),black_box(current)));(v,cpu()-start)};
  let (x,y)=if i%2==0{(a(),b())}else{let y=b();let x=a();(x,y)};assert_eq!(x.0,y.0);pairs.push([x.1,y.1]);
 }
 println!("controls={:?}",status);println!("paired_rust_projection_vs_native_ffi_pack_cpu_ns={:?}",pairs);
 println!("other_valid_cases=3 malformed_cases=7 fixture_keys=2100 no_root_authority=true");
}
