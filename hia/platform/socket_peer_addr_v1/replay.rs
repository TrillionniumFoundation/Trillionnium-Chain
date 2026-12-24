use std::io::{self,Write};
unsafe extern "C"{fn f0(i:*const u8,n:usize,o:*mut u8,m:usize,s:*mut u8,k:usize)->u64;}
fn call(out:&mut impl Write,head:[u64;4],body:[u8;128],ni:usize,no:usize,status:u64,value:Option<[u64;8]>){
 let mut i=[0xef;192];for(c,v)in i[16..48].chunks_exact_mut(8).zip(head){c.copy_from_slice(&v.to_le_bytes());}i[48..176].copy_from_slice(&body);let before=i;
 let mut o=[0xa5;112];let mut s=[0xce;64];
 let rc=unsafe{f0(i.as_ptr().add(16),ni,o.as_mut_ptr().add(16),no,s.as_mut_ptr().add(16),32)};
 assert_eq!(rc,status);assert_eq!(i,before);assert_eq!(s,[0xce;64]);
 let mut expect=[0xa5;112];if let Some(v)=value{for(c,w)in expect[16..80].chunks_exact_mut(8).zip(v){c.copy_from_slice(&w.to_le_bytes());}}assert_eq!(o,expect);
 out.write_all(&rc.to_le_bytes()).unwrap();out.write_all(&i).unwrap();out.write_all(&o).unwrap();out.write_all(&s).unwrap();
}
fn main(){
 let mut out=io::BufWriter::new(io::stdout().lock());let mut count=0;
 let mut test=|h,b,ni,no,rc,v|{call(&mut out,h,b,ni,no,rc,v);count+=1;};
 let z=[0u8;128];test([0,0,0,0],z,160,80,0,Some([1,52,128,4,0,0,0,0]));
 for e in 1..=4095u64{for len in [0,128,u64::MAX]{test([1,e.wrapping_neg(),len,0],[0xff;128],160,80,0,Some([3,e,0,0,0,0,0,0]));}}
 for port in [0,1,255,256,32768,65535u16]{
  for seed in [0,1,127,128,255u8]{
   let mut b=[0xa5;128];b[..2].copy_from_slice(&2u16.to_ne_bytes());b[2..4].copy_from_slice(&port.to_be_bytes());let ip=[seed,seed^0x55,seed^0xaa,255-seed];b[4..8].copy_from_slice(&ip);
   for len in [16,17,128]{for raw in [0,1,i32::MAX as u64]{test([1,raw,len,0],b,160,80,0,Some([2,4,port as u64,u32::from_le_bytes(ip)as u64,0,0,0,0]));}}
   for flow in [0,1,0x12345678,u32::MAX]{for scope in [0,1,0x87654321,u32::MAX]{
    let mut b=[0xce;128];b[..2].copy_from_slice(&10u16.to_ne_bytes());b[2..4].copy_from_slice(&port.to_be_bytes());b[4..8].copy_from_slice(&flow.to_ne_bytes());
    let mut ip=[0u8;16];for(i,v)in ip.iter_mut().enumerate(){*v=seed.wrapping_add(i as u8*7);}b[8..24].copy_from_slice(&ip);b[24..28].copy_from_slice(&scope.to_ne_bytes());
    let lo=u64::from_le_bytes(ip[..8].try_into().unwrap());let hi=u64::from_le_bytes(ip[8..].try_into().unwrap());
    for len in [28,29,128]{test([1,0,len,0],b,160,80,0,Some([2,6,port as u64,lo,hi,flow as u64,scope as u64,0]));}
   }}
  }
 }
 for family in [0,1,3,9,11,255,65535u16]{let mut b=[0;128];b[..2].copy_from_slice(&family.to_ne_bytes());test([1,0,128,0],b,160,80,0,Some([4,0,0,0,0,0,0,0]));}
 for family in [2,10u16]{let mut b=[0;128];b[..2].copy_from_slice(&family.to_ne_bytes());let min=if family==2{16}else{28};for len in 0..min{test([1,0,len,0],b,160,80,u32::MAX as u64,None);}for len in [129,u64::MAX]{test([1,0,len,0],b,160,80,u32::MAX as u64,None);}}
 for h in [[0,1,0,0],[0,0,1,0],[0,0,0,1],[2,0,0,0],[1,2147483648,128,0],[1,(-4096i64)as u64,128,0]]{test(h,z,160,80,u32::MAX as u64,None);}
 for n in 0..160{test([0,0,0,0],z,n,80,u32::MAX as u64,None);}
 for n in 0..64{test([0,0,0,0],z,160,n,(u32::MAX-1)as u64,None);}
 drop(test);out.flush().unwrap();eprintln!("{count} guarded exact observation records");
}
