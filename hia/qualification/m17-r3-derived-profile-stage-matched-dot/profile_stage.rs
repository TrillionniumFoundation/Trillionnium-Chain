//! Ordinary read-only derived-profile stage, exact retained original projection.
use std::io;
mod original { include!("original_grouping_profile.rs"); }
include!("original_adapter.rs");
const G:usize=16;
const CANARY:u8=0xa5;
const PROFILE_BYTES:usize=416;
const PROFILE_WORK:usize=2048;
type Entry=unsafe extern "C" fn(*const u8,usize,*mut u8,usize,*mut u8,usize)->u32;
fn rejected()->io::Error{io::Error::new(io::ErrorKind::InvalidData,"profile report native contract")}
unsafe extern "C" {
    fn trnm_bench_profile_profile_native_v1(i:*const u8,n:usize,o:*mut u8,m:usize,s:*mut u8,k:usize)->u32;
}
include!("original_native_bridge.rs");
fn main(){
    let input=io::read_to_string(io::stdin()).unwrap();
    for (index,line) in input.lines().enumerate(){
        let words:Vec<u64>=line.split_whitespace().map(|s|u64::from_str_radix(s,16).unwrap()).collect();
        assert_eq!(words.len(),17);
        let original=profile(&words);
        let fields:Vec<_>=original.split_whitespace().collect();
        assert_eq!(fields.len(),51);
        let mut frame=Vec::with_capacity(144);
        frame.extend_from_slice(b"BPRO0001");
        for word in words {frame.extend_from_slice(&word.to_le_bytes());}
        let derived=native(trnm_bench_profile_profile_native_v1,&frame,PROFILE_BYTES,PROFILE_WORK).unwrap();
        assert_eq!(derived.get(..8),Some(b"BPROOUT1".as_slice()));
        for (field,chunk) in derived[8..].chunks_exact(8).enumerate(){
            let actual=u64::from_le_bytes(chunk.try_into().unwrap());
            let (oldbits,oldtext)=fields[field].split_once('|').unwrap();
            let native_text=if [8,16,35,38,39,42,45].contains(&field){actual.to_string()}
                else if field==32{["none","ww","wr","rw","mixed"][actual as usize].to_string()}
                else{format!("{:.4}",f64::from_bits(actual))};
            println!("{index}|{field}|{oldbits}|{actual:016x}|{oldtext}|{native_text}");
        }
    }
}
