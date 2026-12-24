
use sha2::{Digest,Sha256};
use std::{ffi::{CString,c_char,c_void},io::{Cursor,Read,Seek,SeekFrom},path::Path,
    time::{Duration,Instant},hint::black_box};
const W:usize=64*1024;
const STATE:usize=1224;
type F=unsafe extern "C" fn(*const u8,u64,*mut u8,u64,*mut u8,u64)->u64;
#[link(name="dl")]
extern "C" {fn dlopen(name:*const c_char,flags:i32)->*mut c_void;fn dlsym(h:*mut c_void,name:*const c_char)->*mut c_void;fn dlclose(h:*mut c_void)->i32;}
struct Library { h:*mut c_void, f:F }
impl Library {
 fn open(p:&Path)->Self {
  let path=CString::new(p.to_str().unwrap()).unwrap();let sym=CString::new("f0").unwrap();
  let h=unsafe{dlopen(path.as_ptr(),2)};assert!(!h.is_null());let addr=unsafe{dlsym(h,sym.as_ptr())};assert!(!addr.is_null());
  let f=unsafe{std::mem::transmute::<*mut c_void,F>(addr)};Self{h,f}
 }
}
impl Drop for Library{fn drop(&mut self){assert_eq!(unsafe{dlclose(self.h)},0);}}
fn check(d:Instant){assert!(Instant::now()<d);}
fn stream(data:&[u8],mut feed:impl FnMut(&[u8]))->usize {
 let deadline=Instant::now()+Duration::from_secs(30);
 let mut r=Cursor::new(data);check(deadline);
 assert_eq!(r.seek(SeekFrom::End(0)).unwrap(),data.len() as u64);
 check(deadline);assert_eq!(r.seek(SeekFrom::Start(0)).unwrap(),0);
 let mut prefix=[0;8];check(deadline);r.read_exact(&mut prefix).unwrap();
 let header_size=u64::from_le_bytes(prefix) as usize;
 assert!((2..=1<<20).contains(&header_size) && header_size+8<=data.len());
 let mut header=vec![0;header_size];check(deadline);r.read_exact(&mut header).unwrap();
 assert_eq!(header.first(),Some(&b'{'));assert_eq!(header.iter().rfind(|x|**x!=b' '),Some(&b'}'));
 feed(&prefix);feed(&header);drop(header);let mut count=2;
 let mut buffer=[0u8;W];let mut remaining=data.len()-header_size-8;
 while remaining!=0 {check(deadline);let n=remaining.min(W);r.read_exact(&mut buffer[..n]).unwrap();feed(&buffer[..n]);remaining-=n;count+=1;}
 check(deadline);let mut extra=[0u8];assert_eq!(r.read(&mut extra).unwrap(),0);
 check(deadline);assert_eq!(r.seek(SeekFrom::End(0)).unwrap(),data.len() as u64);check(deadline);count
}
fn rust_digest(data:&[u8])->([u8;32],usize) {
 let mut digest=Sha256::new();let n=stream(data,|b|digest.update(black_box(b)));(digest.finalize().into(),n)
}
fn invoke(f:F,frame:&[u8],out:&mut[u8],state:&mut[u8]){
 assert_eq!(unsafe{f(frame.as_ptr(),frame.len() as u64,out.as_mut_ptr(),out.len() as u64,state.as_mut_ptr(),state.len() as u64)},0);
}
fn native_digest(f:F,data:&[u8])->([u8;32],usize){
 let mut state=[0xc7u8;STATE+23];let mut output=[0xa5u8;39];
 let mut init=[0u8;9];init[1..].copy_from_slice(&(data.len() as u64).to_le_bytes());invoke(f,&init,&mut output,&mut state);
 let mut frame=Vec::with_capacity(W+1);
 let mut seen=0usize;
 let n=stream(data,|b|{
  assert!(b.len()<=W);frame.clear();frame.push(1);frame.extend_from_slice(b);
  invoke(f,&frame,&mut output,&mut state);seen+=b.len();
  assert_eq!(u64::from_le_bytes(state[1088..1096].try_into().unwrap()),seen as u64);
 });
 assert_eq!(seen,data.len());assert_eq!(output,[0xa5;39]);invoke(f,&[2],&mut output,&mut state);
 assert_eq!(&output[32..],&[0xa5;7]);assert_eq!(&state[STATE..],&[0xc7;23]);(output[..32].try_into().unwrap(),n)
}
fn main(){
 let args:Vec<_>=std::env::args().collect();assert_eq!(args.len(),4);
 let data=std::fs::read(&args[1]).unwrap();let direct=Library::open(Path::new(&args[2]));let selfhost=Library::open(Path::new(&args[3]));
 let (expected,n)=rust_digest(&data);assert_eq!(n,67);assert_eq!(native_digest(direct.f,&data),(expected,n));assert_eq!(native_digest(selfhost.f,&data),(expected,n));
 let mut rows:Vec<Vec<u128>>=vec![vec![],vec![],vec![]];
 for i in 0..15 {for j in 0..3 {let k=(i+j)%3;let t=Instant::now();let result=match k{0=>rust_digest(black_box(&data)),1=>native_digest(direct.f,black_box(&data)),_=>native_digest(selfhost.f,black_box(&data))};let elapsed=t.elapsed().as_nanos();assert_eq!(result,(expected,n));rows[k].push(elapsed);}}
 let hex:String=expected.iter().map(|b|format!("{b:02x}")).collect();
 println!("payload_bytes {} update_calls {} digest {}",data.len(),n,hex);
 for (name,values) in ["rust_sha2_asm","direct_native","selfhost_native"].into_iter().zip(rows){println!("{name} {:?}",values);}
}
