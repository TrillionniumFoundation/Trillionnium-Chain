use std::io::{self,Write};
unsafe extern "C" {fn f0(i:*const u8,n:usize,o:*mut u8,m:usize,s:*mut u8,k:usize)->u64;}
fn call(out:&mut impl Write,fields:[u64;4],ni:usize,no:usize,status:u64,expect:Option<[u64;7]>){
 let mut i=[0xef;64]; for(x,v)in i[16..48].chunks_exact_mut(8).zip(fields){x.copy_from_slice(&v.to_le_bytes());}let before=i;
 let mut o=[0xa5;112];let mut s=[0xce;64];
 let rc=unsafe{f0(i.as_ptr().add(16),ni,o.as_mut_ptr().add(16),no,s.as_mut_ptr().add(16),32)};
 assert_eq!(rc,status);assert_eq!(i,before);assert_eq!(s,[0xce;64]);
 let mut expected=[0xa5;112];if let Some(v)=expect{for(x,w)in expected[16..72].chunks_exact_mut(8).zip(v){x.copy_from_slice(&w.to_le_bytes());}}
 assert_eq!(o,expected);
 out.write_all(&rc.to_le_bytes()).unwrap();out.write_all(&i).unwrap();out.write_all(&o).unwrap();out.write_all(&s).unwrap();
}
fn main(){
 let mut out=io::BufWriter::new(io::stdout().lock());let mut n=0;
 let mut test=|f,ni,no,rc,expect|{call(&mut out,f,ni,no,rc,expect);n+=1;};
 for flag in [0,1]{
  test([0,flag,0,0],32,72,0,Some([1,54,6,1,flag,4,0]));
  for error in 1..=4095u64{test([1,flag,0u64.wrapping_sub(error),0],32,72,0,Some([3,error,0,0,0,0,0]));}
  for raw in [0,1,2,i32::MAX as u64]{test([1,flag,raw,0],32,72,0,Some([2,0,0,0,0,0,0]));}
  for raw in [i32::MAX as u64+1,1<<63,0u64.wrapping_sub(4096),0u64.wrapping_sub(4097)]{test([1,flag,raw,0],32,72,u32::MAX as u64,None);}
 }
 for f in [[2,1,0,0],[0,2,0,0],[0,1,1,0],[0,1,0,1],[1,2,0,0],[u64::MAX,0,0,0]]{test(f,32,72,u32::MAX as u64,None);}
 for size in 0..32{test([0,1,0,0],size,72,u32::MAX as u64,None);}
 for size in 0..56{test([0,1,0,0],32,size,(u32::MAX-1)as u64,None);}
 drop(test);
 static RO:[u64;4]=[0,1,0,0];let mut o=[0xa5;80];let mut s=[0xce;32];
 let rc=unsafe{f0(RO.as_ptr().cast(),32,o.as_mut_ptr(),80,s.as_mut_ptr(),32)};
 assert_eq!(rc,0);let mut expected=[0xa5;80];for(x,v)in expected[..56].chunks_exact_mut(8).zip([1u64,54,6,1,1,4,0]){x.copy_from_slice(&v.to_le_bytes());}assert_eq!(o,expected);assert_eq!(s,[0xce;32]);
 let mut backing=[0x9a;128];let mut x=[0u64;4];
 unsafe{
 x[0]=f0(RO.as_ptr().cast(),(1<<20)+1,backing.as_mut_ptr(),32,backing.as_mut_ptr().add(64),32);
 x[1]=f0(std::ptr::null(),1,backing.as_mut_ptr(),32,backing.as_mut_ptr().add(64),32);
 x[2]=f0(usize::MAX as *const u8,2,backing.as_mut_ptr(),32,backing.as_mut_ptr().add(64),32);
 x[3]=f0(RO.as_ptr().cast(),32,backing.as_mut_ptr(),64,backing.as_mut_ptr().add(32),32);
 }
 assert_eq!(x,[1<<32,2<<32,3<<32,4<<32]);assert_eq!(backing,[0x9a;128]);
 for r in x{out.write_all(&r.to_le_bytes()).unwrap();}out.flush().unwrap();eprintln!("{n} guarded cases plus read-only input and 4 ABI guard controls");
}
