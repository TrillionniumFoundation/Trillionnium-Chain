//! Matched ordinary read-only BPRO projection only, no report owner.
use std::io;
use std::hint::black_box;
use std::time::Instant;
mod original {include!("original_grouping_profile.rs");}
include!("original_profile_words.rs");
const G:usize=16;
const CANARY:u8=0xa5;
const PROFILE_BYTES:usize=416;
const PROFILE_WORK:usize=2048;
type Entry=unsafe extern "C" fn(*const u8,usize,*mut u8,usize,*mut u8,usize)->u32;
fn rejected()->io::Error{io::Error::new(io::ErrorKind::InvalidData,"profile report native contract")}
#[repr(C)]
struct Timespec { sec:i64,nsec:i64 }
unsafe extern "C" {
    fn trnm_bench_profile_profile_native_v1(i:*const u8,n:usize,o:*mut u8,m:usize,s:*mut u8,k:usize)->u32;
    fn clock_gettime(clock_id:i32,t:*mut Timespec)->i32;
}
include!("original_native_bridge.rs");
fn cpu_ns()->u64 {
    let mut t=Timespec{sec:0,nsec:0};
    assert_eq!(unsafe{clock_gettime(3,&mut t)},0);
    (t.sec as u64)*1_000_000_000+t.nsec as u64
}
unsafe extern "C" fn rust_profile(i:*const u8,n:usize,o:*mut u8,m:usize,_s:*mut u8,k:usize)->u32{
    // Same BPRO wire order/geometry for private live disjoint fixture spans.
    if n!=144{return 1;}
    let input=unsafe{std::slice::from_raw_parts(i,n)};
    if &input[..8]!=b"BPRO0001"{return 2;}
    if m<416||k<2048{return 100;}
    let mut words=[0u64;17];
    for (word,bytes) in words.iter_mut().zip(input[8..].chunks_exact(8)){
        *word=u64::from_le_bytes(bytes.try_into().unwrap());
    }
    let values=profile_words(&words);
    let output=unsafe{std::slice::from_raw_parts_mut(o,m)};
    output[..8].copy_from_slice(b"BPROOUT1");
    for (word,bytes) in values.iter().zip(output[8..416].chunks_exact_mut(8)){
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    0
}
fn frame(words:&[u64;17])->Vec<u8>{
    let mut p=Vec::with_capacity(144);
    p.extend_from_slice(b"BPRO0001");
    for &value in words{p.extend_from_slice(&value.to_le_bytes());}
    p
}
fn expected(words:&[u64;17])->Vec<u8>{
    let mut p=Vec::with_capacity(416);
    p.extend_from_slice(b"BPROOUT1");
    for value in profile_words(words){p.extend_from_slice(&value.to_le_bytes());}
    p
}
#[inline(never)]
fn one(role:Entry,words:&[u64;17],want:&[u8])->(u64,u64){
    let mut outputs=Vec::with_capacity(4);
    let wall_start=Instant::now();
    let cpu_start=cpu_ns();
    for _ in 0..4{
        let input=frame(black_box(words));
        outputs.push(native(black_box(role),&input,PROFILE_BYTES,PROFILE_WORK).unwrap());
    }
    let cpu=cpu_ns()-cpu_start;
    let wall=wall_start.elapsed().as_nanos() as u64;
    for output in outputs{assert_eq!(&*output,want);}
    (cpu,wall)
}
fn main(){
    let input=io::read_to_string(io::stdin()).unwrap();
    let rows:Vec<[u64;17]>=input.lines().map(|line|line.split_whitespace().map(|s|u64::from_str_radix(s,16).unwrap()).collect::<Vec<_>>().try_into().unwrap()).collect();
    assert_eq!(rows.len(),233);
    let roles:[Entry;2]=[trnm_bench_profile_profile_native_v1,rust_profile];
    let wants:Vec<_>=rows.iter().map(expected).collect();
    // Warm both arms on the same deterministic first row. No timings published.
    for role in roles{let _=one(role,&rows[0],&wants[0]);}
    for repeat in 0..3{
        for (index,words) in rows.iter().enumerate(){
            let first=(repeat+index)%2;
            let (mut native_time,mut rust_time)=((0,0),(0,0));
            for arm in [first,1-first]{
                let observed=one(roles[arm],words,&wants[index]);
                if arm==0{native_time=observed}else{rust_time=observed}
            }
            println!("{repeat},{index},{first},{},{},{},{}",native_time.0,native_time.1,rust_time.0,rust_time.1);
        }
    }
}
