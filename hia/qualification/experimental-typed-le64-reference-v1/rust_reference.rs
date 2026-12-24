//! Independent ordinary synthetic u64 reference; no Chain or HIA integration.
use std::io;
fn decode(s: &str) -> Vec<u8> {
    assert_eq!(s.len()%2,0);
    (0..s.len()).step_by(2).map(|i|u8::from_str_radix(&s[i..i+2],16).unwrap()).collect()
}
fn encode(bytes:&[u8])->String { bytes.iter().map(|v|format!("{v:02x}")).collect() }
fn span(offset:u64,len:usize)->Option<std::ops::Range<usize>> {
    let offset=usize::try_from(offset).ok()?;
    let remaining=len.checked_sub(offset)?;
    if remaining<8 {None} else {Some(offset..offset+8)}
}
fn run(kind:&str,source:&[u8],destination:&[u8],r:u64,w:u64,s:u64,d:u64)->(&'static str,Option<u64>,Vec<u8>){
    let read=if kind=="load"||kind=="transform"{
        match span(r,source.len()){Some(x)=>Some(x),None=>return ("READ_BOUNDS",None,destination.to_vec())}
    }else{None};
    let write=if kind=="store"||kind=="transform"{
        match span(w,destination.len()){Some(x)=>Some(x),None=>return ("WRITE_BOUNDS",None,destination.to_vec())}
    }else{None};
    let value=match kind {
        "load"=>u64::from_le_bytes(source[read.unwrap()].try_into().unwrap()),
        "store"=>s,
        "transform"=>u64::from_le_bytes(source[read.unwrap()].try_into().unwrap()).wrapping_add(d),
        _=>panic!("only fixed public fixture operations"),
    };
    let mut result=destination.to_vec();
    if let Some(range)=write {result[range].copy_from_slice(&value.to_le_bytes())}
    ("OK",Some(value),result)
}
fn main(){
    let input=io::read_to_string(io::stdin()).unwrap();
    for line in input.lines(){
        let f:Vec<_>=line.split('|').collect(); assert_eq!(f.len(),7);
        let source=decode(f[1]);let destiny=decode(f[2]);
        let (status,value,result)=run(f[0],&source,&destiny,f[3].parse().unwrap(),f[4].parse().unwrap(),f[5].parse().unwrap(),f[6].parse().unwrap());
        println!("{status}|{}|{}",value.map(|v|v.to_string()).unwrap_or_else(||"-".into()),encode(&result));
    }
}
