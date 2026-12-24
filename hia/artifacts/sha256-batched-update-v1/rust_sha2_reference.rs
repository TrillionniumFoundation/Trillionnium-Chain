use sha2::{Digest,Sha256};
use std::{io::{self,Read},time::Instant};
#[repr(C)]
struct Timespec { sec:i64,nsec:i64 }
unsafe extern "C" { fn clock_gettime(clock_id:i32,tp:*mut Timespec)->i32; }
fn cpu()->u64 {
 let mut t=Timespec{sec:0,nsec:0};
 // Linux x86_64 test measurement only; no cryptographic authority or state.
 assert_eq!(unsafe{clock_gettime(2,&mut t)},0);
 t.sec as u64*1_000_000_000+t.nsec as u64
}
fn word(input:&[u8],pos:&mut usize)->usize {
 let value=u64::from_le_bytes(input[*pos..*pos+8].try_into().unwrap());
 *pos+=8;usize::try_from(value).unwrap()
}
fn main(){
 let bench=std::env::args().nth(1).as_deref()==Some("bench");
 let mut input=Vec::new();io::stdin().read_to_end(&mut input).unwrap();
 let mut pos=0;
 while pos<input.len(){
  let n=word(&input,&mut pos);let count=word(&input,&mut pos);
  let chunks=(0..count).map(|_|word(&input,&mut pos)).collect::<Vec<_>>();
  assert_eq!(chunks.iter().sum::<usize>(),n);
  let bytes=&input[pos..pos+n];pos+=n;
  let start_cpu=cpu();let start_wall=Instant::now();
  let mut hash=Sha256::new();let mut offset=0;
  for chunk in chunks {hash.update(&bytes[offset..offset+chunk]);offset+=chunk;}
  let result=hash.finalize();
  let elapsed_cpu=cpu()-start_cpu;let elapsed_wall=start_wall.elapsed().as_nanos();
  for byte in result{print!("{byte:02x}");}
  if bench{print!(" {elapsed_cpu} {elapsed_wall}");}
  println!();
 }
}
