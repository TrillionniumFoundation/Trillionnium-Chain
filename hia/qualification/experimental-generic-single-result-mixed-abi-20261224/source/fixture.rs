use std::io::{self,Write};
const PIVOTS:[i16;7]=[i16::MIN,-1024,-1,0,1,1024,i16::MAX];
fn run_fixture(fold: impl Fn(u8,bool)->u8, less:impl Fn(i16,i16)->bool, f:impl Fn(&[u8],&mut[u8],&mut[u8])->u64) {
 let mut out=io::BufWriter::new(io::stdout().lock());
 for v in 0u8..=255 {for flag in [false,true] {out.write_all(&[fold(v,flag)]).unwrap();}}
 for u in 0u16..=65535 {let x=u as i16; for y in PIVOTS {
    out.write_all(&[less(x,y) as u8,less(y,x) as u8]).unwrap();
 }}
 fn packet(f:&impl Fn(&[u8],&mut[u8],&mut[u8])->u64,out:&mut impl Write,val:u8,n:usize,m:usize,k:usize) {
    let mut input=[0xccu8;96];input[16]=val;let original=input;
    let mut dst=[0xa5u8;96];let mut work=[0xd3u8;96];
    let rc=f(&input[16..16+n],&mut dst[16..16+m],&mut work[16..16+k]);
    assert_eq!(input,original);
    if n==1&&m>=1&&k>=1 {assert_eq!(rc,0);assert_eq!(dst[16],val.wrapping_add(17));assert_eq!(work[16],val);
     assert!(dst[..16].iter().all(|x|*x==0xa5)&&dst[17..].iter().all(|x|*x==0xa5));assert!(work[..16].iter().all(|x|*x==0xd3)&&work[17..].iter().all(|x|*x==0xd3));
    }else{assert_eq!(rc,7);assert_eq!(dst,[0xa5;96]);assert_eq!(work,[0xd3;96]);}
    out.write_all(&rc.to_le_bytes()).unwrap();out.write_all(&input).unwrap();out.write_all(&dst).unwrap();out.write_all(&work).unwrap();
 }
 for v in 0u8..=255 {for cap in [1,64] {packet(&f,&mut out,v,1,cap,cap);}}
 for (n,m,k) in [(0,1,1),(2,1,1),(1,0,1),(1,1,0),(64,64,64)] {packet(&f,&mut out,31,n,m,k);}
}
